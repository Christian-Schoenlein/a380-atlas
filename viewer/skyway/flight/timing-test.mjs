// Run from the repository root. No browser, GPU or network required.
import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import {inflateSync} from 'node:zlib'
import {Vector3,Object3D,PerspectiveCamera} from 'three'
import {timeline,pose} from './director.js'
import {defaultTake,takes} from './choices.js'
import {engineFrame,localCamera} from '../details/poses.js'
import {path,cuts,stages,studies,duration,screenTime,cameraTime,overlap} from './itinerary.js'
import {separate,releaseMotion} from './separation.js'
import {through,rotor} from './passage.js'
import {movies} from '../inflight/panel.js'

const base=process.env.FOLDER||'build/skyway'
const bytes=inflateSync(await readFile(base+'/air/cruise.jet'))
const meta=JSON.parse(bytes.toString('utf8',4,4+bytes.readUInt32LE(0)))
assert.equal(takes[defaultTake][0],'Zero G')
assert.equal(defaultTake,10)
assert.equal(timeline(16/9,meta,8.4,7.32).take,defaultTake,'Default film capture')
assert.equal(timeline(16/9,meta,11,9.4).take,undefined,'End of separation')
const close=(a,b,tol=1e-8)=>assert(Math.abs(a-b)<tol,`${a} vs ${b}`)
const eps=1e-5
const slope=t=>(cameraTime(t+eps)-cameraTime(t-eps))/(2*eps)
for(const [t,p] of [[cuts.pull,path.pull],[cuts.wide,path.wide],[cuts.board,path.board],
  [cuts.cockpit,path.cockpit],[cuts.firstCut,path.cabin]]){
  close(screenTime(p),t)
  close(cameraTime(t),p)
  if(t<cuts.firstCut)close(slope(t-eps),slope(t+eps),1e-4)
}
let peak=0
for(let t=0;t<cuts.firstCut-eps;t+=1/300){
  const v=slope(t)
  assert(v>0,'Reversing camera at '+t)
  if(t<cuts.pull-eps)close(v,1)
  peak=Math.max(peak,v)
}
assert(peak>2&&slope(cuts.wide)<.75)
for(const aspect of [.46,1.6,2.4]){
  for(let t=cuts.engine;t<cuts.pull;t+=1/60){
    const shot=timeline(aspect,meta,3+t,t,0,0,3)
    assert.deepEqual(shot,through(t,aspect,rotor(t,3)))
  }
}
assert.deepEqual(stages.map(r=>r[2]),stages.map(r=>r[2]).sort((a,b)=>a-b))
for(const [i,name] of studies.entries()){
  const begin=cuts[name]-(i?overlap:0),end=cuts[studies[i+1]||'exit']
  const midpoint=(begin+end)/2
  const shot=timeline(1.7,meta,midpoint,midpoint)
  assert.equal(shot.detail,name)
  if(i){
    const at=cuts[name]-overlap/2
    const frame=timeline(.46,meta,at,at)
    close(frame.mix,.5)
    assert.equal(frame.into.detail,name)
    close(stages.find(([key])=>key===name)[2],begin)
  }
}
close(duration,movies.find(r=>r.id==='flight').duration,1/60+.00001)
const positions=new Map()
for(const {code,delta} of meta.assembly){
  const obj=new Object3D(),motion=releaseMotion(code,meta.assembly)
  const piece={delta:new Vector3(...delta),motion,obj}
  const at=t=>{separate(piece,t);return obj.position.clone()}
  close(at(5.74).length(),0)
  close(at(9.4).distanceTo(piece.delta),0)
  const middle=at(7.7)
  const sequence=[8.31,7.77,6.11,9.4,7.7]
  for(const t of sequence)at(t)
  close(middle.distanceTo(obj.position),0)
  for(const t of [motion.start,motion.end]){
    const v1=at(t).sub(at(t-eps)).divideScalar(eps)
    const v2=at(t+eps).sub(at(t)).divideScalar(eps)
    assert(v1.distanceTo(v2)<.01,code+' speed jumps at '+t)
  }
  // Measure travel in the joint's own coordinates. A closed cowl is
  // already moving through space on the wing before it releases.
  const fraction=time=>separate(piece,time)
  const cross=n=>{
    let a=motion.start,b=motion.end
    for(let i=0;i<24;i++){
      const m=(a+b)/2
      if(fraction(m)<n)a=m
      else b=m
    }
    return b
  }
  const travel=cross(.9)-cross(.1)
  assert(travel>=.18&&travel<.35,code+' impulse '+travel)
  const overshoot=fraction(motion.start+(motion.end-motion.start)*.56)
  assert(overshoot>1.03&&overshoot<1.09)
  positions.set(code,{...motion,at})
}
assert(positions.get('fin').start<positions.get('wingL').start)
assert(positions.get('wingL').start<positions.get('main').start)
for(let i=1;i<=4;i++){
  const wing='wing'+(i<3?'L':'R')
  for(const [a,b] of [[wing,'cap'+wing.at(-1)],[wing,'pylon'+i],['pylon'+i,'engine'+i],['engine'+i,'cowl'+i]]){
    const parent=positions.get(a),child=positions.get(b)
    assert(child.start>parent.start&&child.end>parent.end)
    for(let t=6;t<=child.start;t+=.011)close(parent.at(t).distanceTo(child.at(t)),0)
  }
}

// Check what moves on the screen. The world camera can still be moving
// while a counter-pan makes the visible aircraft appear to stop.
const pivot=new Vector3().fromArray(engineFrame,12).add(positions.get('engine2').at(9.4))
const fan=[pivot,...[0,1,2,3].map(i=>pivot.clone().add(new Vector3(0,1.5*Math.cos(i*Math.PI/2),1.5*Math.sin(i*Math.PI/2))))]
const body=[[1,0,6],[66,0,8],[33,-15,7],[33,15,7],[50,-74,26],[50,74,26]].map(p=>new Vector3(...p))
for(const aspect of [.46,.75,1,1.28,1.63,1.78,2.4]){
  const camera=new PerspectiveCamera(35,aspect)
  function screen(t,marks){
    const state=timeline(aspect,meta,3+t,t)
    if(state.view)pose(camera,state.view)
    else localCamera(camera,state.passage)
    return marks.flatMap(point=>{
      const p=point.clone().project(camera)
      return [p.x*aspect*.5,p.y*.5]
    })
  }
  const diff=(a,b,h)=>a.map((v,i)=>(v-b[i])/h)
  for(const [a,b,marks,floor] of [[8.35,9.55,body,.075],[10.61,11.44,fan,.07]]){
    let slow=Infinity
    for(let i=0;i<=(b-a)*120;i++){
      const t=a+i/120
      const v=diff(screen(t+eps,marks),screen(t-eps,marks),2*eps)
      // Express speeds in short screen edges/s, also on a tall phone.
      slow=Math.min(slow,Math.hypot(...v)/Math.sqrt(marks.length)/Math.min(1,aspect))
    }
    assert(slow>floor,'Camera stalled near '+a+' at aspect '+aspect+': '+slow)
  }
  // Position and velocity agree across the switch to the detailed orbit.
  const t=cuts.engine,mid=screen(t,fan)
  const incoming=diff(mid,screen(t-eps,fan),eps)
  const outgoing=diff(screen(t+eps,fan),mid,eps)
  incoming.forEach((v,i)=>close(v,outgoing[i],.001))
}
console.log(positions.size,'assemblies;',studies.length,'studies;',duration,'s')
console.log('Wide to flight deck',path.cockpit-path.wide,'→',cuts.cockpit-cuts.wide,'seconds, peak path rate',peak.toFixed(3))
