// Once Three is running, project the study with the live sensor. This
// includes lens shift, the phone's vertical FOV cap and the UI offset.
function align(stage,layer){
  const camera=stage.live,shot=stage.activeShot
  const {width:w,height:h}=stage
  const v=camera?.view
  if(!v||!shot||!(w&&h))return
  const extent=camera.isPerspectiveCamera
    ?2*Math.tan(camera.fov*Math.PI/360)*camera.aspect*stage.initialDistance
    :camera.right-camera.left
  const width=stage.frameWidth/extent*w*camera.zoom
  const x=w*(.5-v.offsetX/v.fullWidth)+(stage.seated?0:shot.sx)*width
  const y=h*(.5-v.offsetY/v.fullHeight)-(stage.seated?0:shot.sy)*width
  Object.assign(layer.style,{width:width+'px',left:x+'px',top:y+'px'})
}
let fallback,traffic
function cancelFallback(){
  clearTimeout(fallback)
  traffic?.disconnect()
  traffic=null
}
export function startGuide(stage,seat){
  cancelFallback()
  if(stage.motion||stage.clip||!stage.initial)return endGuide()
  let key=stage.activeShot?.id
  if(stage.walk){
    if(stage.walk.manual||stage.walk.elapsed>18)return endGuide()
    key='walk-0'
  }else if(stage.pickInfo){
    if(!stage.seated||!seat)return endGuide()
    key=(stage.pickInfo.lying?'bed-':'sit-')+seat
  }
  window.__a380Study(key,(_,layer)=>align(stage,layer),document.body.classList.contains('waiting')?0:155)
}
// Retain the drawing over the streamer's first, diffuse-only draw. The
// next ready callback comes directly from the finished render. No timer
// delays that callback. A stalled download can still expose usable geometry.
export function holdGuide(stage,show){
  if(!stage?.enabled||stage.walk||stage.rowSeat||(stage.pickInfo&&!stage.seated)||stage.canvas.dataset.stream!=='preview'||
      !document.body.matches('.waiting,.refocusing'))return false
  const epoch=stage.epoch
  cancelFallback()
  const resume=()=>{
    cancelFallback()
    if(stage.enabled&&stage.epoch===epoch&&stage.canvas.dataset.stream==='preview')show('limited')
  }
  // An engine has individual light packets over 20 MB. Count inactivity
  // instead of total load time so healthy slow links keep the drawing.
  const arm=()=>{
    clearTimeout(fallback)
    fallback=setTimeout(resume,10000)
  }
  if(globalThis.PerformanceObserver?.supportedEntryTypes?.includes('resource')){
    traffic=new PerformanceObserver(arm)
    traffic.observe({entryTypes:['resource']})
  }
  arm()
  return true
}
export function endGuide(){
  cancelFallback()
  window.__a380Study(null)
}
