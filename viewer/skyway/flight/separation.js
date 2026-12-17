import {MathUtils,Vector3} from 'three'
import {joint,perform} from './variations.js'

// Unlatch time and impulse duration in tour seconds. The hand-operated
// assembly uses the original rig, independently of these beats.
const {clamp}=MathUtils
const cues={
  fin:[6.27,1.07],tail:[6.47,1.04],exh:[6.65,.91],
  wing:[6.78,1.14],cap:[7.42,.84],pylon:[7.28,.86],
  engine:[7.46,.92],cowl:[8,.84],
  rad:[6.98,.86],aerial:[6.91,.92],
  nose:[7.1,.89],wt:[7.17,.92],wb:[7.21,.92],bt:[7.3,.92],bb:[7.34,.92],
  skin:[7.24,1.02],trim:[7.57,.91],body:[7.81,.87],
  keel:[7.38,.93],bulk:[7.45,.84],power:[7.25,.9],
  av:[7.43,.88],flight:[7.7,.86],pilot:[7.8,.85],
  Uduct:[7.68,.87],Uroof:[7.78,.85],upper:[7.93,.89],
  Mduct:[7.96,.83],Mroof:[8.05,.86],main:[8.2,.9],
  stairs:[7.92,.88],spiral:[8.06,.87],box:[8.32,.88],
  hold:[8.04,.89],crew:[7.9,.87],water:[7.81,.88],
  cool:[7.55,.93],CCroof:[7.98,.9],LDroof:[8.17,.86],LDpanels:[7.76,.92]
}

// Offsets in the aircraft file are absolute. Resolve them once into
// nested joints: a nacelle rides the wing, then its pylon, then its core.
// Delaying only the last joint keeps the fan centred in the moving shell.
export function releaseMotion(code,assembly){
  const suffix=code.at(-1),type=code.replace(/[LR1-4]$/,'')
  const [time,duration]=cues[type]
  const order=Number(suffix)||0
  const side=order?(order<3?'L':'R'):suffix
  const lag=side==='L'?.105:0
  const inboard=order===2||order===3
  const start=time+lag+(inboard ? .085 : 0)
  const parent=type==='cap'||type==='pylon'?'wing'+side:
    type==='engine'?'pylon'+order:type==='cowl'?'engine'+order:null
  const socket=parent?new Vector3().fromArray(assembly.find(g=>g.code===parent).delta):null
  return {type,start,end:start+duration,joint:joint(code,type),
    socket,parent:parent?releaseMotion(parent,assembly):null}
}

function extend(v,delta,q,t){
  const {start,end,type,socket}=q
  if(t>=end){v.add(delta);return 1}
  // Integrate a single release pulse with speed 35u²(1−u)⁴(9−16u).
  // It unloads quickly, travels 6.3% past the stop and settles once.
  // Position, speed and acceleration agree at both ends, even on a seek.
  const u=clamp((t-start)/(end-start),0,1)
  const k=1-(1-u)**5*(1+u*(5+u*(15-70*u)))
  if(socket){
    extend(v,socket,q.parent,t)
    v.addScaledVector(socket,-k)
  }
  v.addScaledVector(delta,k)
  const lift=4*k*(1-k)
  if(type==='wing'){
    v.z+=3.8*lift
    v.x+=1.36*lift
  }else if(type==='engine')v.z-=2.34*lift
  else if(type==='tail'||type==='fin')v.z+=3.45*lift
  else if(type==='skin')v.x-=3.9*lift
  return k
}

export function separate(piece,t,take=0){
  if(take)return perform(piece,t,take)
  const {motion,delta,obj}=piece
  obj.quaternion?.identity()
  return extend(obj.position.setScalar(0),delta,motion,t)
}
