import * as T from 'three'
import {studio} from './studio.js'

export function createDuck(canvas,{signal,onReady,onError}={}){
 const reduced=matchMedia('(prefers-reduced-motion: reduce)')
 const camera=new T.PerspectiveCamera(26,1,.1,18)
 let renderer,art,observer,disposed=false,ready=false,lost=false,frame=0,last=0,clock=0
 let yaw=-.393,pitch=.263,pointer=null,spin=0
 const previousTouch=canvas.style.touchAction
 function dispose(){
  if(disposed)return
  disposed=true
  cancelAnimationFrame(frame)
  if(pointer&&canvas.hasPointerCapture(pointer.id))canvas.releasePointerCapture(pointer.id)
  pointer=null
  observer?.disconnect()
  signal?.removeEventListener('abort',dispose)
  document.removeEventListener('visibilitychange',wake)
  reduced.removeEventListener('change',wake)
  for(const [event,callback] of Object.entries(events))canvas.removeEventListener(event,callback)
  canvas.style.touchAction=previousTouch
  art?.dispose();renderer?.dispose()
  art=renderer=null
 }
 function fail(error){
  if(disposed)return
  dispose()
  onError?.(error)
 }
 function tick(stamp){
  frame=0
  if(disposed||lost||document.hidden)return
  // Throttle only the gentle idle. Let direct manipulation track the display.
  if(!pointer&&!reduced.matches&&Math.abs(spin)<.03&&last&&stamp-last<31){
   wake()
   return
  }
  const w=canvas.clientWidth,h=canvas.clientHeight
  if(!(w&&h))return
  const dt=last?Math.min(.045,(stamp-last)/1000):0
  last=stamp
  const animate=!reduced.matches&&!pointer
  if(animate){clock+=dt;yaw+=spin*dt;spin*=Math.exp(-5.4*dt)}
  try{
   const scale=Math.min(2.4,devicePixelRatio,Math.sqrt(1500000/(w*h)))
   const width=Math.round(w*scale),height=Math.round(h*scale)
   if(canvas.width!==width||canvas.height!==height)renderer.setSize(width,height,false)
   camera.aspect=w/h
   camera.updateProjectionMatrix()
   const distance=6.61*Math.max(1,1.08/camera.aspect)
   camera.position.set(0,1.05+distance*Math.sin(pitch),distance*Math.cos(pitch))
   camera.lookAt(0,1.05,0)
   art.duck.rotation.y=yaw+Math.sin(clock*.84)*.086
   renderer.render(art.scene,camera)
   if(!ready){ready=true;onReady?.()}
   if(animate&&!disposed)frame=requestAnimationFrame(tick)
  }catch(e){fail(e)}
 }
 function wake(){
  if(!frame&&!disposed&&!lost&&!document.hidden)frame=requestAnimationFrame(tick)
 }
 function start(e){
  if(pointer||e.button!==0)return
  canvas.setPointerCapture(e.pointerId)
  pointer={id:e.pointerId,x:e.clientX,y:e.clientY,t:e.timeStamp}
  spin=0
 }
 function move(e){
  if(pointer?.id!==e.pointerId)return
  if(!(canvas.clientWidth&&canvas.clientHeight))return
  const dx=(e.clientX-pointer.x)*5/canvas.clientWidth
  pitch=T.MathUtils.clamp(pitch+(e.clientY-pointer.y)*1.58/canvas.clientHeight,.083,.69)
  yaw+=dx
  spin=T.MathUtils.clamp(dx*1000/Math.max(10,e.timeStamp-pointer.t),-4,4)
  Object.assign(pointer,{x:e.clientX,y:e.clientY,t:e.timeStamp})
  wake()
 }
 function end(e){
  if(pointer?.id!==e.pointerId)return
  if(reduced.matches||e.timeStamp-pointer.t>90)spin=0
  pointer=null
  wake()
 }
 const events={pointerdown:start,pointermove:move,pointerup:end,pointercancel:end,lostpointercapture:end,
  webglcontextlost:e=>{e.preventDefault();lost=true},
  webglcontextrestored:()=>{lost=false;wake()}}
 if(signal?.aborted)return {dispose}
 try{
  canvas.style.touchAction='none'
  signal?.addEventListener('abort',dispose,{once:true})
  reduced.addEventListener('change',wake)
  document.addEventListener('visibilitychange',wake)
  for(const [event,callback] of Object.entries(events))canvas.addEventListener(event,callback)
  renderer=new T.WebGLRenderer({canvas,alpha:true,antialias:true,powerPreference:'low-power'})
  renderer.setClearColor(0,0)
  art=studio()
  observer=new ResizeObserver(wake);observer.observe(canvas)
  wake()
 }catch(e){queueMicrotask(()=>fail(e))}
 function frameImage(){
  if(disposed||lost||!ready||!renderer||!art)return
  renderer.render(art.scene,camera)
  return canvas
 }
 return {dispose,frame:frameImage}
}
