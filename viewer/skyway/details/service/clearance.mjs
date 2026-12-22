// Verify minimum distance to the delivered, quantized surfaces at 300 Hz.
import {MeshoptDecoder} from 'meshoptimizer/meshopt_decoder.module.js'
import {Vector3,Triangle} from 'three'
import {readFile} from 'node:fs/promises'
import {shotFile} from '../assemble.mjs'
import {inflateSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {servicePose} from './poses.js'
const base=(process.env.FOLDER||'build/skyway')+'/details/'
const point=new Vector3(),target=new Vector3(),tri=new Triangle()
const groups=128*3
await MeshoptDecoder.ready

async function load(name){
  const packed=inflateSync(await readFile(await shotFile(base,name)))
  const n=packed.readUInt32LE(0)
  const {parts}=JSON.parse(packed.toString('utf8',4,n+4))
  let p=n+4
  for(const a of parts){
    const verts=new Uint16Array(a.v*a.stride/2),index=a.v>65535?new Uint32Array(a.n):new Uint16Array(a.n)
    MeshoptDecoder.decodeVertexBuffer(new Uint8Array(verts.buffer),a.v,a.stride,packed.subarray(p,p+a.vs));p+=a.vs
    MeshoptDecoder.decodeIndexBuffer(new Uint8Array(index.buffer),a.n,index.BYTES_PER_ELEMENT,packed.subarray(p,p+a.is));p+=a.is
    const xyz=new Float32Array(3*a.v)
    for(let i=0;i<a.v;i++)for(let j=0;j<3;j++)
      xyz[i*3+j]=a.min[j]+a.span[j]*verts[i*a.stride/2+j]/65535
    const boxes=new Float32Array(Math.ceil(index.length/groups)*6)
    for(let i=0,o=0;i<index.length;i+=groups,o+=6){
      boxes.fill(Infinity,o,o+3);boxes.fill(-Infinity,o+3,o+6)
      const end=Math.min(i+groups,index.length)
      for(let j=i;j<end;j++){
        for(let k=0;k<3;k++){
          const v=xyz[index[j]*3+k]
          if(v<boxes[o+k])boxes[o+k]=v
          if(v>boxes[o+k+3])boxes[o+k+3]=v
        }
      }
    }
    Object.assign(a,{xyz,index,boxes})
  }
  return parts
}
function nearest({boxes,xyz,index},p,best){
  const {x,y,z}=p
  for(let o=0,i=0;o<boxes.length;o+=6,i+=groups){
    if(boxes[o]>x+best||boxes[o+1]>y+best||boxes[o+2]>z+best||
       boxes[o+3]<x-best||boxes[o+4]<y-best||boxes[o+5]<z-best)continue
    for(let j=i,e=Math.min(index.length,i+groups);j<e;j+=3){
      tri.a.fromArray(xyz,index[j]*3);tri.b.fromArray(xyz,index[j+1]*3);tri.c.fromArray(xyz,index[j+2]*3)
      const d=tri.closestPointToPoint(p,target).distanceTo(p)
      if(d<best)best=d
    }
  }
  return best
}

for(const [name,seconds] of [['galley',3.35],['washroom',3.8]]){
 const list=await load(name),samples=Math.ceil(seconds*300)
 let distance=.5,hit,minSpeed=Infinity,maxSpeed=0
 for(const aspect of [390/844,1,16/9,2.4]){
  for(const [x,y] of [[0,0],[1,1],[1,-1],[-1,1],[-1,-1]]){
   let last=null
   for(let i=0;i<=samples;i++){
    const t=i/samples,{eye}=servicePose(name,aspect,t,x,y)
    point.fromArray(eye)
    if(last){
     const speed=last.distanceTo(point)*samples/seconds
     minSpeed=Math.min(minSpeed,speed)
     maxSpeed=Math.max(maxSpeed,speed)
    }
    last=point.clone()
    for(const part of list){
     const d=nearest(part,point,distance)
     if(d<distance){distance=d;hit=[aspect,x,y,t]}
    }
   }
  }
 }
 console.log(name,(samples+1)*20,'positions. Nearest surface',distance*1000,'mm at',hit,'speed range',minSpeed,maxSpeed,'m/s')
 assert(distance>.045,'Lens swept into the model')
 assert(minSpeed>.092,'Motion stalled in '+name)
}
