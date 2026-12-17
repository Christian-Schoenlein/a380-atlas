import fs from 'node:fs/promises'
import path from 'node:path'
import {inflateSync,deflateSync} from 'node:zlib'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
import {width,area,bytesPerWorld,restoreSky,restoreCurve} from './stream/sky-pixels.mjs'

const input=process.argv[2]||'build/skyway/tmp/worlds'
const dest=process.argv[3]||'build/skyway/dawn/lighting'
const state='build/skyway/Atlas/stream'
await fs.mkdir(dest,{recursive:true})
const hash=a=>createHash('sha256').update(a).digest('hex')
async function write(file,data){
  const packed=deflateSync(data,{level:9})
  const name=path.join(dest,file+'.bin')
  await fs.writeFile(name,packed)
  console.log(file,packed.length,hash(data).slice(0,12))
  return inflateSync(await fs.readFile(name))
}

for(const film of ['high','agx']){
  const name='response-'+film
  const source=inflateSync(await fs.readFile(path.join(state,name+'.bin')))
  const rgb=Buffer.alloc(64**3*3),rgba=Buffer.alloc(64**3*4,255)
  for(let i=0;i<64**3;i++){
    for(let c=0;c<3;c++){
      const n=i*3+c
      rgba[i*4+c]=source[n]
      rgb[i+64**3*c]=source[n]-(i<4096?0:source[n-4096*3])
    }
  }
  assert.equal(hash(restoreCurve(await write(name,rgb))),hash(rgba))
}

let base
const names=['afternoon','afternoon-airfield','afternoon-carbon','afternoon-mist','cruise','twilight','night']
for(const name of names){
  const src=await fs.readFile(path.join(input,name+'.rgba16'))
  const rgba=new Uint16Array(src.buffer,src.byteOffset,src.byteLength/2)
  assert.equal(rgba.length,area*4)
  const diff=name.startsWith('afternoon-')?base:null
  const a=rgba.slice()
  for(let j=0;j<a.length;j+=4){
    if(diff)for(let c=0;c<4;c++)a[j+c]-=diff[j+c]
    a[j]-=a[j+1]
    a[j+2]-=a[j+1]
  }
  const bytes=Buffer.alloc(bytesPerWorld)
  for(let i=0;i<area;i++){
    const alpha=a[i*4+3]
    assert.ok(alpha===0x3c00||alpha===0)
    if(alpha)bytes[6*area+(i>>3)]|=1<<(i&7)
    for(let c=0;c<3;c++){
      const j=i*4+c
      const up=i>=width?a[j-width*4]:0
      const left=i%width?a[j-4]:0
      const diag=i>=width&&i%width?a[j-width*4-4]:0
      const d=(a[j]-up-left+diag)<<16>>16
      const z=(d<<1)^(d>>31)
      bytes[c*area+i]=z&255
      bytes[(3+c)*area+i]=z>>8
    }
  }
  const decoded=restoreSky(await write(name,bytes),diff)
  assert.equal(hash(decoded),hash(src))
  if(name==='afternoon')base=decoded
}
