// Read the actual browser file, independently of the packaging inputs.
import fs from 'node:fs/promises'
import path from 'node:path'
import {fileURLToPath} from 'node:url'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
import {ready,unpack,inflate} from './decode.js'
await ready
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..')
const source=path.resolve(process.argv[2]||path.join(root,'output/A380 Pocket.html'))
const html=await fs.readFile(source,'utf8')
function data(id) {
 const begin='<script type="application/json" id="'+id+'">'
 assert(html.includes(begin))
 const i=html.indexOf(begin)+begin.length,end=html.indexOf('</script>',i)
 assert(end>i)
 return JSON.parse(html.slice(i,end))
}
const main=data('modelData'),detail=data('detailData')
const count=(html.match(/<button (?:data-dual="\d+" )?data-shot=/g)||[]).length
const portable=count===36
assert(portable||count===12)
if(portable){
 const image=Array.from(html.matchAll(/<img [^>]*src="([^"]+)"/g),x=>x[1])
 assert.equal(image.length,36*2+11)
 assert(image.every(url=>url.startsWith('data:image/')))
}
assert.equal(Object.keys(main.groups).length,60)
assert.equal(main.systems.length,8)
assert.equal(Object.keys(detail.groups).length,24)
assert.equal(new Set(detail.seats).size,509)
assert.equal(detail.seats.length,509)
const maps={...main.maps,...detail.maps}
for(const [k,q] of Object.entries(maps)){
 const b=Buffer.from(q,'base64')
 assert.equal(b.toString('ascii',0,4),'RIFF',k)
 assert.equal(b.toString('ascii',8,12),'WEBP',k)
 assert.equal(b.readUInt32LE(4),b.length-8,k)
}
let vertices=0,placements=0,raw=0
function pose(m){
 assert(m.length===16&&m.every(Number.isFinite))
 assert(m[3]===0&&m[7]===0&&m[11]===0&&m[15]===1)
 for(let i=0;i<3;i++)for(let j=i;j<3;j++){
  const n=m[i*4]*m[j*4]+m[i*4+1]*m[j*4+1]+m[i*4+2]*m[j*4+2]
  assert(Math.abs(n-Number(i===j))<.00006)
 }
}
for(const a of Object.values(main.instances))pose(a)
function decode(items,b64){
 const buf=inflate(Buffer.from(b64,'base64'))
 assert.equal(items.reduce((n,x)=>n+x.stream[5]+x.stream[6],0),buf.length)
 const g=unpack(buf,0,items.map(x=>x.stream))
 const t=[]
 for(const [j,obj] of g.entries()){
  const {position,uv,index,normal,finish}=obj
  const n=position.length/3
  const key=items[j].material
  const texture=key.startsWith('Text-')?'Legends':key==='Details'?'Lacquer':key
  assert(maps[texture],key)
  assert(n>0&&n===items[j].stream[2])
  assert.equal(uv.length,2*n)
  assert.equal(index.length%3,0)
  assert.equal(index.length,items[j].stream[3])
  assert.equal(normal.length,3*n)
  assert.equal(finish.length,n)
  assert(position.every(Number.isFinite)&&uv.every(Number.isFinite))
  for(let i=0;i<n;i++)assert((finish[i]&255)<=(finish[i]>>8))
  for(const a of index)assert(a<n)
  for(const p of items[j].placements||[])pose(p)
  vertices+=n
  raw+=index.length/3
  const copies=1+(items[j].placements?.length||0)
  placements+=copies
  t.push(index.length/3*copies)
 }
 return t
}
const base=decode(main.meshes,main.geometry)
const assemblies={}
for(const [i,r] of main.meshes.entries())assemblies[r.group]=(assemblies[r.group]||0)+base[i]
for(const id in main.instances){assemblies[id]=assemblies.engine1;placements++}
assert.deepEqual(Object.keys(assemblies).sort(),Object.keys(main.groups).sort())
assert.equal(Object.values(assemblies).reduce((a,b)=>a+b),main.triangles)
const offsets=inflate(Buffer.from(main.support,'base64'))
assert.equal(offsets.length,Object.values(main.groups).reduce((sum,g)=>sum+g.bounds*6,0))
for(const row of Object.values(main.groups)){
 assert(row.delta.every(Number.isFinite)&&row.start>=0&&row.end<=1&&row.start<row.end)
 assert(assemblies[row.code]>0)
}
const basic=raw
let fine=0
for(const [key,ob] of Object.entries(detail.groups)){
 const sum=decode(ob.records,ob.data).reduce((a,b)=>a+b)
 assert.equal(sum,ob.faces,key);fine+=sum
 assemblies[key]=sum
}
assert.equal(raw-basic,detail.unique)
assert.equal(fine,detail.triangles)
assert(main.worst_m<.00065&&detail.worst_m<.00065)
const sha256=createHash('sha256').update(html,'utf8').digest('hex')
const report={file:path.basename(source),sha256,bytes:Buffer.byteLength(html),photos:count,cutaways:portable?11:3,
 assemblies:Object.keys(assemblies).length,systems:main.systems.length,scene_triangles:main.triangles,
 additional_detail_triangles:fine,unique_vertices:vertices,unique_triangles:raw,geometry_placements:placements,
 refined_groups:Object.keys(detail.groups).length,textures:Object.keys(maps).length,seats:detail.seats.length,
 encoding_max_component_error_m:Math.max(main.worst_m,detail.worst_m),isolated_triangles:assemblies}
if(process.env.POCKET_COUNTS)assert.deepEqual(assemblies,JSON.parse(await fs.readFile(process.env.POCKET_COUNTS)))
if(process.env.POCKET_REPORT)await fs.writeFile(process.env.POCKET_REPORT,JSON.stringify(report,null,2)+'\n')
console.log('Verified',report.file,report.bytes,'bytes,',report.assemblies,'assemblies',report.seats,
 'seats',report.scene_triangles,'triangles in the assembled view and',report.refined_groups,'high-detail selections')
