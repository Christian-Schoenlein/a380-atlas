// Bake from the actual decoded room, in the same Z-up metres as vSurface.
import fs from 'node:fs'
import {Matrix4,Quaternion,Vector3} from 'three'
import {ready,inflate,unpack} from './decode.js'
await ready
const {items,meshes,scenes,travel,assembly}=JSON.parse(fs.readFileSync('build/web/manifest.json'))
const [tmp,key]=process.argv.slice(2)
const stage=scenes[key.split('-')[0]]
if(key==='45'){
  // Full travel keeps all 60 blocks apart. The viewer carries their
  // lighting back in the same local coordinates during reassembly.
  for(const [index,id] of stage.items.entries()){
    const item=items[id]
    const matrix=new Matrix4()
    if(item.matrix)matrix.fromArray(item.matrix)
    const {delta}=assembly.groups[assembly.membership[index]]
    for(let i=0;i<3;i++)matrix.elements[i+12]+=delta[i]
    item.matrix=matrix.toArray()
  }
}
// The removable bypass inspection sector has its own visibility track in
// trent_display.py. Its absence changes the incident lighting on the case.
const removed=it=>key==='39-open'&&it.props?.half==='Near'&&it.name.startsWith('Inspection •')
const list=stage.items.map(id=>items[id]).filter(it=>!removed(it)&&!it.props?.['Painted fasteners']&&!/Frame fasteners to|APU shroud rivets|cheek rivets|Aperture surrounds|Lapped panel joints/i.test(it.name))
const total=list.reduce((s,it)=>{
  const m=meshes[it.mesh]
  return s+(m.h||m.l).reduce((a,p)=>a+p[3]/3,0)
},0)
const files=new Map()
for(const it of list){
  const m=meshes[it.mesh]
  // On full decks keep large panels, simplify the small rows of duplicated
  // hardware. Every opaque placement remains a transport blocker.
  const hi=!!m.h&&(total<1.4e7||Math.max(...m.b.slice(3).map((v,i)=>v-m.b[i]))>4.6||it.name.includes('Door •'))
  const [file,start]=hi?m.hf:m.lf
  if(!files.has(file))files.set(file,[])
  files.get(file).push([it,start,hi?m.h:m.l])
}
const geo=fs.openSync(tmp+'/scene.geo','w'),idx=fs.openSync(tmp+'/scene.idx','w')
const id=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]
function placement(it){
  if(key!=='44-up'||it.props?.travel==null)return it.matrix||id
  // Use the last recorded pose of each joint, including the mirrored side.
  const row=travel.tracks[it.props.travel].slice(-10)
  return new Matrix4().compose(new Vector3().fromArray(row),new Quaternion().fromArray(row,3),new Vector3().fromArray(row,7)).elements
}
const lo=[1e6,1e6,1e6],hi=[-1e6,-1e6,-1e6]
let base=0,tris=0
for(const [file,placements] of files){
  const block=inflate(fs.readFileSync('build/web/'+file+'.bin')),cache=new Map()
  for(const [it,start,primitives] of placements){
    if(!cache.has(start))cache.set(start,unpack(block,start,primitives))
    for(const {position,alpha,finish,index} of cache.get(start)){
      if(alpha)continue
      const world=placement(it)
      const data=new Float32Array(finish.length*4),u=new Uint32Array(data.buffer)
      for(let v=0;v<finish.length;v++){
        const x=position[3*v],y=position[3*v+1],z=position[3*v+2]
        for(let d=0;d<3;d++){
          const q=data[v*4+d]=world[d]*x+world[d+4]*y+world[d+8]*z+world[d+12]
          lo[d]=Math.min(lo[d],q);hi[d]=Math.max(hi[d],q)
        }
        u[v*4+3]=finish[v]
      }
      const keys=new Uint32Array(index.length)
      for(let j=0;j<index.length;j++)keys[j]=base+index[j]
      fs.writeSync(geo,data);fs.writeSync(idx,keys)
      base+=finish.length;tris+=index.length/3
    }
  }
}
fs.closeSync(geo);fs.closeSync(idx)
fs.writeFileSync(tmp+'/bounds.json',JSON.stringify({key,lo,hi,base,tris}))
console.log(key,base,'world-space vertices',tris,'triangles')
