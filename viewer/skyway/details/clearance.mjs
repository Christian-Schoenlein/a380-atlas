// Test the compressed delivery meshes against the moving lens at 300 Hz.
// Also check the original exterior portrait and both moving handoffs.
import {MeshoptDecoder} from 'meshoptimizer/meshopt_decoder.module.js'
import {Vector3,Matrix4,PerspectiveCamera,Quaternion,Triangle,MathUtils} from 'three'
import {readFile} from 'node:fs/promises'
import {shotFile} from './assemble.mjs'
import {inflateSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {engineFrame,pose,localCamera} from './poses.js'
import {rotor,through} from '../flight/passage.js'
import {cuts,cameraTime,screenTime} from '../flight/itinerary.js'
import {timeline} from '../flight/director.js'

const base=(process.env.FOLDER||'build/skyway')+'/details/'
const point=new Vector3(),target=new Vector3(),axis=new Vector3(1,0,0)
const tri=new Triangle()
const frame=new Matrix4().fromArray(engineFrame),convert=frame.clone().invert()
const orientation=new Quaternion().setFromRotationMatrix(frame)
const offset=new Vector3(-7.3,-43.5,11.1)
const {smoothstep:step}=MathUtils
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
// The continuous flight must reproduce the original standalone orbit,
// including the canted engine axis and the lens in portrait orientation.
const original=new PerspectiveCamera(),actual=new PerspectiveCamera()
for(const aspect of [390/844,1,16/9,2.4]){
  for(let i=0;i<=198;i++){
    const u=i/198,t=MathUtils.lerp(cuts.engine,cuts.core,u)
    const {passage}=through(t,aspect,0)
    localCamera(original,pose('engine',aspect,u))
    original.position.applyMatrix4(frame).add(offset)
    original.quaternion.premultiply(orientation).normalize()
    localCamera(actual,passage)
    assert(actual.position.distanceTo(original.position)<1e-6,'Engine orbit moved')
    assert(actual.quaternion.angleTo(original.quaternion)<1e-6,'Engine framing changed')
    assert(Math.abs(actual.fov-original.fov)<1e-6,'Engine lens changed')
    assert(Math.abs(passage.section-(-2.24+5.23*step(u,.031,.61)))<1e-6,'Cowl timing changed')
    assert(Math.abs(rotor(t,0)-220-(t-10)*3*Math.PI/4)<1e-6,'Fan slowed during orbit')
  }
}
function camera(time,aspect){
  const shot=timeline(aspect,null,time,time)
  return {spread:shot.spread??0,...(shot.passage??pose(shot.detail,aspect,shot.progress))}
}
for(const name of ['engine','cockpit']){
  const engine=name==='engine',list=await load(name)
  const a=engine?cuts.engine:screenTime(22.12),b=engine?cuts.join:cuts.firstCut
  const samples=Math.ceil((b-a)*300)
  let distance=engine?1:.6,hit,last,minSpeed=Infinity
  for(let f=0;f<=samples;f++){
    // Sample the outgoing camera up to its last instant, before the next study takes over.
    const t=f===samples?b-1e-8:a+f*(b-a)/samples
    const {eye,open=0,spread}=camera(t,1.77)
    const centre=new Vector3(...eye)
    if(last)minSpeed=Math.min(minSpeed,last.distanceTo(centre)*samples/(b-a))
    last=centre.clone()
    if(engine){
      centre.sub(offset).applyMatrix4(convert)
      // Include the complete cowling even when it is cut away.
      assert(Math.hypot(centre.y,centre.z)>2.1||centre.x<0,'Lens left the exterior engine orbit')
    }
    for(const item of list)for(let j=0;j<(item.twice?2:1);j++){
      point.copy(centre)
      if(engine){
        const angle={LP:rotor(t,0),IP:t*5*Math.PI/4,HP:-t*7*Math.PI/4}[item.spin]||0
        point.applyAxisAngle(axis,-angle-Math.PI*j)
      }else if(item.spin==='Port'){
        const s=cameraTime(t),f=step(s,18.76,21.27)*(1-step(s,21.66,23.1))
        point.sub(new Vector3(10*f,-8*step(s,18.76,21.57)*open,-8*f))
      }else point.sub(new Vector3(-11,0,4.8).multiplyScalar(step(spread,.19,.9)))
      const d=nearest(item,point,distance)
      if(d<distance){distance=d;hit=[item.spin,t]}
    }
  }
  console.log(name, samples+1,'positions; nearest surface',hit,Math.round(distance*1000),'mm')
  console.log(name,'minimum speed',minSpeed.toFixed(3),'m/s')
  assert(distance>.045,'Lens swept into the model')
  assert(minSpeed>.3,'Camera came to rest during '+name)
}
for(const t of [cuts.core,cuts.cockpit])for(const aspect of [390/844,16/9]){
  const h=.00001
  const vector=t=>{
    const {eye,target,bank,height}=camera(t,aspect)
    const forward=new Vector3(...target).sub(new Vector3(...eye)).normalize()
    return [...eye,...forward.toArray(),bank,height]
  }
  const before=vector(t-h),at=vector(t),after=vector(t+h)
  const error=Math.max(...at.map((v,k)=>Math.abs((after[k]-2*v+before[k])/h)))
  console.log('Handoff',t,'aspect',aspect.toFixed(2),'velocity error',error)
  assert(error<.001,'Mismatched velocity at '+t)
}
