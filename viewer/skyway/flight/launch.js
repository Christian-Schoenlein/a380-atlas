// The launch edit in real time. Source seconds refer to the original
// physical camera path, also used to render the longer seatback film.
import {MathUtils} from 'three'
import {interpolate} from './director.js'
import {cuts as source, stages as packets} from './itinerary.js'

const {lerp:mix, smoothstep:step, smootherstep:ease, clamp}=MathUtils
const keys=[
  [0,.28],[1.56,1.52],[2.27,2.52],[3.96,4.78],[5,5.91],[5.87,6.98],
  [7.6,8.38],[8.49,9.12],[9.85,10.94],[10.61,11.67],[11.68,13.07],
  [12.5,14.31],[13.74,16.79],[14.58,18.34],[15,18.94],[15.85,19.93],
  [16.68,21.29],[17.39,22.07],[18.75,24.22]
]
// Integrate the eased change in camera speed across each edit point.
// This is a pure function of the sound cue, including on a backwards seek.
export function transport(t){
  let rate=(keys[1][1]-keys[0][1])/keys[1][0]
  let time=keys[0][1]+t*rate
  for(let i=1;i<keys.length-1;i++){
    const [x,y]=keys[i],next=keys[i+1],newRate=(next[1]-y)/(next[0]-x)
    const d=Math.min(.31,.44*Math.min(x-keys[i-1][0],next[0]-x))
    if(t<x-d)break
    const z=clamp(.5+(t-x)/(d*2),0,1)
    time+=(newRate-rate)*(2*d*z**3*(1-.5*z)+Math.max(0,t-x-d))
    rate=newRate
  }
  return time
}

export function cue(position){
  let a=0,b=keys.at(-1)[0]
  for(let k=0;k<36;k++){
    const t=(a+b)*.5
    if(transport(t)<position)a=t
    else b=t
  }
  return b
}

// Mark in/out points on the same detailed cabin paths as the long film.
const cabins=[
  [24,'aisle',.024,.892],
  [26.875,'galley',.32,.985],
  [28.125,'cargo',.3,.89],
  [29.375,'crew',.05,.78],
  [30.625,'washroom',.23,.67],
  [31.875,'cabin',.12,.933],
  [33.75,'window',.036,.947]
]
export const duration=40
export const cuts={
  engine:cue(source.engine),pull:cue(source.pull),wide:cue(source.wide),
  cockpit:cue(source.cockpit),section:18.75,exit:37.5,end:duration,
  ...Object.fromEntries(cabins.map(([at,id])=>[id,at]))
}
// This edit tracks the tail before banking. The opening mesh covers the
// first part of the roll and the passenger decks are hidden until the cut.
const visibleFrom={bank:.405,decks:1.86}
const early=packets.slice(0,6).map(([id,mb,by])=>[id,mb,visibleFrom[id]??cue(by)])
const sizes=new Map(packets.map(([id,mb])=>[id,mb]))
export const stages=[...early,['section',1.45,cuts.section],
  ...cabins.map(([at,id])=>[id,sizes.get(id),at])]
export const sequence=stages.map(([id])=>id)

export function playable(t,loaded){
  if(t>=cuts.exit)return loaded.has('bank')&&loaded.has('far')
  // A direct seek to a cabin does not depend on any previous cabin.
  if(t>=cuts.section){
    for(let i=stages.length-1;i>=early.length;i--){
      const [id,,at]=stages[i]
      if(t>=at)return loaded.has(id)&&(id!=='window'||loaded.has('far'))
    }
  }
  return early.every(([id,,by])=>t<by||loaded.has(id))
}

// At the final downbeat the controls appear where the film's title would
// be. The last composition becomes the orbit camera with no change of lens.
export function flyout(aspect,t=duration){
  const narrow=1-step(aspect,.63,1.34),wide=Math.max(1,aspect/2.24)
  const u=(t-cuts.exit)/7.5
  const open={aim:[32.5,0,6.08],yaw:3.595+u*.44,alt:.102+u*.02,bank:mix(.17-u*.18,.39,narrow),
    distance:74+27*u,width:(45-6*narrow+32*u)*wide,sx:.105*(1-narrow),sy:.049}
  const final={aim:[35,0,6.64],distance:132,width:mix(Math.max(90,43.5*aspect),78,narrow),
    yaw:3.745,alt:.203,bank:mix(-.037,.56,narrow),sx:.112-.018*narrow,sy:-.014/aspect}
  return interpolate(open,final,step(t,cuts.exit,duration))
}

export function launch(stage,t,time,x,y,epoch){
  const aspect=stage.camera.aspect,narrow=aspect<1
  if(t<cuts.section){
    const sec=transport(t),state=stage.direct(sec,time,x,y,epoch-keys[0][1])
    // Fly straight out of the landing pose, with its current parallax.
    if(t<2.66){
      const p=step(t,-.91,2.84)
      const tail={yaw:.415+.69*p,alt:.176-.084*p,bank:-.162+.122*p,
        distance:83+25*p,width:((narrow?49.5:60)+22*p)*Math.max(1,aspect/2.3),
        aim:[48-9*p,0,9.25-1.6*p],sx:-.018,sy:0}
      if(narrow){tail.bank-=.296+.46*p;tail.sy=-.05}
      state.view=interpolate(tail,state.view,step(t,.6,2.66))
      if(t<1.05)state.view=interpolate(stage.direct(0,time,x,y).view,state.view,ease(t,.12,1.05))
    }
    if(t<8.57){
      state.view.width*=1-.15*step(t,2.02,3.55)*(1-step(t,3.8,5.18))
      state.dusk=Math.max(state.dusk,.72*step(t,1.31,2.6)*(1-step(t,5.33,6.68)))
    }
    if(sec>6&&sec<9.5){
      const move=step(sec,6,7.7)*(1-step(sec,8.21,9.5))
      state.view.width*=1-.154*move
      state.view.bank+=.073*move
    }
    // The LP fan already follows the speed ramp from the flying model.
    // Keep the IP and HP shafts on score time across seeks and the handoff.
    if(state.detail==='engine'||state.lock)state.shaftTime=t
    // A hard cut into the moving section replaces the first focus pull.
    delete state.into
    delete state.mix
    return state
  }
  if(t<cuts.aisle)return {detail:'section',progress:t-cuts.section}
  for(let i=0;i<cabins.length;i++){
    const [start,detail,from,to]=cabins[i],end=cabins[i+1]?.[0]??cuts.exit
    if(t<end){
      const progress=mix(from,to,(t-start)/(end-start))
      return detail==='window'?{detail,progress,dusk:0,windowTime:t}:{detail,progress,dusk:.05}
    }
  }
  return {view:flyout(aspect,t),dusk:.04*(1-step(t,38.52,duration))}
}
