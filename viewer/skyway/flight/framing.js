import {Matrix4,PerspectiveCamera,Vector3,MathUtils} from 'three'
import {pose,flying} from './director.js'
import {eclipseLens} from './sky-scenes.js'
import edge from './extent.json' with {type:'json'}

const neutral={zoom:1,sx:0,sy:0,roll:0}
const {lerp:mix,smoothstep:step}=MathUtils

// Small, unhurried camera moves follow the passing cloud bank or the
// aurora. Preserve the stronger diagonal framing on tall screens.
export function weatherView(base,polar,t,aspect){
  const hand=Math.sin(base.yaw)>0?1:-1
  const wide=step(aspect,.87,1.42)
  const yaw=polar?2.36+.085*t:2.525+.053*t
  return {...base,
    yaw:mix(base.yaw,hand>0?yaw:2*Math.PI-yaw,wide),
    alt:polar?-.011+.01*t:.098+.017*t,
    sx:mix(base.sx,hand*(polar?-.077-.01*t:-.101-.011*t),wide),
    sy:mix(base.sy,polar?Math.min(.046,.089/aspect):.003*t,wide),
    bank:mix(base.bank,(polar?-.017+.032*t:.047+.032*t)*hand,wide),
    width:mix(base.width,Math.max(43.5*aspect,polar?87-3*t:88-4*t),wide)}
}

// Match the long lens used to see the corona and the closer, wider
// viewpoint for the rainbow. Keep each preset symmetric after Explore.
export function sceneView(base,scene,t,aspect){
  const hand=Math.sin(base.yaw)>0?1:-1
  const portrait=1-step(aspect,.6,1.32)
  const alpine=scene==='alpenglow',rain=scene==='sunshower'
  const angle=alpine?2.412+.05*t:rain?2.462+.076*t:2.381+.04*t
  const width=alpine?94-3*t:rain?98-3*t:95-5*t
  const distance=alpine?132:rain?97+2*t:443+18*t
  const alt=alpine?-.012+.006*t:rain?.088+.004*t:.0065+.0015*t
  const bank=alpine?-.061-.012*t:rain?.046+.017*t:.015*t
  const sx=alpine?-.08-.006*t:rain?-.105-.013*t:-.055
  const sy=alpine?.005-.006*t:rain?.027:.02+.004*t
  return {...base,
    yaw:hand>0?angle:2*Math.PI-angle,distance,
    alt:alt+portrait*(alpine?.028:rain?.029:.017),
    bank:hand*mix(bank,-.478,portrait),
    width:mix(Math.max(width,45*aspect),alpine?83:rain?86:79,portrait),
    sx:hand*mix(sx,rain?-.113:-.067,portrait),sy:mix(sy,-.025/aspect,portrait)}
}

export function assemblyEclipse(view,aspect){
  const narrow=1-step(aspect,.62,1.31)
  return {...view,bank:mix(.03,-.35,narrow),alt:.139,
    width:Math.max(view.width,193),sx:-.047,sy:mix(.073,.017,narrow)}
}

// Leave the horizon in the space between the controls on a phone. In
// landscape, the passenger looks a little to the left of the panel.
export function seatFraming(panel,dock,w,h){
  if(!panel?.offsetParent||!w||!h)return neutral
  const left=panel.offsetParent.offsetLeft+panel.offsetLeft
  const bottom=panel.offsetParent.offsetTop+panel.offsetTop+panel.offsetHeight
  const floor=dock?.offsetTop||h
  const above=left<w*.35
  const sy=above?MathUtils.clamp((bottom+.37*(floor-bottom))/h-.38,0,.22):0
  const sx=above?0:MathUtils.clamp(.79-left/w,0,.26)
  return {...neutral,sx,sy}
}

// Project the actual outline at both limits of the low-sun camera move.
// Find a line through the lower left of the panel that keeps the aircraft
// on its clear side. A diagonal often leaves the full lens untouched.
export function besideSky(view,kind,panel,dock,w,h){
  if(!panel?.offsetParent||!w||!h)return neutral
  const left=panel.offsetParent.offsetLeft+panel.offsetLeft-10-w/2
  const bottom=panel.offsetParent.offsetTop+panel.offsetTop+panel.offsetHeight+10-h/2
  const floor=(dock?.offsetTop||h)-h/2-9,margin=10-w/2
  const event=panel.classList.contains('eclipsing')
  const roll=kind==='assembly'&&!event&&w<h&&floor-bottom<w*.8?-.12-view.bank:0
  const camera=new PerspectiveCamera(50,w/h)
  const points=[]
  const limits=[view]
  if(event&&kind==='flight'){
    limits.length=0
    for(const t of [-1,0,1])limits.push(sceneView(view,'eclipse',t,w/h))
  }else if(event&&kind==='assembly')limits[0]=assemblyEclipse(view,w/h)
  else if(kind==='flight'){
    limits.push({...view,alt:.098})
    for(const t of [-1,1]){
      limits.push(weatherView(view,false,t,w/h),weatherView(view,true,t,w/h))
      for(const scene of ['alpenglow','sunshower'])limits.push(sceneView(view,scene,t,w/h))
    }
  }
  for(const limit of limits){
    pose(camera,{...limit,bank:limit.bank+roll})
    if(event){
      // Include the complete contact path and its corona in the fitting
      // bounds, so opening the controls never masks the event on a phone.
      const lens=eclipseLens(kind,Math.sign(Math.sin(view.yaw)),w/h)
      const sun=new Vector3(Math.cos(lens.az),Math.sin(lens.az),lens.height)
        .multiplyScalar(1000).add(camera.position).project(camera)
      const radius=1.86*w*lens.radius*limit.distance/limit.width
      points.push({x:sun.x*w/2+radius,y:-sun.y*h/2-radius})
    }
    for(const point of edge[kind]){
      const p=new Vector3(...point).project(camera)
      points.push({x:p.x*w/2,y:-p.y*h/2})
    }
  }
  const low=Math.max(...points.map(p=>p.y)),west=Math.min(...points.map(p=>p.x))
  if(roll||left+w/2<w*.20&&floor-bottom<w*.53){
    const top=Math.min(...points.map(p=>p.y)),east=Math.max(...points.map(p=>p.x))
    const zoom=MathUtils.clamp(Math.min((w-20)/(east-west),(floor-bottom)/(low-top)),.25,1)
    return {zoom,roll,sx:(west+east)*zoom/(2*w),sy:(bottom+floor-(low+top)*zoom)/(2*w)}
  }
  let best,cost=Infinity
  for(let i=0;i<=12;i++){
    const x=Math.cos(i*Math.PI/24),y=Math.sin(i*Math.PI/24)
    const bound=Math.max(...points.map(p=>x*p.x-y*p.y))
    const distance=left*x-bottom*y
    if(bound<=distance)return neutral
    const zoom=MathUtils.clamp(((left-margin)*x+(floor-bottom)*y)/(bound-west*x+low*y),.25,1)
    const gap=bound*zoom-distance
    const dx=Math.max(0,west*zoom-margin),dy=Math.max(0,floor-low*zoom)
    const sx=Math.min(dx,Math.max(x*gap,(gap-y*dy)/Math.max(x,.001)))
    const sy=Math.min(dy,Math.max(y*gap,(gap-x*dx)/Math.max(y,.001)))
    const weight=(1-zoom)*w*2+Math.hypot(sx,sy)
    if(weight<cost){best={zoom,sx:sx/w,sy:sy/w,roll};cost=weight}
  }
  return best
}

// The dock can occupy a third of a phone in landscape. Constrain the
// default overview by its measured top edge. A visitor remains free to
// pan or zoom past that frame. Only do this survey on a resize or switch.
export function overview(kind,aspect,height,dockTop){
  const view=flying(aspect,kind)
  if(kind==='flight'||!(height>0&&dockTop>0))return view
  const camera=new PerspectiveCamera()
  pose(camera,{...view,sx:0,sy:0,width:1})
  const m=new Matrix4().multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse)
  const p=new Vector3()
  let left=Infinity,top=Infinity,right=-Infinity,bottom=-Infinity
  for(const point of edge[kind]){
    p.fromArray(point).applyMatrix4(m)
    left=Math.min(left,p.x*.5)
    right=Math.max(right,p.x*.5)
    top=Math.min(top,-p.y*.5)
    bottom=Math.max(bottom,-p.y*.5)
  }
  const pad=MathUtils.clamp(height*.024,7,28)
  const y0=aspect>1.3?.051:Math.max(.066,Math.min(.125,70/height))
  const y1=Math.max(y0+.24,(dockTop-pad)/height)
  const width=view.width=Math.max(view.width,(bottom-top)*aspect/(y1-y0),(right-left)/.94)
  view.sx=MathUtils.clamp(view.sx||0,right/width-.47,left/width+.47)
  view.sy=MathUtils.clamp(view.sy||0,(y0-.5)/aspect-top/width,(y1-.5)/aspect-bottom/width)
  return view
}
