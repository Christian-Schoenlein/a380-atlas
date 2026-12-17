// Angles in radians, dimensions in metres. The director and the drag controls
// use the same physical camera, so handing the aircraft over never resets it.
import {sensor} from './camera.js'
import {defaultTake} from './choices.js'
import {Vector3, MathUtils} from 'three'

const {lerp:mix,smoothstep:step,smootherstep:ease,clamp}=MathUtils
const {atan2,asin,hypot,sin,cos,max,exp,log}=Math
const approach=(a,b,t)=>exp(mix(log(a),log(b),t))
const axis=new Vector3(0,0,1)
const target=new Vector3()
import {cuts,path,cameraTime,duration,studies,overlap} from './itinerary.js'
import {rotor,through} from './passage.js'
export {cuts,duration}

export function pose(camera,p){
  const {aim,yaw,alt,bank=0,distance,width,sx=0,sy=0,near}=p
  const forward=distance*cos(alt)
  target.fromArray(aim)
  camera.up.copy(axis)
  camera.position.set(forward*cos(yaw),forward*sin(yaw),distance*sin(alt)).add(target)
  camera.lookAt(target)
  camera.rotateZ(bank)
  camera.near=near??max(.032,distance*.085)
  camera.far=max(560,distance*3.1)
  sensor(camera,width/distance,sx,sy)
}
const portrait=aspect=>1-step(aspect,.63,1.34)

// The opening angle and lens shift reproduce the original Blender camera.
// Drift stays inside the eye cone used by the visibility pass on the GPU.
export function flyby(aspect,meta,time,x=0,y=0){
  const {world:m,focus,lens,sx,sy}=meta.camera
  const a=m[12]-focus[0],b=m[13]-focus[1],c=m[14]-focus[2]
  const radius=hypot(a,b,c)
  // Match the stack breakpoint in ui.css. Interpolating through the
  // title would put it across the tail on a nearly square tablet.
  const stacked=aspect<=1.1
  const square=step(aspect,.63,1.1)
  const scale=(stacked?mix(1.045,.978,square):.748)/max(1,aspect/2.29)
  const wobble=.015*sin(time*.27)+.013*sin(time*.56)+.021*x
  return {
    aim:focus, distance:radius+1.15*sin(time*.466),
    width:radius*36/lens/scale*(1+.012*sin(time*.365)),
    yaw:atan2(b,a)+wobble,
    alt:asin(c/radius)+.017*sin(time*.429)+.014*y,
    bank:asin(m[2]/Math.sqrt(1-m[10]*m[10]))+.016*sin(time*.37)-.012*x,
    sx:sx*scale-(stacked?0:.126)+.005*sin(time*.39),
    sy:sy*scale+((stacked?-.169-.041*square:0)+.006*sin(time*.59))/aspect
  }
}

// Every pose is seekable. No incrementally integrated camera or object
// transforms accumulate if the visitor scrubs, skips, pauses or replays.
export function interpolate(a,b,t){
  const d=b.yaw-a.yaw
  return {
    aim:a.aim.map((v,i)=>mix(v,b.aim[i],t)),
    yaw:a.yaw+atan2(sin(d),cos(d))*t,
    alt:mix(a.alt,b.alt,t),bank:mix(a.bank||0,b.bank||0,t),
    distance:approach(a.distance,b.distance,t),width:approach(a.width,b.width,t),
    sx:mix(a.sx||0,b.sx||0,t), sy:mix(a.sy||0,b.sy||0,t)}
}
export function flying(aspect,kind='flight'){
  const narrow=portrait(aspect)
  const wide=max(1,aspect/2.17)
  if(kind==='cutaway')return {
    aim:[38.5,0,8.15],distance:147,width:wide*mix(87,86,narrow),
    bank:-.021-narrow*.60,yaw:1.602,alt:.069,sy:-.031/aspect}
  if(kind==='assembly')return {
    aim:[36,0,6],distance:274,width:mix(max(184,115*aspect),125,narrow),
    bank:.045-narrow*1.52,yaw:mix(2.727,3.01,narrow),alt:.453,sy:-.028/aspect,sx:-.058+.077*narrow}
  return {
    aim:[35,0,7.15],distance:132,width:mix(max(87,43.5*aspect),79,narrow),
    bank:.115-.605*narrow,yaw:2.538,alt:.17,sy:-.014/aspect,sx:-.112+.03*narrow}
}

export function timeline(aspect,meta,time,t,x=0,y=0,epoch=time-t){
  if(t<=0)return {view:flyby(aspect,meta,time,x,y)}
  const phone=portrait(aspect)
  const wide=max(1,aspect/2.24)
  const turn=step(t,.04,2.56), scan=step(t,1.31,5.74), apart=ease(t,5.74,9.4)
  // Carry momentum from the first bank through the side elevation.
  const reveal=ease(t,1.84,5.53)
  const sweep=clamp((t-1.84)/(5.53-1.84),0,1)
  const cover=ease(t,5.86,6.82)
  const edge=75-76*(.55*sweep+.45*reveal)+77*cover
  const diagram=step(t,1.19,2.18)*(1-step(t,5.29,5.74))+.89*step(t,5.83,6.17)*(1-step(t,6.59,6.92))
  const frame={rotorAngle:rotor(t,epoch),cut:edge,diagram,spread:apart,side:1,
    openness:step(t,1.43,1.82)*(1-step(t,6.81,6.93)),
    dusk:.28*diagram+.847*step(t,5.7,8.65)-.49*step(t,9.78,11.38)}
  if(t<cuts.engine){
    const start=flyby(aspect,meta,time,x,y)
    const close=step(t,1.4,3.8)*(1-step(t,3.85,5.96))
    const side={
      aim:[37.8+close*(edge-36)*.45,0,8.8-close*1.68],
      distance:146-close*19,
      yaw:mix(1.372,1.77,scan),alt:mix(.11,.061,scan),
      bank:-.108+.138*scan-phone*(.865+.197*close),
      width:(90-close*mix(29,36,phone)-phone*12)*wide,
      sy:(-.009-.018*scan)/aspect}
    const view=interpolate(start,side,turn)
    // Movie captures use this frame directly. The player and comparison
    // views can override the default without changing the camera.
    if(t>5.74&&t<9.4){
      frame.release=t
      frame.take=defaultTake
    }
    const expansion=step(t,5.44,9.5)
    const swirl=.52*ease(t,5.36,10.36)+.48*step(t,5.44,10.67)
    const arc=ease(t,5.42,7.21)*(1-ease(t,7.21,9.56))
    const square=step(aspect,.515,.92)*(1-step(aspect,.92,1.31))
    const width=mix(max(179,103*aspect),114,phone)*(1+.222*square)
    const lift=step(t,6.12,7.57)*(1-step(t,7.57,8.94))
    const clearance=lift*(.073+.045*step(aspect,1.71,2.4))
    const rolled={
      aim:[36,0,6],distance:248,
      yaw:1.77+1.88*swirl,alt:.061+.468*step(t,5.53,8.75)+.064*arc,
      bank:mix(side.bank,.064-1.534*phone,expansion)-.18*arc,
      width:mix((90-phone*12)*wide,width,step(t,5.68,8.32))*(1+clearance),sy:0,
      sx:mix(-.069,.064,phone)*step(t,5.99,7.94)*(1-step(t,7.74,9.16))}
    const roll=interpolate(view,rolled,expansion)
    roll.yaw=mix(view.yaw,rolled.yaw,step(t,5.44,6.4))
    roll.alt=mix(view.alt,rolled.alt,step(t,5.44,6.4))
    roll.width=mix(view.width,rolled.width,step(t,5.44,6.15))
    roll.sx-=.073*(1-phone)*ease(t,6.32,7.29)*(1-ease(t,7.36,8))
      +.116*phone*ease(t,6.02,6.64)*(1-ease(t,6.69,7.74))
    roll.sy+=(1-phone)*(.068*lift+.022*ease(t,8.06,8.85))/aspect
    frame.view=roll
    if(t>8.34){
      frame.view=approachFan(roll,t,aspect)
      frame.lock=step(t,8.95,11.33)
      frame.passBy=step(t,10.06,11.06)**2
    }
    return frame
  }
  if(t<cuts.cockpit){
    const shot=through(cameraTime(t),aspect,rotor(t,epoch))
    // Sample a short exposure centred on the two rapid moves. The
    // slow fan orbit and the controls inside the cockpit stay tack sharp.
    const pulse=step(t,17.22,17.46)*(1-step(t,17.91,18.26))+
      step(t,19.46,20.05)*(1-step(t,21.13,21.45))
    if(pulse>0){
      const eye=shot.passage.eye
      const mark=t<cuts.wide?[19.3,-58.1,14.3]:[3.1,0,6.94]
      const distance=hypot(eye[0]-mark[0],eye[1]-mark[1],eye[2]-mark[2])
      shot.shutter={distance,next:through(cameraTime(t+pulse/118),aspect,0).passage}
    }
    return shot
  }
  const detail=i=>{
    const name=studies[i],next=studies[i+1]||'exit'
    const a=cuts[name]-(i?overlap:0),b=cuts[next]
    const progress=i===0?(cameraTime(t)-path.cockpit)/(path.cabin-path.cockpit):(t-a)/(b-a)
    return {detail:name,progress:clamp(progress,0,1),dusk:.04}
  }
  for(let i=0;i<studies.length;i++){
    const end=cuts[studies[i+1]||'exit']
    if(t>=end)continue
    const frame=detail(i)
    if(t>end-overlap){
      frame.mix=step(t,end-overlap,end)
      frame.into=i===studies.length-1?departure(aspect,t):detail(i+1)
    }
    return frame
  }
  return departure(aspect,t)
}

// Extend the real fan orbit back into the approach. At the join the
// sample has unit speed, so position, lens and roll meet in motion.
// Scale the remaining pan by the field width so the long push-in
// keeps the engine in frame as the lens narrows.
function approachFan(roll,t,aspect){
  const sample=cuts.engine-.58*Math.tanh((cuts.engine-t)/.58)
  const {eye,target,height,bank}=through(sample,aspect,0).passage
  const [a,b,c]=eye.map((v,i)=>v-target[i])
  const distance=5.96
  const aim=eye.map((v,i)=>v+distance*(target[i]-v))
  const entry={aim,distance,yaw:atan2(b,a),alt:asin(c),bank,width:height*aspect*distance}
  const move=interpolate(roll,entry,ease(t,8.86,cuts.engine))
  const offset=(1-ease(t,8.34,cuts.engine))*move.width/roll.width
  move.aim=aim.map((v,i)=>mix(v,roll.aim[i],offset))
  return move
}

function departure(aspect,t){
  const u=clamp((t-cuts.exit+overlap)/(cuts.end-cuts.exit+overlap),0,1)
  const passage=1-(1-u)**2.96
  const final=flying(aspect)
  const view=interpolate({aim:[2.25,0,6.88],distance:6.4,width:7.3,yaw:3.021,alt:.102,bank:-.05},final,passage)
  view.aim=final.aim.map((v,i)=>mix([2.25,0,6.88][i],v,step(passage,.6,1)))
  return {view}
}
