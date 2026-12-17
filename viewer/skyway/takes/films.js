// A fallback for browsers without WebGL 2. Fetch only the requested
// captures. Their first frame and time base are shared with the live rig.
export function makeFilms(host,stalled,fail){
  const pool=[]
  let playing=false,rate=1,previous
  function sync(v,t,force){
    if(v.readyState<1)return
    if(force||!playing||Math.abs(v.currentTime-t)>.07)v.currentTime=t
    if(v.playbackRate!==rate)v.playbackRate=rate
    if(!playing)v.pause()
    else if(v.paused)v.play().catch(e=>{if(e.name==='NotAllowedError')stalled()})
  }
  function show(views,t,_,__,moving,speed){
    playing=moving;rate=speed;previous=t
    if(pool.length>views.length){
      const last=pool.pop()
      last.pause();last.remove()
    }
    for(let i=0;i<views.length;i++){
      let v=pool[i]
      if(!v){
        v=document.createElement('video')
        v.muted=true;v.defaultMuted=true;v.playsInline=true;v.loop=true
        v.setAttribute('aria-hidden','true')
        v.onloadedmetadata=()=>sync(v,previous,true)
        v.onerror=()=>{if(v.isConnected)fail()}
        host.append(v)
        pool.push(v)
      }
      if(v.dataset.take!==String(views[i])){
        v.dataset.take=String(views[i]);v.src='takes/'+views[i]+'.mp4'
      }else sync(v,t,false)
    }
  }
  host.hidden=false
  return {show,dispose(){for(const v of pool){v.pause();v.remove()}}}
}
