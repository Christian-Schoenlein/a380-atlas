// Stream just the soundtrack. The flight renderer owns the picture and can
// continue even if a browser refuses autoplay or cannot decode AAC.
export const playbackSpeed=rate=>Math.max(.125,Math.round(rate*40)/40)
const lag=.045

// Changing playbackRate can briefly stop the audio clock on WebKit.
// If this happens, hold a steady tempo until there's enough bandwidth
// to step up. React immediately to a large drop or a full-speed pass.
function steadyTempo(){
  let speed=0,held=0
  return (rate,dt)=>{
    held+=dt
    let next=speed
    if(rate>=.92)next=1
    else if(!speed||rate<speed*.65||(held>=2.5&&rate>=speed*1.25)){
      const budget=speed&&rate>speed?rate/1.25:rate
      next=Math.max(.125,Math.floor(budget*4)/4)
    }
    if(next!==speed){speed=next;held=0}
    return speed
  }
}

export function soundtrack(media,signal,notify){
  let enabled=false,muted=false,playing=false,attempt=0,started=0,lastSync=0
  let tempo=null

  function stop(){
    ++attempt
    playing=false
    media.pause()
  }
  function unavailable(){
    stop()
    enabled=false
    notify(false)
  }
  // An OS media control or an interruption can pause the element
  // independently. Don't try to seek or restart it behind the user's back.
  media.addEventListener('pause',()=>{
    if(playing&&media.paused&&!media.ended)unavailable()
  },{signal})
  media.addEventListener('error',()=>{
    if(playing&&media.error)unavailable()
  },{signal})
  function resume(t){
    if(playing||!enabled||signal.aborted)return
    if(!media.src||media.error)media.src='story/rotation.m4a'
    if(Math.abs(media.currentTime-t)>.025)media.currentTime=t
    tempo=null
    playing=true
    const id=++attempt
    lastSync=started=performance.now()
    media.play().catch(()=>{
      if(id!==attempt||signal.aborted)return
      unavailable()
    })
  }
  function begin(t,gesture){
    stop()
    // Bookmarks and history navigation must never start music uninvited.
    enabled=gesture&&!muted
    media.playbackRate=1
    if(media.src)media.currentTime=t
    notify(enabled)
    return enabled&&!media.src
  }
  function toggle(t,run){
    enabled=!enabled
    muted=!enabled
    if(!enabled)stop()
    else if(run)resume(t)
    notify(enabled)
  }
  function advance(t,dt,rate){
    if(!enabled)return t+dt*rate
    resume(t)
    // Keep pitch on slower connections. Pause both tracks if a packet
    // misses its deadline. Never hold the camera for a missing soundtrack.
    const audio=media.currentTime
    if(!tempo&&rate<1&&audio>0&&t-audio>lag&&media.readyState>=2&&!media.seeking)tempo=steadyTempo()
    const speed=tempo?tempo(rate,dt):playbackSpeed(rate)
    if(media.playbackRate!==speed){
      // Some engines reject very slow playback during poor connectivity.
      try{media.playbackRate=speed}
      catch{unavailable();return t+dt*rate}
    }
    const now=performance.now()
    const next=t+dt*speed
    // Safari can signal 'playing' several frames before the audio device
    // starts its clock. Hold only the opening pose, never the moving sky.
    if(!t&&!audio&&now-started<450)return 0
    if(media.readyState<2||media.seeking)return next
    const drift=audio-next
    if(Math.abs(drift)>.65&&now-lastSync>1100){
      // Only a genuinely late download or long background interruption
      // warrants seeking the music. Small corrections belong on picture.
      media.currentTime=next
      lastSync=now
      return next
    }
    // Let the camera ease back while the decoder catches up.
    const limit=dt*speed*(tempo&&drift < -lag ? .8 : .21)
    return next+Math.max(-limit,Math.min(limit,drift*.16))
  }

  signal.addEventListener('abort',()=>{
    stop()
    media.removeAttribute('src')
    media.load()
  },{once:true})
  return {begin,advance,stop,toggle,resume}
}
