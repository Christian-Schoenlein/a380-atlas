// Re-slice existing packets at mesh boundaries. The compressed vertex data
// and per-vertex shading are still the same bytes from the Blender exporter.
// Non-mesh resources remain shared, and the original packet set stays intact.
import {inflateSync,deflateSync} from 'node:zlib'
import {mkdir,readFile,writeFile,link,readdir} from 'node:fs/promises'
import path from 'node:path'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
const input='build/skyway/stream/Atlas/stream'
const output='build/skyway/compact/Atlas/stream'
const plan=JSON.parse(await readFile(process.argv[2]||'build/skyway/layout/plan-61000.json'))
const read=k=>readFile(path.join(input,k+'.bin'))
const packet=async k=>JSON.parse(inflateSync(await read(k)))
const zip=d=>deflateSync(d,{level:9})
const save=(name,data)=>writeFile(path.join(output,name+'.bin'),data,{flag:'wx'})
const index=await packet('catalogue'),meta=await packet('radiance')
const {data}=index
const original=new Map(data.blocks.map(k=>[k,[]]))
const records=new Map()
for(const [i,m] of data.meshes.entries())for(const lod of ['h','l']){
  const ref=m[lod+'f']
  if(!ref)continue
  const n=m[lod].reduce((count,p)=>count+2*p[2],0)
  const record={id:i+lod,ref,n}
  original.get(ref[0]).push(record)
  records.set(record.id,record)
}
assert.equal(plan.flat().length,records.size)
assert.equal(new Set(plan.flat()).size,records.size)
assert(plan.every(row=>row.every(k=>records.has(k))))
await mkdir(path.dirname(output),{recursive:true})
await mkdir(output)
for(const name of await readdir(input)){
  if(['catalogue.bin','radiance.bin'].includes(name)||original.has(name.slice(0,-4)))continue
  await link(path.join(input,name),path.join(output,name))
}
for(const [name,rows] of original){
  const b=await read(name)
  const end=12+b.readUInt32LE(0)
  const xyz=inflateSync(b.subarray(12,end)),ao=inflateSync(b.subarray(end))
  assert.equal(xyz.length,b.readUInt32LE(4))
  assert.equal(ao.length,b.readUInt32LE(8))
  rows.sort((a,b)=>a.ref[1]-b.ref[1])
  let start=0
  for(const [i,r] of rows.entries()){
    r.xyz=xyz.subarray(r.ref[1],rows[i+1]?.ref[1])
    r.ao=ao.subarray(start,start+=r.n)
  }
  assert.equal(start,ao.length)
}
const pages={}
data.blocks=[]
for(const keys of plan){
  const group=keys.map(k=>records.get(k))
  const xyz=Buffer.concat(group.map(r=>r.xyz)),ao=Buffer.concat(group.map(r=>r.ao))
  const vertices=zip(xyz)
  const header=Buffer.alloc(12)
  header.writeUInt32LE(vertices.length)
  header.writeUInt32LE(xyz.length,4)
  header.writeUInt32LE(ao.length,8)
  const part=Buffer.concat([header,vertices,zip(ao)])
  // Different mesh ids may share identical buffers and different material
  // assignments. Keep their independent occlusion offsets in the index.
  const id='mesh-'+createHash('sha256').update(JSON.stringify(keys)).update(part).digest('hex').slice(0,14)
  assert(!pages[id])
  pages[id]=part.length
  data.blocks.push(id)
  let offset=0
  for(const r of group){
    r.ref[0]=id;r.ref[1]=offset
    offset+=r.xyz.length
  }
  await save(id,part)
}
meta.ambient=data.blocks
const light=Buffer.from(JSON.stringify(meta))
index.lengths.radiance=light.length
await save('radiance',zip(light))
await save('catalogue',zip(Buffer.from(JSON.stringify(index))))
for(const type of ['touch','desktop']){
  const access=JSON.parse(await readFile('build/skyway/layout/'+type+'.json'))
  const summary={}
  for(const [view,ids] of Object.entries(access)){
    const files=new Set(ids.map(id=>records.get(id).ref[0]))
    const size=[...files].reduce((total,f)=>total+pages[f],0)
    summary[view]={size,count:files.size}
  }
  await writeFile('build/skyway/layout/'+type+'-score.json',JSON.stringify(summary))
  const sample=Object.values(Object.fromEntries(Object.entries(summary).filter(([id])=>id.startsWith('first/'))))
  console.log(type,sample.length,'previews','mean bytes',Math.round(sample.reduce((s,v)=>s+v.size,0)/sample.length),
              'mean requests',(sample.reduce((s,v)=>s+v.count,0)/sample.length).toFixed(2))
}
console.log(records.size,'mesh levels',data.blocks.length,'content-addressed packets',Object.values(pages).reduce((s,n)=>s+n,0),'bytes')
