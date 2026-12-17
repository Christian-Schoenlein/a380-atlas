// Produce the world-space ray tracing inputs directly from the final high
// resolution streams, including both palettes for every installed screen.
import {boardingSurface} from './boarding.js'
import {ready,unpack,inflate} from './decode.js'
import {Matrix4,Vector3,Box3} from 'three'
import {Mechanisms} from './actuators.js'
import {Rail} from './flight-path.js'
import {entertainment,screenFinish} from './entertainment.js'
import {fileURLToPath} from 'node:url'
import fs from 'node:fs'
import path from 'node:path'
import assert from 'node:assert/strict'
process.chdir(fileURLToPath(new URL('../',import.meta.url)))
const folder='build/cabin-light'
fs.mkdirSync(folder,{recursive:true})
const A=JSON.parse(fs.readFileSync('build/web/manifest.json'))
const {items,meshes,groups,scenes,night}=A
const panelId=screenFinish(A.finishes)
const beds=process.argv.includes('--beds'),boarding=process.argv.includes('--boarding')
const variant=process.argv.find(s=>s.startsWith('--study='))?.split('=')[1]
const study=variant?.split('-')[0]
if(variant)assert(!beds&&!boarding&&/^\d\d(-(open|doors))?$/.test(variant)&&scenes[study])
const shop=study==='48'?new Mechanisms(A.workshop):null
shop?.pose()
const gear=process.argv.includes('--gear')
const tracking=[]
const reference=101
const rails=gear?A.travel.tracks.map(a=>{const rail=new Rail(a);rail.sample((reference-1)/(A.travel.frames-1));return rail.matrix}):null
if(gear)assert(study==='43')
const key=gear?'gear':variant?'study-'+variant:boarding?'boarding':beds?'beds':'cabin'
const includes=study?scenes[study].items:[...scenes[boarding?'19':beds?'46':'01'].items,
    ...scenes[beds?'47':'27'].items.filter(id=>items[id].path[0]==='Reading lights')]
const cabin=new Set([1,7,9,10,11,12,13,14,15,16,17,18,19,27])
const outer=new Set([0,2,3,4,5,8,22,28])
const source=new Map(),palettes=[],indices=new Map()
for(const id of includes){
  const item=items[id],m=meshes[item.mesh],g=groups.indexOf(item.path[0])
  if(shop||['01','19','22'].includes(variant)){
    // Exterior receivers only need the surrounding shell. The closed
    // cabin, fine markings and internal hot sections remain out of sight.
    if(g===7||g>=9&&g<=18||g===27||g===28)continue
    if(shop&&item.props?.swing&&!shop.visible[item.props.node])continue
    if(/Frame fasteners to|APU shroud rivets|cheek rivets|Aperture surrounds|Lapped panel joints/i.test(item.name))continue
    if(item.props?.shaft&&item.props.shaft!=='Fixed'&&item.props?.layer!=='Fan')continue
  }
  if(variant==='39-open'&&item.props?.half==='Near'&&item.name.startsWith('Inspection •'))continue
  if(!study&&!cabin.has(g)&&!outer.has(g)&&item.path[0]!=='Reading lights'&&!item.path[0].startsWith('19 •'))continue
  if(item.props?.['Painted fasteners']||item.name.startsWith('Locator •'))continue
  if(!study&&[2,4,5].includes(g)&&/Wing structure|Core • three shafts|Flight control mechanisms|Tailplane structure/.test(item.path.at(-1)))continue
  const tracked=gear&&item.path[0]==='Gear retraction'
  if(gear&&!tracked){
    // Occluders only. The panels and gear are the moving receivers.
    if(![0,1,2,3,4,5,8,11,19,21,22,23,26,28].includes(g))continue
    if(g===5&&item.props?.installation&&!['Fan','Bypass','Fan case'].includes(item.props.layer)
        &&!/Inspection|Cowl|Intake|Flow splitter|Bypass/.test(item.name))continue
  }
  const link=tracked?(item.props?.travel??-1):-1
  const transform=shop&&item.props?.swing?shop.world[item.props.node]:link>=0?rails[link]:item.matrix?new Matrix4().fromArray(item.matrix):new Matrix4()
  if(Math.abs(transform.determinant())<1.e-10)continue
  const ref=m.hf||m.lf
  if(!source.has(ref[0]))source.set(ref[0],new Map())
  const file=source.get(ref[0])
  if(!file.has(item.mesh))file.set(item.mesh,[])
  const inside=!!study||cabin.has(g)||item.path[0]==='Reading lights'||g===0&&/bustle|reveal/.test(item.name)
  const receiver=variant==='19-doors'?boardingSurface(item):gear?tracked:inside
  file.get(item.mesh).push({item,transform,inside:receiver,link})
}
function materialMap({item,inside},tex,alpha){
  const changes=night.overrides[item.name]||(item.on===undefined?{}:{[night.lens]:item.on?[6,4.52,2.38]:[0,0,0]})
  const screen=night.maps[night.screens[item.name]]
  const panel=night.summit.includes(tex)?entertainment(item.name,night):null
  const evening=panel?.page??((night.summit.includes(tex)&&screen!=null)?screen:tex)
  const key=[+inside,tex,evening,JSON.stringify(changes),alpha,panel?.key].join('|')
  if(!indices.has(key))indices.set(key,new Int32Array(A.finishes.length).fill(-1))
  const rows=indices.get(key)
  return finish=>{
    if(rows[finish]>=0)return rows[finish]
    const f=A.finishes[finish]
    const emission=f.slice(8,11)
    const dim=panel&&finish===panelId?Array(3).fill(panel.level):changes[finish]||night.lamps[finish]||emission
    const base=f.slice(0,3)
    const nightOnly=item.path[0]==='Reading lights'
    const row=[...base,f[4],...emission,f[5],...dim,f[11],tex,evening,alpha===2?.754:0,inside?1:0]
    if(nightOnly)row[4]=row[5]=row[6]=0
    assert(row.length===16&&row.every(Number.isFinite))
    rows[finish]=palettes.length
    palettes.push(row)
    return rows[finish]
  }
}

await ready
const handle=fs.openSync(path.join(folder,key+'.geo'),'w')
let n=0,t=0,c=0
const bounds=new Box3(),point=new Vector3()
const write=a=>{assert.equal(fs.writeSync(handle,a),a.byteLength)}
write(new Uint32Array(4))
for(const [filename,bank] of source){
  const stream=inflate(fs.readFileSync('build/web/'+filename+'.bin'))
  for(const [mid,instances] of bank){
    const m=meshes[mid]
    const prims=unpack(stream,(m.hf||m.lf)[1],m.h||m.l)
    for(const obj of instances){
      const tr=obj.transform.elements
      for(const prim of prims){
        const {position,uv,finish,alpha,tex}=prim
        if(alpha===1)continue // cutout lettering has no bearing on the lighting
        const rows=materialMap(obj,tex,alpha)
        const count=finish.length
        const vertices=new Float32Array(count*6)
        const ids=new Uint32Array(vertices.buffer)
        for(let i=0,k=0;i<count;i++,k+=6){
          const x=position[3*i],y=position[3*i+1],z=position[3*i+2]
          vertices[k]=x*tr[0]+y*tr[4]+z*tr[8]+tr[12]
          vertices[k+1]=x*tr[1]+y*tr[5]+z*tr[9]+tr[13]
          vertices[k+2]=x*tr[2]+y*tr[6]+z*tr[10]+tr[14]
          if(study&&obj.inside)bounds.expandByPoint(point.fromArray(vertices,k))
          ids[k+3]=rows(finish[i])
          if(uv){vertices[k+4]=uv[2*i];vertices[k+5]=uv[2*i+1]}
        }
        const index=new Uint32Array(prim.index.length)
        for(let i=0;i<index.length;i++)index[i]=n+prim.index[i]
        write(new Uint32Array([count,index.length]))
        write(vertices);write(index)
        if(gear)tracking.push(obj.link)
        c++;n+=count;t+=index.length/3
      }
    }
  }
}
write(new Float32Array(palettes.flat()))
fs.writeSync(handle,new Uint32Array([n,t,c,palettes.length]),0,16,0)
fs.closeSync(handle)
if(gear)fs.writeFileSync(path.join(folder,'gear.motion'),JSON.stringify({tracking,reference,rails:rails.map(t=>t.toArray())}))
if(study)fs.writeFileSync(path.join(folder,key+'.bounds'),JSON.stringify([bounds.min.toArray(),bounds.max.toArray()]))
console.log(key,n,'vertices',t,'triangles',palettes.length,'per-instance finishes',c,'primitives')
