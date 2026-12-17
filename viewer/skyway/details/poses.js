import {aislePose} from './aisle/poses.js'
import {servicePose} from './service/poses.js'

export const engineFrame=[.999515593,-.025649423,-.017626803,0,.025653409,.999670923,0,0,.017620999,-.000452188,.999844551,0,22.229330063,-14.624982834,3.1930058,1]
const lerp=(a,b,t)=>a+(b-a)*t
export function pose(name,aspect,t,x=0,y=0){
  if(name==='aisle')return aislePose(aspect,t,x,y)
  if(name==='galley'||name==='washroom')return servicePose(name,aspect,t,x,y)
  // Match velocity to the subject. Accelerate past the footwell, sweep
  // around the containers, then coast into the last crew bunk.
  const bias=name==='cabin'?-.23:name==='cargo'?.28:name==='crew'?.16:0
  const s=t+bias*t*(1-t)
  const u=name==='engine'?t*t*(3-2*t)*.36+.64*t:s*s*(3-2*s)*.71+.29*s
  const p=Math.min(1,Math.max(0,(1.48-aspect)/.84)),curve=4*u*(1-u)
  let eye,target,height,bank=0
  if(name==='engine'){
    const a=lerp(.135,1.31,u)+.10*curve,r=lerp(5.96,2.92,u)+.04*curve
    target=[lerp(1.70,3.21,u),0,.035]
    eye=[target[0]-r*Math.cos(a),-r*Math.sin(a),lerp(.135,.74,u)+.51*curve]
    bank=lerp(-.085,.06,u)
    height=lerp(.847,.47,u)+p*(.72-.41*u)
  }else if(name==='cabin'){
    eye=[12.645+.396*u,-1.494+.251*u,9.045+.32*u]
    target=[13.899-.067*u,-2.21+.095*u+.139*p,8.782-.009*u-.052*p]
    height=lerp(.846,.871,u)+p*.532
  }else if(name==='cargo'){
    eye=[12.936-1.397*u,-1.254+1.754*u-.098*curve,3.546+.651*u+.093*curve]
    target=[9.681,.308+.414*u+p*(.20+.202*u),3.89+.272*u]
    bank=lerp(-.036,.01,u)
    height=lerp(.987,.913,u)+p*.812
  }else if(name==='crew'){
    eye=[19.708+2.139*u,.042+.244*u-.089*curve,3.958+.51*u]
    target=[23.07-.105*u,-.033-(1.026-.176*p)*u*u,4.021+.341*u]
    height=lerp(1.191,.797,u)+p*(.973-.261*u)
  }else{
    // Carry the lateral glide through the observer position. The lens
    // rises past the captain's headrest, then dips between the seats.
    const blend=(a,b,c,d)=>(1-t)**3*a+3*t*(1-t)*((1-t)*b+t*c)+t**3*d
    eye=[blend(4.234,3.967,3.428,3.008),
         blend(-.071,.509,.073,-.217),
         blend(7.358,7.371,7.104,6.966)]
    target=[2.52,blend(.046,-.016,-.097,.029),blend(6.698,6.802,6.776,6.689)]
    bank=blend(.111,.016,-.157,.036)
    height=blend(1.182,1.213,1.088,.932)+p*.78
  }
  eye[1]+=x*.016;eye[2]+=y*.016
  return {eye,target,bank,height:height*Math.min(1,2.14/aspect)}
}
export function localCamera(camera,p){
  if(camera.view?.enabled)camera.clearViewOffset()
  camera.filmOffset=0
  camera.near=.023;camera.far=640
  camera.zoom=1
  camera.fov=Math.atan(p.height*.5)*360/Math.PI
  camera.position.fromArray(p.eye);camera.up.set(0,0,1)
  camera.lookAt(...p.target)
  if(p.bank)camera.rotateZ(p.bank)
  camera.updateProjectionMatrix();camera.updateMatrixWorld()
}
