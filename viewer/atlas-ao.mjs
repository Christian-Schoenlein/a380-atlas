// Offline only. From the repo root, after building build/web:
//   nice -n 12 node viewer/atlas-ao.mjs
// Requires a Metal ray tracing capable Mac and Xcode. No WebGL dependencies
// are added at runtime. Use --primary for scenes 01 + 25, --samples N to
// vary integration quality, --verify to check a bake against the geometry.
import fs from 'node:fs'
import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { deflateSync } from 'node:zlib'
import assert from 'node:assert/strict'
import { ready, inflate, unpack } from './decode.js'
import { checkAnalytic, verifyAtlas } from './atlas-ao-test.mjs'

process.chdir(fileURLToPath(new URL('../',import.meta.url)))
const web='build/web', out='build/atlas-ao', scratch='qa/atlas-ao'
const {meshes,blocks,items,scenes,motion,groups}=JSON.parse(fs.readFileSync(web+'/manifest.json'))
const argv=process.argv.slice(2)
const samples=argv.includes('--samples')?Number(argv[argv.indexOf('--samples')+1]):384
assert(Number.isInteger(samples)&&samples>=4&&samples<=1024)
const primary=argv.includes('--primary'), verify=argv.includes('--verify')
const seen=new Set(), batches=[]
// Paint is modelled as real geometry up to 8 mm above the body. Start
// outside the paint/rivet envelope on the body skin and wide panel faces,
// while preserving sub-millimetre contacts inside the mechanical parts.
const bias=items.reduce((map,it)=>{
  const {name,mesh}=it
  let value=.00065
  if(/Cut skin|Vertical stabiliser|^(?:Upper|Lower) rudder$|Frame fasteners to|APU shroud rivets|cheek rivets|Aperture surrounds|Lapped panel joints/i.test(name)||it.props?.['Painted fasteners'])value=.012
  else if(/Belly fairing|fixed wing (?:upper|lower) cover|Fixed tailplane|plug door, latch|freight door|bulk access|Fan cowls • seams/i.test(name))value=.005
  return map.set(mesh,Math.max(value,map.get(mesh)||0))
},new Map())
const ident=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]
const det=m=>m[0]*(m[5]*m[10]-m[6]*m[9])-m[4]*(m[1]*m[10]-m[2]*m[9])+m[8]*(m[1]*m[6]-m[2]*m[5])
// Use one real placement per mesh for receiving light. All linked copies
// still occlude. Keep incompatible poses in separate acceleration structures.
function batch(ids) {
  const placements=[], deferred=[]
  for(const id of ids){
    const {mesh}=items[id],matrix=items[id].matrix||ident
    assert(matrix.length===16&&matrix.every(Number.isFinite))
    if(Math.abs(det(matrix))<1e-8){deferred.push(id);continue}
    const shade=!seen.has(mesh)
    seen.add(mesh)
    placements.push({mesh,matrix,shade})
  }
  // Hidden at rest (zero scale). Shade in isolation, fully expanded.
  for(const id of deferred)if(!seen.has(items[id].mesh)){
    const mesh=items[id].mesh
    batches.push([{mesh,matrix:ident,shade:true}])
    seen.add(mesh)
  }
  if(placements.some(p=>p.shade))batches.push(placements)
}
for(const k of ['01','25','37','38','39'])batch(scenes[k].items)
if(!primary){
  for(const k of ['43','46','48','50','27','41','03','04','18','19','20','22'])batch(scenes[k].items)
  batch(motion.active)
  for(const s of Object.values(scenes))batch(s.items)
  // Older engine-service placements retained in motion streams but superseded
  // in the composite rig. Use the original rig's transforms for those.
  batch(items.flatMap(({mesh},id)=>seen.has(mesh)?[]:[id]))
  assert.equal(seen.size,meshes.length)
}
const selected=[...seen].sort((a,b)=>a-b)
const byFile=new Map(blocks.map(k=>[k,[]]))
const records=[]
let geometryEnd=8, aoEnd=0
for(const id of selected){
  const m=meshes[id], hi=m.h||m.l
  const n=hi.reduce((s,p)=>s+p[2],0), t=hi.reduce((s,p)=>s+(p[1]?0:p[3]),0)
  const l=m.h?m.l.reduce((s,p)=>s+p[2],0):0
  records[id]={base:geometryEnd,ao:aoEnd,n,t,l}
  geometryEnd+=16+16*n+4*t+16*l
  aoEnd+=2*(n+l)
  for(const level of ['h','l']){
    const entry=m[level+'f']
    if(entry)byFile.get(entry[0]).push({id,level,start:entry[1],low:level==='l'&&!!m.h})
  }
}
for(const [key,entries] of byFile){
  if(!entries.length){byFile.delete(key);continue}
  entries.sort((a,b)=>a.start-b.start)
}
console.log(selected.length,'meshes,',byFile.size,'blocks,',aoEnd/2,'vertices,',batches.length,'poses')
await ready

// The stowed doors include enamel, raised seals, caps and locks in one
// mesh. Only move ray starts on the enamel. Read its finish from the
// adjoining single-material fairing so indices may change on re-export.
const stowed=scenes['25'].items.map(i=>items[i])
const fairings=stowed.filter(i=>i.name.endsWith('• Belly fairing'))
const gearDoors=new Set(stowed.filter(i=>i.name.includes('Door • Contoured faces')).map(i=>i.mesh))
for(const {mesh} of fairings)bias.set(mesh,.012)
function fairingPaint(){
  const m=meshes[fairings[0].mesh]
  const [file,start]=m.lf
  const [part]=unpack(inflate(fs.readFileSync(web+'/'+file+'.bin')),start,m.l)
  assert(part.finish.every(id=>id===part.finish[0]))
  return part.finish[0]
}
function decode(write){
  const paint=fairingPaint()
  for(const [key,entries] of byFile){
    const block=inflate(fs.readFileSync(web+'/'+key+'.bin'))
    let end=0
    for(const {id,level,start,low} of entries){
      const ps=meshes[id][level], {base,n,t,l}=records[id]
      assert.equal(start,end)
      end+=ps.reduce((s,p)=>s+p[5]+p[6]+(p[8]||[]).reduce((a,v)=>a+v[0],0),0)
      const size=low?l:n
      const verts=new Float32Array(4*size), bytes=new Int8Array(verts.buffer)
      const indices=new Uint32Array(low?0:t)
      let vertex=0, ix=0
      const door=gearDoors.has(id)
      for(const {position,normal,index,alpha,finish} of unpack(block,start,ps)){
        if(!low&&!alpha)for(const i of index){
          if(i>=position.length/3)throw new Error('Invalid triangle in '+key)
          indices[ix++]=vertex+i
        }
        for(let i=0;i<position.length;i+=3,vertex++){
          const v=vertex*4, b=v*4+12
          verts[v]=position[i];verts[v+1]=position[i+1];verts[v+2]=position[i+2]
          bytes[b]=normal[i];bytes[b+1]=normal[i+1];bytes[b+2]=normal[i+2]
          // A negative flag overrides the mesh bias in millimetres. In
          // retracted.closed the 6 mm seal stands 3 mm above the skin.
          bytes[b+3]=door&&!alpha&&finish[i/3]===paint?-9:alpha
        }
      }
      assert.equal(vertex,size)
      assert.equal(ix,indices.length)
      if(!low){
        write(base,new Uint32Array([id,n,t,l]))
        write(base+16,verts)
        write(base+16+16*n,indices)
      }else write(base+16+16*n+4*t,verts)
    }
    assert.equal(end,block.length,key)
  }
}
function prepare(tmp){
  const fd=fs.openSync(tmp+'/scene','w')
  const write=(off,arr)=>assert.equal(fs.writeSync(fd,arr,0,arr.byteLength,off),arr.byteLength)
  write(0,new Uint32Array([selected.length,batches.length]))
  decode(write)
  let pos=geometryEnd
  for(const batch of batches){
    write(pos,new Uint32Array([batch.length]));pos+=4
    for(const {mesh,matrix,shade} of batch){
      write(pos,new Uint32Array([mesh,+shade]))
      write(pos+8,new Float32Array([...matrix,bias.get(mesh)]));pos+=76
    }
  }
  fs.closeSync(fd)
}

// Output is a zlib stream of two normalized bytes per vertex. Meshes are
// sorted by source byte offset within each block, then primitives retain
// their decoder order. R is local visibility, G includes the surroundings.
fs.mkdirSync(scratch,{recursive:true})
fs.mkdirSync(out,{recursive:true})
{
  const tmp=fs.mkdtempSync(scratch+'/run-')
  const run=(cmd,args)=>execFileSync(cmd,args,{stdio:'inherit'})
  try{
    run('xcrun',['clang++','-std=c++20','-fobjc-arc','-O3','-Wall','-framework','Foundation','-framework','Metal','scripts/atlas_ao.mm','-o',tmp+'/bake'])
    checkAnalytic(tmp)
    if(!verify){
      prepare(tmp)
      run(tmp+'/bake',[tmp+'/scene',tmp+'/vis',String(samples)])
      const result=fs.readFileSync(tmp+'/vis')
      assert.equal(result.length,aoEnd)
      for(const [key,entries] of byFile){
        const chunks=entries.map(({id,low})=>{
          const {ao,n,l}=records[id]
          return low?result.subarray(ao+2*n,ao+2*(n+l)):result.subarray(ao,ao+2*n)
        })
        const file=key+'.bin'
        fs.writeFileSync(tmp+'/'+file,deflateSync(Buffer.concat(chunks),{level:9}))
        fs.renameSync(tmp+'/'+file,out+'/'+file)
      }
    }
  }finally{if(!argv.includes('--keep'))fs.rmSync(tmp,{recursive:true,force:true})}
}
verifyAtlas({web,out,scratch,meshes,groups,byFile,aoEnd,primary})
