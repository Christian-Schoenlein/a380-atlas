// Distance to the entire survey model, including occluded triangles,
// and to the final delivery geometry after pruning and quantisation.
import {MeshoptDecoder} from 'meshoptimizer/meshopt_decoder.module.js'
import {Vector3,Triangle} from 'three'
import {readFile} from 'node:fs/promises'
import {shotFile} from '../assemble.mjs'
import {inflateSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {aislePose} from './poses.js'
const base=(process.env.FOLDER||'build/skyway')+'/details/'
const tri=new Triangle(),target=new Vector3()
const groups=128*3
await MeshoptDecoder.ready
function bounds(xyz,index){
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
  return boxes
}
async function survey(){
 const raw=await readFile(process.env.SURVEY||'qa/skyway/v4-aisle/aisle.geo')
 const src=new Float32Array(raw.buffer,raw.byteOffset,raw.length/4)
 const ix=new Uint32Array(raw.buffer,raw.byteOffset,raw.length/4)
 const [v,n,c]=ix,xyz=new Float32Array(v*3),index=new Uint32Array(n*3)
 let u=4,i=0,j=0
 for(let k=0;k<c;k++){
   const vn=ix[u++],in_=ix[u++]
   for(let z=0;z<vn;z++){
     xyz[i++]=src[u];xyz[i++]=src[u+1];xyz[i++]=src[u+2];u+=6
   }
   index.set(ix.subarray(u,u+in_),j);j+=in_;u+=in_
 }
 assert.equal(index.length,j)
 return [{index,xyz,boxes:bounds(xyz,index)}]
}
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
    const boxes=bounds(xyz,index)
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

for(const [label,meshes] of [['Source cabin',await survey()],['Delivery',await load('aisle')]]){
 const steps=1395
 let minimum=1,closest,peak=0,maxRadius=0,last
 for(let i=0;i<=steps;i++){
  const t=i/steps,{eye}=aislePose(1.7,t)
  const p=new Vector3(...eye)
  if(last)peak=Math.max(peak,p.distanceTo(last)*300)
  last=p
  for(const a of [.39,.48,.8,1,1.3,1.78,2.14,2.62]){
   const h=aislePose(a,t).height
   maxRadius=Math.max(maxRadius,.023*Math.hypot(1,h/2,a*h/2))
  }
  for(const m of meshes){
   const d=nearest(m,p,minimum)
   if(d<minimum){minimum=d;closest=t}
  }
 }
 const pointer=Math.sqrt(2)*.009
 const margin=minimum-maxRadius-pointer-peak/300
 console.log(label,JSON.stringify({peak,minimum,closest,maxRadius,pointer,margin}))
 assert(margin>.01,'Lens too close')
}
