import {MathUtils,Matrix4,Vector3} from 'three'
import {engineFrame,pose} from '../details/poses.js'
import {path as cuts} from './itinerary.js'

const {sin,cos,hypot,atan2,asin,PI}=Math
const {smoothstep:step,smootherstep:ease,clamp,lerp}=MathUtils
const axis=new Matrix4().fromArray(engineFrame)
const origin=new Vector3(-7.3,-43.5,11.1)
const z=new Vector3(0,0,1)
const lp=3*PI/4
const direction=(yaw,alt)=>new Vector3(cos(yaw)*cos(alt),sin(yaw)*cos(alt),sin(alt))

// Integrate the speed ramp, keeping the flight model and the detailed
// engine on the same phase, including when seeking in either direction.
const ramp=(t,a,b)=>{
  const u=clamp((t-a)/(b-a),0,1)
  return (b-a)*u*u*u*(1-.5*u)+Math.max(0,t-b)
}
export function rotor(t,epoch){
  return 22*(epoch+t)-(22-lp)*(ramp(t,9.18,10.82)-ramp(t,17.29,19.5))
}

function basis(eye,target){
  const v=target.map((q,i)=>q-eye[i])
  return [atan2(v[1],v[0]),atan2(v[2],hypot(v[0],v[1]))]
}
// The intake and the fan are both toed and pitched. Transform the camera
// and its right vector, including roll, into the aircraft coordinate system.
function engine(t,x,y,w,yaw,alt,bank,h,phone){
  const e=new Vector3(x,y,w).applyMatrix4(axis).add(origin)
  const d=direction(yaw,alt)
  const r=d.clone().cross(z).normalize().transformDirection(axis)
  d.transformDirection(axis)
  return [t,e.x,e.y,e.z,atan2(d.y,d.x),asin(d.z),bank+asin(r.z/hypot(d.x,d.y)),h,phone]
}
function study(t){
  const motor=t<cuts.join
  const name=motor?'engine':'cockpit'
  const u=motor?(t-cuts.engine)/(cuts.core-cuts.engine):(t-cuts.cockpit)/(cuts.cabin-cuts.cockpit)
  const {eye,target,bank,height}=pose(name,1.6,u)
  const lens=[...eye,...basis(eye,target),bank,height,pose(name,.5,u).height]
  return motor?engine(t,...lens):[t,...lens]
}

// The original fan portrait circles outside the intake. Continue past
// the compressor, pull out to the full span, bank around the nose and
// slip through the open port side into the observer's position.
// Columns after time and position are yaw, elevation, roll and two lenses.
const path=[
  study(cuts.core),
  engine(15.3,3.2,-2.46,.49,1.46,-.161,.088,.447,.775),
  engine(15.94,4.238,-2.341,.1,1.696,-.032,.076,.476,.791),
  engine(16.52,5.036,-2.627,-.144,1.868,.062,.042,.51,.862),
  engine(cuts.pull,5.48,-4.004,.078,1.86,-.013,-.015,.549,.912),
  engine(17.6,4.428,-8.206,1.811,1.568,-.207,-.075,.636,.991),
  [18.03,13.387,-76.229,22.226,1.233,-.325,-.107,.763,1.116],
  [18.76,-28,-106.5,58.8,1.018,-.379,-.143,.851,1.476],
  [19.42,-84,-103.7,88.4,.697,-.434,-.124,.684,1.065],
  [20.05,-67.12,-80.2,65.84,.687,-.409,-.013,.711,1.188],
  [20.69,-31.85,-52.31,36.52,.79,-.366,.169,.705,1.126],
  [21.37,-11.61,-26.44,14.24,.941,-.23,.246,.712,1.117],
  [21.98,-2.64,-12.78,8.06,1.098,-.095,.135,.777,1.333],
  [22.5,1.87,-6.61,6.685,1.391,.028,-.058,.885,1.51],
  [22.96,3.64,-3.2,7.024,1.861,-.059,-.181,1.045,1.681],
  [23.22,3.923,-1.785,7.152,2.145,-.191,-.161,1.127,1.82],
  [23.48,4.066,-1.015,7.294,2.408,-.291,-.059,1.166,1.891],
  [23.84,4.202,-.521,7.354,2.738,-.34,.073,1.192,1.933],
  study(cuts.cockpit)
]

// A clamped cubic spline in seconds. Solve once for the tangents so
// acceleration is continuous at the waypoints and velocity matches the
// moving cameras on either end. Braking at each knot flattens the dive.
function slopes(rows){
  const end=rows.length-1,ratio=[0]
  const dt=.0001
  const boundary=(row,h)=>study(row[0]+h).map((v,j)=>(v-row[j])/h)
  const d=[boundary(rows[0],-dt)]
  for(let i=1;i<end;i++){
    const a=rows[i-1],b=rows[i],c=rows[i+1]
    const l=b[0]-a[0],r=c[0]-b[0]
    const scale=1/(2*(l+r)-r*ratio[i-1])
    ratio[i]=l*scale
    d.push(b.map((v,k)=>(3*((v-a[k])*r/l+(c[k]-v)*l/r)-r*d[i-1][k])*scale))
  }
  d.push(boundary(rows[end],dt))
  for(let i=end-1;i>0;i--)for(let j=1;j<d[i].length;j++)d[i][j]-=ratio[i]*d[i+1][j]
  return d
}
const slopesAt=slopes(path)
function at(t){
  if(t<=cuts.core)return study(t)
  let i=0
  while(i<path.length-2&&t>path[i+1][0])i++
  const a=path[i],b=path[i+1],h=b[0]-a[0],u=clamp((t-a[0])/h,0,1)
  return a.map((v,j)=>lerp(v,b[j],u*u*(3-2*u))+h*u*(1-u)*((1-u)*slopesAt[i][j]-u*slopesAt[i+1][j]))
}

export function through(t,aspect,rotorAngle){
  const [,x,y,w,pan,pitch,roll,wide,portrait]=at(t)
  const phone=clamp((1.48-aspect)/.84,0,1)
  const eye=[x,y,w],target=direction(pan,pitch).add(new Vector3(x,y,w)).toArray()
  const rolled=step(t,17.82,19.37)*(1-step(t,19.61,21.98))
  const bank=roll+phone*1.29*rolled
  const height=(lerp(wide,portrait,phone)+.19*phone*rolled)*Math.min(1,2.14/aspect)
  const rejoin=step(t,18.5,18.76)
  const refit=t>16.5
  const u=(t-cuts.engine)/(cuts.core-cuts.engine)
  const section=refit?lerp(9.17,-2.11,step(t,16.71,18.79)):-2.24+5.23*step(u,.031,.61)
  const spread=1-step(t,18.85,22.17)
  const open=1-ease(t,21.72,24.26)
  return {passage:{eye,target,bank,height,section,refit,open,rejoin,t},
    detail:t<cuts.join?'engine':t>=cuts.board?'cockpit':null,rotorAngle,
    spread,side:-1,
    dusk:.357*(1-step(u,0,1))+.455*step(t,16.96,19.42)*(1-step(t,19.42,22.82))+.04*step(t,22,23)}
}
