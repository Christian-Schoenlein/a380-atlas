import * as T from 'three'
import {overhead,pedestal,main,glare,lower,EFB,radians} from './layout.js'

const Z=new T.Vector3(0,0,1)
const v=(...p)=>new T.Vector3(...p)
const clamp=T.MathUtils.clamp
// A framing in the plane of the console. Fit a minimum vertical span and a
// separate horizontal span for portrait. Keep the eye on this side of the glass.
function framing(panel,x,y,z,vertical,horizontal,tilt=0,pan=0){
  return [panel(x+pan,y+tilt,z),panel(x,y,0),panel.v,vertical/1000,horizontal/1000]
}
function view(name,detail,aspect,height){
  const viewPoint=(x,y,z,vertical,horizontal)=>framing(overhead,x,y,z,vertical,horizontal,detail?22:14,detail?-23:0)
  // Keep the entire travel of the lowest row above the open slider. Allow
  // a slightly wider field only when both rows cannot fit in landscape.
  function panelView(x,y,z,h,w,bottom,top,panel=overhead){
    const foot=height<=515?125:157
    const available=Math.max(104,height-foot-76)
    const span=Math.max(h,w/aspect,(top-bottom)*height/available)
    const center=Math.min(y,bottom+(.5-foot/height)*span)
    return panel===overhead?viewPoint(x,center,z,span,w):framing(panel,x,center,z,span,w)
  }
  function display(panel,x,y,z,h,w,bottom,top){
    const foot=height<=515?85:106
    const span=Math.max(h,w/aspect,(top-bottom)*height/Math.max(108,height-foot-76))
    const center=clamp(y,top-(.5-76/height)*span,bottom+(.5-foot/height)*span)
    return framing(panel,x,center,z,span,w)
  }
  switch(name){
    case 'deck':return [v(4.115,.002,7.249),v(2.57,0,6.665),Z,2.14,1.14]
    case 'captain':{
      if(!detail)return [v(3.225,-.631,7.15),v(2.394,-.46,6.649),Z,1.10,.64]
      const side=detail==='right'?1:-1
      return [v(3.025,side*.550,7.181),v(1.825,side*.501,7.082),Z,.798,.685]
    }
    case 'electric':return detail?viewPoint(-72,-253,302,246,154):viewPoint(0,-224,346,271,446)
    case 'apu':return viewPoint(-356,130,285,230,177)
    case 'air':return detail?viewPoint(0,-402,293,206,139):viewPoint(0,-401,358,272,449)
    case 'lights':return detail?viewPoint(-110,-550,306,211,154):panelView(-5,-555,439,229,425,-619,-518)
    case 'interior':return panelView(329,-524,319,263,231,-615,-460)
    case 'fuel':return viewPoint(0,-24,351,281,414)
    case 'ignition':return viewPoint(125,349,266,196,141)
    case 'engines':return framing(pedestal,0,-13,332,193,248,-68)
    case 'thrust':return framing(pedestal,0,146,453,404,351,-199)
    case 'brake':return framing(pedestal,detail?-224:-48,detail?-401:-331,detail?370:Math.max(500,281/aspect),detail?237:395,detail?197:556,-48)
    case 'instruments':return framing(main,0,-10,400,384,252,-10)
    case 'system':return framing(lower,0,-8,412,389,257,-10)
    case 'ecam':return framing(pedestal,0,-132,278,217,248,-40)
    case 'fcu':return framing(glare,0,-4,413,238,394,7)
    case 'efis':
      // In portrait, keep the map in sight as well as the actual controls.
      if(aspect<.79&&height>566)return framing(glare,-331,-126,430,525,317)
      return panelView(-298,-4,338,206,248,-52,55,glare)
    case 'ois':return display(EFB[0],0,-18,400,321,352,-114,112)
    case 'pilots':
      if(detail==='PFD'||detail==='ND')return display(main,detail==='PFD'?-619:-405,0,420,368,227,-122,122)
      return framing(main,-512,0,435,403,460)
    case 'route':return framing(lower,-214,0,414,392,243)
    case 'fuelPlan':return framing(lower,214,0,414,392,243)
    case 'standby':return framing(main,-202,0,390,382,238)
    case 'airport':return display(main,405,0,420,381,238,-117,122)
    case 'radio':return framing(pedestal,-217,-81,370,347,247,-20)
    default:return [v(3.50,0,7.16),v(2.43,0,6.585),Z,1.05,.68]
  }
}

export function cameraRig(stage,reduced){
  const cam=stage.live,orbit=stage.orbit
  clearTimeout(stage.hold)
  const {afterMove,project}=stage
  const damping=orbit.enableDamping,enabled=orbit.enabled
  orbit.enabled=false
  orbit.enableDamping=false
  const saved=cam.clone(),target=orbit.target.clone()
  const yaw=new T.Quaternion(),pitch=new T.Quaternion()
  const X=v(1,0,0),Y=v(0,1,0)
  let current='deck',framingDetail=false,transition=null,base,ax=0,ay=0,zoom=1
  let dirty=true
  function pose(name,detail){
    const aspect=stage.width/stage.height
    const [eye,aim,up,h,w]=view(name,detail,aspect,stage.height)
    const rotation=new T.Quaternion().setFromRotationMatrix(new T.Matrix4().lookAt(eye,aim,up))
    const distance=eye.distanceTo(aim)
    const span=Math.max(h,w/aspect)
    const fov=clamp(2*Math.atan(span*.5/distance)/radians,18,98)
    return {eye,rotation,fov,distance}
  }
  function apply(p){
    cam.position.copy(p.eye)
    cam.quaternion.copy(p.rotation)
    cam.quaternion.multiply(yaw.setFromAxisAngle(Y,ax)).multiply(pitch.setFromAxisAngle(X,ay))
    cam.zoom=zoom
    cam.fov=p.fov
    cam.aspect=stage.width/stage.height
    cam.clearViewOffset()
    cam.updateProjectionMatrix()
    cam.updateMatrixWorld(true)
    cam.getWorldDirection(orbit.target).multiplyScalar(p.distance).add(cam.position)
    dirty=false
  }
  function move(name,detail=false,duration=.86){
    current=name
    framingDetail=detail
    const to=pose(name,detail)
    const angle=cam.quaternion.angleTo(to.rotation)
    const distance=to.eye.distanceTo(cam.position)
    // A straight track from the observer into either pilot's station
    // passes through a headrest. Bend around the seat along the aisle,
    // using the same clearance in reverse or on an interrupted move.
    const [aft,front]=cam.position.x>to.eye.x?[cam.position,to.eye]:[to.eye,cam.position]
    const bend=aft.x>3.32&&front.x<3.28&&Math.abs(front.y)>.43?
      v(3.125-(aft.x+front.x)*.5,.65*aft.y-(aft.y+front.y)*.5,0):null
    transition={
      time:0,duration:reduced?0:duration*clamp(.65+angle*.18+distance*.21,.65,1.43),
      from:{eye:cam.position.clone(),rotation:cam.quaternion.clone(),distance:cam.position.distanceTo(orbit.target),fov:cam.getEffectiveFOV()},
      to,bend
    }
    ax=ay=0;zoom=1
    base=to
    if(!transition.duration){transition=null;apply(base)}
    dirty=true
  }
  move('deck',false,0)
  function resize(){
    transition=null
    base=pose(current,framingDetail)
    apply(base)
    dirty=true
  }
  // The study normally recomputes a sensor offset and streams new rooms on
  // resize. In the flight deck all stations share this one interior set.
  stage.afterMove=()=>{}
  stage.project=resize
  const frame={eye:v(),rotation:new T.Quaternion()}
  return {
    move,
    get view(){return current},
    get detail(){return framingDetail},
    get moving(){return !!transition},
    get length(){return zoom},
    turn(dx,dy){
      if(transition)return
      const scale=cam.getEffectiveFOV()*radians/stage.height
      ax=clamp(ax+dx*scale,-1.34,1.34)
      ay=clamp(ay+dy*scale,-1.17,1.17)
      dirty=true
    },
    magnify(value){
      if(transition)return
      zoom=clamp(value,.75,4.6)
      dirty=true
    },
    animate(dt){
      if(!transition){
        if(!dirty)return false
        apply(base)
        return true
      }
      const {from,to,duration,bend}=transition
      const t=Math.min(1,(transition.time+=dt)/duration),k=t*t*t*(10+t*(-15+6*t))
      frame.eye.lerpVectors(from.eye,to.eye,k)
      if(bend)frame.eye.addScaledVector(bend,2*k*(1-k))
      frame.rotation.slerpQuaternions(from.rotation,to.rotation,k)
      frame.distance=T.MathUtils.lerp(from.distance,to.distance,k)
      frame.fov=T.MathUtils.lerp(from.fov,to.fov,k)
      apply(frame)
      if(t===1)transition=null
      return true
    },
    dispose(){
      stage.project=project
      stage.afterMove=afterMove
      cam.copy(saved)
      orbit.target.copy(target)
      orbit.enableDamping=damping
      orbit.enabled=enabled
    }
  }
}
