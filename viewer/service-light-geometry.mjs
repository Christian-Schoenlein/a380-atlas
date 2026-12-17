// Stream the exact viewer meshes in each sampled maintenance pose into the
// offline acceleration structure. Drive the nested hinges with the same
// interpolator as the maintenance sliders, including switched components.
import fs from 'node:fs'
import path from 'node:path'
import {Mechanisms} from './actuators.js'
import {ready,inflate,unpack} from './decode.js'

await ready
const {scenes,items,meshes,workshop}=JSON.parse(fs.readFileSync('build/web/manifest.json'))
const rig=new Mechanisms(workshop),where=process.argv[2]
const identity=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]
const files=new Map()
for(const id of scenes['48'].items){
  const o=items[id],m=meshes[o.mesh]
  // Keep the pressure shell, complete gear, structural members, and all
  // service machinery. Seats and fixtures on the sealed decks cannot cast
  // into these bays. Omit fine markings displaced above the outer hull.
  if((m.g>=9&&m.g<=18)||m.g===27||m.g===28||o.props?.['Painted fasteners'])continue
  if(/Frame fasteners to|APU shroud rivets|cheek rivets|Aperture surrounds|Lapped panel joints/i.test(o.name))continue
  const high=!!m.h&&(m.g===0||m.g===2||m.g===6||m.g===24||m.g>=59||
    m.g===53&&o.props?.layer==='Fan'||/Gear bay|Landing gear|APU|Belly fairing/.test(o.name))
  const [file,start]=high?m.hf:m.lf
  if(!files.has(file))files.set(file,[])
  files.get(file).push([o,start,high?m.h:m.l])
}
const ground=fs.readFileSync(path.join(where,'ground.geo'))
const faces=fs.readFileSync(path.join(where,'ground.idx'))
const poses=process.argv.slice(3).map(key=>{
  rig.values.fill(Number(key)/100)
  rig.pose()
  const file=path.join(where,key)
  const geo=fs.openSync(file+'.geo','w'),idx=fs.openSync(file+'.idx','w')
  fs.writeSync(geo,ground)
  fs.writeSync(idx,faces)
  return {key,positions:rig.world.map(m=>m.toArray()),visible:rig.visible.slice(),
    geo,idx,base:ground.length/16,tris:faces.length/12}
})
for(const [file,placements] of files){
  const block=inflate(fs.readFileSync('build/web/'+file+'.bin')),cache=new Map()
  for(const [o,start,primitives] of placements){
    if(!cache.has(start))cache.set(start,unpack(block,start,primitives))
    for(const {position,finish,index,alpha} of cache.get(start)){
      if(alpha)continue
      const data=new Float32Array(finish.length*4),u=new Uint32Array(data.buffer)
      const keys=new Uint32Array(index.length)
      for(const pose of poses){
        const p=o.props
        if(p?.swing&&!pose.visible[p.node])continue
        const world=p?.swing?pose.positions[p.node]:o.matrix||identity
        for(let v=0;v<finish.length;v++){
          const x=position[3*v],y=position[3*v+1],z=position[3*v+2]
          for(let d=0;d<3;d++)data[v*4+d]=world[d]*x+world[d+4]*y+world[d+8]*z+world[d+12]
          u[v*4+3]=finish[v]
        }
        for(let j=0;j<index.length;j++)keys[j]=pose.base+index[j]
        fs.writeSync(pose.geo,data)
        fs.writeSync(pose.idx,keys)
        pose.base+=finish.length
        pose.tris+=keys.length/3
      }
    }
  }
}
for(const pose of poses){
  fs.closeSync(pose.geo)
  fs.closeSync(pose.idx)
  console.log(pose.key+'% open',pose.base,'world vertices',pose.tris,'triangles')
}
