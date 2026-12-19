import * as T from 'three'
import {controls,overhead,pedestal,main,glare,lower,EFB,byID,controlValue} from './layout.js'
import {controlName,stations,targetId,t,waiting} from './labels.js'
import {dials} from './systems.js'

// On wide views, one tap moves the eye to a panel. Only the close views
// operate the small switches. Don't start an engine from a distant tap.
function jump(id,p,x,y,z,size){return {jump:id,at:p(x,y,z),size,p}}
const overview=[
  jump('electric',overhead,0,-420,4,125),
  jump('fcu',glare,0,0,4,110),
  jump('pilots',main,-535,0,4,136),
  jump('instruments',main,0,0,4,143),
  jump('airport',main,405,0,4,145),
  jump('ois',EFB[0],0,-19,6,134),
  jump('thrust',pedestal,0,154,166,108),
  jump('engines',pedestal,0,-15,47,108),
  jump('brake',pedestal,165,-245,88,103)
]
const captain=[overview[2],overview[3],overview[1],overview[5],overview[6],
  jump('system',lower,0,0,4,119),jump('efis',glare,-279,0,6,91)]
const clamp=T.MathUtils.clamp
const activeRadius=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y)
function distanceToGrip(a,b,x,y){
  if(!b?.visible)return Math.hypot(x-a.x,y-a.y)
  const dx=b.x-a.x,dy=b.y-a.y
  const t=clamp(((x-a.x)*dx+(y-a.y)*dy)/Math.max(1,dx*dx+dy*dy),0,1)
  return Math.hypot(x-a.x-t*dx,y-a.y-t*dy)
}
const dragControl=id=>id?.startsWith('thrust')||Object.hasOwn(dials,id)

export function targets(api,dom){
  const {rig,session,stage}=api
  const {layer,ring,canvas,tooltip}=dom
  const set=new Map(),down=new Map()
  const projected=new T.Vector3(),eye=new T.Vector3()
  let marks=true,gesture,hovered,blocked=false
  function aim(c){
    const cam=stage.live
    eye.subVectors(cam.position,c.at)
    const depth=-projected.copy(c.at).applyMatrix4(cam.matrixWorldInverse).z
    projected.copy(c.at).project(cam)
    const x=(1+projected.x)*stage.width*.5,y=(1-projected.y)*stage.height*.5
    const width=stage.height*cam.projectionMatrix.elements[5]*c.size*.0005/depth
    const visible=depth>.035&&projected.z<1&&eye.dot(c.p.w)>0&&x>3&&y>3&&x<stage.width-3&&y<stage.height-3
    return {x,y,width,visible}
  }
  function locate(node,a){
    node.style.transform='translate3d('+a.x.toFixed(2)+'px,'+a.y.toFixed(2)+'px,0) translate(-50%,-50%)'
  }
  function hint(o){
    hovered=o
    if(!o||o.node.hidden||gesture||blocked){tooltip.hidden=true;return}
    const {jump,id}=o.item
    tooltip.textContent=jump?stations[jump]:dom.caption(id)
    tooltip.style.left=clamp(o.a.x,Math.min(116,stage.width/2),Math.max(stage.width-116,stage.width/2))+'px'
    const above=o.a.y>106
    tooltip.style.top=clamp(above?o.a.y-o.h-41:o.a.y+o.h+7,5,stage.height-43)+'px'
    tooltip.hidden=false
  }
  function station(){
    set.clear()
    hint()
    layer.replaceChildren()
    const station=rig.view
    const list=station==='deck'?overview:station==='captain'?captain:controls.filter(c=>c.view===station)
    for(const c of list){
      const node=document.createElement('button')
      const o={node,item:c}
      node.type='button'
      node.className=c.jump?'jump':c.kind==='tab'?'point sheet':'point'
      node.setAttribute('aria-label',c.jump?stations[c.jump]:controlName(c.id))
      if(c.id)node.dataset.control=c.id
      if(c.jump)node.dataset.jump=c.jump
      node.onfocus=()=>{if(node.matches(':focus-visible'))hint(o)}
      node.onblur=()=>hint()
      node.onclick=e=>{if(!e.detail&&api.ready&&!blocked)activate(c)}
      node.hidden=true
      layer.append(node)
      set.set(c,o)
    }
  }
  function guide(){
    const {id}=api.step
    hint()
    ring.hidden=true
    ring.dataset.target=id
    ring.setAttribute('aria-label',dom.actionText(id))
    ring.onclick=go
    layer.hidden=true
  }
  function go(){
    if(!session.guided||!api.ready||blocked||waiting(api.step.id))return
    api.action(api.step.id)
  }
  function pulse(){
    if(!api.reduced)ring.animate([{opacity:.55},{opacity:1,filter:'brightness(1.7)'},{opacity:1}],{duration:420})
  }
  function update(){
    if(session.guided){
      const id=api.step.id,item=byID.get(targetId(id))
      if(!api.ready||!item||waiting(id)){ring.hidden=true;return}
      const a=aim(item)
      ring.hidden=!a.visible
      const size=clamp(a.width*1.36+13,48,Math.min(188,stage.height*.34))
      ring.style.width=ring.style.height=size+'px'
      locate(ring,a)
      return
    }
    ring.hidden=true
    layer.hidden=!api.ready
    if(rig.moving)return hint()
    const seen=[]
    for(const o of set.values()){
      const {item,node}=o
      const a=o.a=aim(item)
      if(item.label)o.label=aim(item.label)
      const tab=item.kind==='tab'
      o.r=tab?Math.max(20,a.width*.5):clamp(a.width*.53,21,item.kind==='screen'?121:85)
      o.h=tab?Math.max(19,a.width*.5*item.height/item.size):o.r
      const covered=a.y<68&&Math.abs(a.x-stage.width/2)<117||a.y>stage.height-83&&Math.abs(a.x-stage.width/2)<260
      node.hidden=!a.visible||tab&&(!session.state.power||session.state.boot<1)||
        !!(item.jump&&(covered||seen.some(v=>activeRadius(a,v)<43)))
      if(!node.hidden){
        seen.push(a)
        node.style.width=o.r*2+'px'
        node.style.height=o.h*2+'px'
        locate(node,a)
        if(!item.jump){
          const value=controlValue(session.state,item.id)
          const title=dom.caption(item.id)
          if(node.title!==title)node.title=title
          if(typeof value==='boolean')node.setAttribute('aria-pressed',String(value))
          else node.setAttribute('aria-label',title)
        }
      }
    }
    // Keep every visible dot inside its own hit circle, even on densely
    // packed keypads. Centred dots would cover the digits on those keys.
    for(const {a,r,node,item} of set.values()){
      if(item.jump||node.hidden||item.kind==='tab')continue
      let offset=Math.min(.55*r,stage.width-a.x-7,a.y-7)
      if(item.kind==='toggle')offset=Math.min(offset,.19*a.width)
      for(const other of seen)if(other!==a)offset=Math.min(offset,.24*activeRadius(a,other))
      node.style.setProperty('--offset',Math.max(0,offset).toFixed(2)+'px')
    }
    if(hovered)hint(hovered)
  }
  // The prompt invites a tap anywhere on the system display. Intersect
  // the glass itself, including when a pan puts its centre off screen.
  function onGlass(item,x,y){
    const {at,p,size,height}=item,cam=stage.live
    const ray=projected.set(2*x/stage.width-1,1-2*y/stage.height,0).unproject(cam).sub(cam.position)
    const distance=eye.subVectors(cam.position,at).dot(p.w)
    const direction=ray.dot(p.w)
    if(distance<=0||direction>=0)return false
    eye.addScaledVector(ray,-distance/direction)
    return Math.abs(eye.dot(p.u))<=size*.0005&&Math.abs(eye.dot(p.v))<=height*.0005
  }
  function closest(e){
    let best,distance=Infinity
    if(!api.ready||blocked||session.guided)return null
    for(const o of set.values()){
      if(o.item.kind==='screen'){
        if(onGlass(o.item,e.clientX,e.clientY))return o
        continue
      }
      if(o.node.hidden||!o.a)continue
      const d=distanceToGrip(o.a,o.label,e.clientX,e.clientY)
      const hit=o.item.kind==='tab'?Math.abs(e.clientX-o.a.x)<o.r+2&&Math.abs(e.clientY-o.a.y)<o.h:d<o.r+3
      if(hit&&d<distance){best=o;distance=d}
    }
    return best
  }
  function activate(c){
    if(c.jump)return api.visit(c.jump)
    api.action(c.id)
  }
  function pointer(e){
    const hit=closest(e)
    canvas.style.cursor=hit?dragControl(hit.item.id)?'ns-resize':'pointer':session.guided?'default':'grab'
    if(e.pointerType!=='touch'&&hit!==hovered)hint(hit)
  }
  const span=()=>activeRadius(...down.values())
  canvas.addEventListener('pointerdown',e=>{
    if(e.button!==0)return
    if(blocked){dom.dismiss();return}
    if(!api.ready)return
    api.touch()
    canvas.setPointerCapture(e.pointerId)
    down.set(e.pointerId,{x:e.clientX,y:e.clientY})
    if(down.size===1){
      const hit=closest(e),id=hit?.item.id
      gesture={x:e.clientX,y:e.clientY,hit,drag:dragControl(id),steps:0,moved:false}
    }else if(down.size===2)gesture={pinch:true,distance:span(),zoom:rig.length}
    hint()
  })
  canvas.addEventListener('pointermove',e=>{
    if(!gesture||!down.has(e.pointerId))return pointer(e)
    const prev=down.get(e.pointerId)
    down.set(e.pointerId,{x:e.clientX,y:e.clientY})
    if(!api.ready||blocked)return
    if(gesture.pinch){
      if(!session.guided&&down.size===2)rig.magnify(gesture.zoom*span()/Math.max(1,gesture.distance))
      return
    }
    const dx=e.clientX-gesture.x,dy=e.clientY-gesture.y
    if(Math.hypot(dx,dy)<4&&!gesture.moved)return
    gesture.moved=true
    if(session.guided)return
    if(gesture.drag){
      const id=gesture.hit.item.id,amt=id.startsWith('thrust')?clamp(stage.height*.015,5,12):
        id==='flaps'||id==='spoilers'?-26:id==='range'||id==='bagPage'||id==='wiper'||id==='ndMode'?18:5
      const steps=Math.round((dx-dy)/amt)
      if(steps!==gesture.steps){
        api.increment(id,steps-gesture.steps)
        gesture.steps=steps
      }
    }else rig.turn(e.clientX-prev.x,e.clientY-prev.y)
  })
  function end(e){
    if(!down.has(e.pointerId))return
    down.delete(e.pointerId)
    const g=gesture
    if(!down.size)gesture=null
    if(!g||g.pinch||!api.ready||blocked||e.type!=='pointerup'||g.moved)return
    if(session.guided){
      if(!ring.hidden&&!waiting(api.step.id)){
        const rect=ring.getBoundingClientRect()
        if(Math.hypot(e.clientX-rect.x-rect.width*.5,e.clientY-rect.y-rect.height*.5)<rect.width*.56+12)go()
        else pulse()
      }
    }else if(g.hit)activate(g.hit.item)
  }
  for(const name of ['pointerup','pointercancel','lostpointercapture'])canvas.addEventListener(name,end)
  canvas.addEventListener('pointerleave',()=>hint())
  canvas.addEventListener('dblclick',e=>{
    if(!session.guided&&!closest(e)&&!blocked&&api.ready)api.center()
  })
  canvas.addEventListener('wheel',e=>{
    e.preventDefault()
    if(session.guided||!api.ready||blocked)return
    const id=closest(e)?.item.id
    if(dragControl(id)&&!e.ctrlKey)api.increment(id,-Math.sign(e.deltaY))
    else rig.magnify(rig.length*Math.exp(-e.deltaY*.0025))
  },{passive:false})
  return {
    station,guide,update,go,
    get marks(){return marks},
    toggle(){
      marks=!marks
      layer.classList.toggle('subtle',!marks)
      return marks
    },
    idle(){down.clear();gesture=null;hint()},
    block(value){blocked=value;layer.inert=value;ring.inert=value;if(value)hint()}
  }
}
