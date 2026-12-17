// Compare every position and normal in the compact animation layout to
// its decoded value in the offline edition. No display or GPU required.
import * as T from 'three'
import {MeshoptDecoder} from 'meshoptimizer'
import {inflateSync} from 'node:zlib'
import {readFile} from 'node:fs/promises'
import path from 'node:path'
import {ready,unpack} from '../decode.js'
import {readShapes} from './stream/shapes.js'
import {assignShapes} from './stream/shape-attributes.js'

const base=process.argv[2]||'build/skyway'
const bytes=file=>readFile(path.join(base,file+'.bin'))
const json=async file=>JSON.parse(inflateSync(await bytes(file)))
const {data}=await json('Atlas/stream/catalogue')
const [names,meta]=await json('dawn/horizon/view')
await ready
const packets=new Map()
function track(file,start,layout){
  if(!layout.some(p=>p[8]?.length))return
  const queue=packets.get(file)||[]
  packets.set(file,queue)
  queue.push({start,layout})
}
for(const m of data.meshes)for(const level of ['h','l']){
  const ref=m[level+'f']
  if(ref)track('Atlas/stream/'+ref[0],ref[1],m[level])
}
for(const [k,off,_,layout] of meta)track('dawn/horizon/'+names[k],off,layout)
let checked=0,total=0,compact=0,full=0
for(const [file,list] of packets){
  const payload=await bytes(file)
  const buffer=inflateSync(payload.subarray(12,12+payload.readUInt32LE(0)))
  for(const {start,layout} of list){
    const original=unpack(buffer,start,layout)
    let off=start
    for(const [j,row] of layout.entries()){
      off+=row[5]+row[6]
      if(!row[8]?.length)continue
      const field=readShapes(MeshoptDecoder,buffer,off,row[2],row[8])
      off=field.offset
      const g=new T.BufferGeometry()
      compact+=assignShapes(g,field)
      checked++
      for(const [t,p] of original[j].targets.entries()){
        const a=g.morphAttributes.position[t],b=g.morphAttributes.normal[t]
        full+=p.delta.byteLength+p.normal.byteLength
        if(3*a.count!==p.delta.length||3*b.count!==p.normal.length)throw Error('Vertex count in '+file)
        for(let i=0;i<a.count;i++)for(let d=0;d<3;d++){
          if(a.getComponent(i,d)!==p.delta[3*i+d]||b.getComponent(i,d)!==p.normal[3*i+d])
            throw Error([file,off,j,t,i,d].join(' '))
          total+=2
        }
      }
    }
  }
}
if(!checked)throw Error('Missing pose data')
console.log({checked,total,compact,full})
