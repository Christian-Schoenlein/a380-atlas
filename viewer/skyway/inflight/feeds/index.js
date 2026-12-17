import {WebGLRenderer,LinearSRGBColorSpace} from 'three'
import {makeView} from './scene.js'

export function createFeed(canvas,{signal,onReady,onError}={}){
 const controller=new AbortController()
 const compact=matchMedia('(pointer:coarse)').matches
 let disposed=false,paused=false,ready=false,lost=false,view='tail'
 let renderer,film,raf=0,elapsed=0,previous=0,next=0
 function stop(){
  cancelAnimationFrame(raf)
  raf=previous=next=0
 }
 function dispose(){
  if(disposed)return
  disposed=true
  stop()
  signal?.removeEventListener('abort',dispose)
  controller.abort()
  document.removeEventListener('visibilitychange',wake)
  canvas.removeEventListener('webglcontextlost',loss)
  canvas.removeEventListener('webglcontextrestored',restore)
  film?.dispose()
  renderer?.setSize(1,1,false)
  renderer?.dispose()
  film=renderer=null
 }
 function fail(error){
  if(disposed)return
  dispose()
  onError?.(error)
 }
 function tick(stamp){
  raf=0
  if(disposed||lost||paused||document.hidden||!film)return
  raf=requestAnimationFrame(tick)
  if(stamp<next-.5)return
  if(previous)elapsed+=Math.min(.2,(stamp-previous)*.001)
  previous=stamp
  next=Math.max(next+1000/30,stamp+1000/60)
  try{
   const width=16*Math.round(Math.min(compact?960:1440,Math.max(400,canvas.clientWidth*Math.min(devicePixelRatio,2)))/16)
   if(canvas.width!==width||canvas.height!==width*9/16)renderer.setSize(width,width*9/16,false)
   film.draw(renderer,view,elapsed)
   if(!ready){ready=true;onReady?.()}
  }catch(error){fail(error)}
 }
 function wake(){
  stop()
  if(!disposed&&!paused&&!lost&&!document.hidden&&film)raf=requestAnimationFrame(tick)
 }
 function loss(event){event.preventDefault();lost=true;stop()}
 function restore(){lost=false;wake()}
 function select(key){
  if(disposed||!['tail','forward','down'].includes(key))return
  view=key
  wake()
 }
 function suspend(value){
  if(paused===!!value)return
  paused=!!value
  wake()
 }
 signal?.addEventListener('abort',dispose,{once:true})
 if(signal?.aborted)dispose()
 else{
  document.addEventListener('visibilitychange',wake)
  canvas.addEventListener('webglcontextlost',loss)
  canvas.addEventListener('webglcontextrestored',restore)
  makeView(controller.signal,compact).then(result=>{
   if(disposed){result.dispose();return}
   film=result
   renderer=new WebGLRenderer({canvas,antialias:true,powerPreference:'low-power'})
   renderer.outputColorSpace=LinearSRGBColorSpace
   wake()
  }).catch(fail)
 }
 // Redraw just the requested frame before copying to the seat material.
 // The live camera can still discard its drawing buffer on every tick.
 function frame(){
  if(disposed||lost||!film||!renderer)return
  film.draw(renderer,view,elapsed)
  return canvas
 }
 return {select,suspend,dispose,frame}
}
