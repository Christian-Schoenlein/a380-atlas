// Go through the worker's actual integer textures. At every column and
// sign, each retained depth, normal, radiance and pair of emitter weights
// must be an exact ordered subsequence of the original reference texture.
import fs from 'node:fs/promises'
import path from 'node:path'
import {inflateSync} from 'node:zlib'
import {createHash} from 'node:crypto'
import {strict as assert} from 'node:assert'
import {surfacePage} from './stream/page.mjs'
const root=path.resolve('build/skyway'),dir=process.argv[2]||path.join(root,'dawn','contacts')
const read=async n=>inflateSync(await fs.readFile(path.join(root,'Atlas','stream',n+'.bin')))
const {surface}=JSON.parse(await read('radiance'))
const index=JSON.parse(await fs.readFile(path.join(dir,'index.json')))
const byPage=new Map()
for(const [eye,rows] of Object.entries(index)){
  const key=eye.slice(0,2)
  for(const [zone,row] of Object.entries(rows)){
    const name=key+'-'+zone
    if(!byPage.has(name))byPage.set(name,[])
    byPage.get(name).push([eye,...row])
  }
}

let kept=0,all=0,requests=0,bytes=0
for(const [id,views] of byPage){
  const [key,zone]=id.split('-')
  const bank=key==='19'?'portal':['46','47'].includes(key)?'bed':'upright'
  const book=surface[bank],m=book.geometry.cols,old=book[zone].count
  const toWords=(points,rgb,n)=>{
    const start=m+n,end=start+Math.ceil(n/2)
    const page=surfacePage(points,rgb,new Uint16Array(),m,n,end,start,end)
    return new Uint32Array(page.buffer)
  }
  const master=toWords(await read('cabin-detail-'+bank+'-'+zone),await read('cabin-detail-'+id),old)
  for(const [eye,hash,n,size] of views){
    const packet=await fs.readFile(path.join(dir,hash+'.bin'))
    assert.equal(packet.length,size)
    assert.equal(createHash('sha256').update(packet).digest('hex').slice(0,16),hash)
    const raw=inflateSync(packet),cut=2*m+5*n
    const test=toWords(raw.subarray(0,cut),raw.subarray(cut),n)
    let count=0
    for(let i=0;i<m*2;i+=2){
      let a=master[i],b=test[i]
      for(const shift of [0,16]){
        let end=a+((master[i+1]>>>shift)&65535),limit=b+((test[i+1]>>>shift)&65535)
        for(;b<limit;b++){
          while(a<end&&(master[a*2]!==test[b*2]||master[a*2+1]!==test[b*2+1]||
                         master[m+2*old+a]!==test[m+2*n+b]))a++
          if(a>=end)throw Error('Missing reference for '+eye+' zone '+zone+' column '+(i/2))
          a++;count++
        }
        a=end
      }
    }
    assert.equal(count,n)
    kept+=n;all+=old;requests++;bytes+=size
  }
}
assert.equal(Object.keys(index).length,122)
console.log({eyes:Object.keys(index).length,requests,kept,all,bytes})
