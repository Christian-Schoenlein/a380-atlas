// The physical spline was fitted in seconds, including the trajectories of
// the returning shells. Keep those parameters separate from playback time.
export const path={
  engine:11.35, core:14.65, pull:17.08, join:18.76, wide:19.42, board:20.60,
  cockpit:24.48, cabin:27.58
}
const wide=18.94, cockpit=21.66, firstCut=24.36
// Integrate a smooth velocity change plus a single acceleration pulse.
// The area under the pulse is the distance left to travel. Both ends
// have the requested speed and zero acceleration, even when scrubbing.
function move(t,begin,end,from,to,enter,leave){
  const dt=end-begin,u=(t-begin)/dt
  const steady=dt*(enter*u+(leave-enter)*u*u*u*(1-.5*u))
  const extra=to-from-dt*.5*(enter+leave)
  return from+steady+extra*u*u*u*(10+u*(6*u-15))
}
export function cameraTime(t){
  if(t<=path.pull)return t
  if(t<wide)return move(t,path.pull,wide,path.pull,path.wide,1,.62)
  if(t<cockpit)return move(t,wide,cockpit,path.wide,path.cockpit,.62,1.56)
  return move(Math.min(t,firstCut),cockpit,firstCut,path.cockpit,path.cabin,1.56,.86)
}
// The progressive loader and the handoffs must agree down to the same
// frame. Invert the monotone path once, outside the render loop.
export function screenTime(position){
  let a=0,b=firstCut
  for(let i=0;i<48;i++){
    const t=(a+b)*.5
    if(cameraTime(t)<position)a=t
    else b=t
  }
  return b
}
export const overlap=.28
// Durations include the incoming and outgoing focus pulls.
const shots=[
  ['aisle',4.65,2.70],
  ['galley',3.35,1.03],
  ['washroom',3.8,.80],
  ['cabin',3.3,1.21],
  ['window',4.85,.08],
  ['cargo',3.4,.96],
  ['crew',3.63,.93]
]
export const cuts={
  engine:path.engine,core:path.core,pull:path.pull,wide,
  join:screenTime(path.join),board:screenTime(path.board),cockpit,firstCut
}
export const stages=[
  ['bank',1.18,.51],
  ['decks',2.43,1.81],
  ['far',1.26,5.55],
  ['ribs',2.36,5.8],
  ['engine',2.48,10.22],
  ['cockpit',3.96,cuts.board]
]
let cursor=firstCut
for(const [name,length,mb] of shots){
  cuts[name]=cursor
  stages.push([name,mb,cursor-overlap])
  cursor=Math.round((cursor+length-overlap)*1000)/1000
}
cuts.exit=cursor
export const duration=cuts.end=Math.round((cursor+2.81)*1000)/1000
export const studies=['cockpit',...shots.map(s=>s[0])]
export const details=['engine',...studies]
export const sequence=stages.map(s=>s[0])
