// Analyze the very same camera and visibility choices used at runtime.
// Run in separate Node instances because pointer type is sampled on import.
import {inflateSync} from 'node:zlib'
import {readFileSync,writeFileSync,mkdirSync,statSync} from 'node:fs'
import {profile} from '../../viewer/skyway/stream/profile.mjs'
const folder='build/skyway/stream/Atlas/stream/'
const work='build/skyway/layout/'
const touch=process.argv.includes('--touch')
const json=name=>JSON.parse(inflateSync(readFileSync(name+'.bin')))
const {data,photos,panos}=json(folder+'catalogue')
const {blocks,meshes}=data
const meta=json(folder+'radiance'),rooms=json('build/skyway/dawn/rooms')
const views=await profile(data,photos,panos,meta,{touch,rooms})
mkdirSync(work,{recursive:true})
const active=Object.fromEntries(Array.from(views,([key,records])=>[key,[...records]]))
writeFileSync(work+(touch?'touch':'desktop')+'.json',JSON.stringify(active))
if(!touch){
  const payload=new Map(blocks.map(k=>[k,{bytes:statSync(folder+k+'.bin').size,sum:0,records:{}}]))
  for(const [id,m] of meshes.entries())for(const lod of ['h','l']){
    const ref=m[lod+'f']
    if(!ref)continue
    let size=0
    for(const p of m[lod]){
      size+=p[5]+p[6]+.72*p[2]
      for(const row of p[8]||[])size+=row[0]
    }
    const p=payload.get(ref[0])
    p.sum+=size
    p.records[id+lod]=size
  }
  writeFileSync(work+'blocks.json',JSON.stringify(Object.fromEntries(payload)))
}
console.log(touch?'Touch':'Desktop',views.size,blocks.length)
