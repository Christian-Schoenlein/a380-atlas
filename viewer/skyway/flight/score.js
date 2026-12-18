// The flight renderer owns the picture and can continue even if a
// browser refuses autoplay or cannot decode AAC.
import {adaptiveScore} from './phrases.js'

// The final chord can overlap the visitor turning on storm audio. Keep
// the iPhone media channel until both user-initiated tracks are idle.
let owners=0,previous
export function requestPlayback(){
  try{
    const session=navigator.audioSession
    if(!owners){
      previous=session?.type
      if(previous!=='auto'&&previous!=='ambient')return
      session.type='playback'
    }
    owners++
    let active=true
    return ()=>{
      if(!active)return
      active=false
      if(--owners)return
      try{if(session.type==='playback')session.type=previous}catch{}
    }
  }catch{} // A missing or restricted session must not block Web Audio.
}

export function soundtrack(media,signal,notify,pacing){
  let enabled=false,muted=false,playing=false,attempt=0,started=0
  let music,restoreSession

  function releasePlayback(){
    restoreSession?.()
    restoreSession=null
  }
  function stop(){
    ++attempt
    playing=false
    if(music)music.stop()
    else media.pause()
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
    playing=true
    // A connection can slow down even after a fast first download.
    // Unlock the audio clock here, inside the original user gesture.
    if(!media.src&&window.AudioContext){
      restoreSession??=requestPlayback()
      try{music??=adaptiveScore(new AudioContext(),pacing,signal,unavailable,releasePlayback)}
      catch{releasePlayback()}
    }
    if(music){music.resume(t);return}
    if(!media.src||media.error)media.src='story/rotation.m4a'
    if(Math.abs(media.currentTime-t)>.025)media.currentTime=t
    const id=++attempt
    started=performance.now()
    media.play().catch(()=>{
      if(id!==attempt||signal.aborted)return
      unavailable()
    })
  }
  function begin(t,gesture){
    stop()
    // Bookmarks and history navigation must never start music uninvited.
    enabled=gesture&&!muted
    if(media.src)media.currentTime=t
    notify(enabled)
    return enabled&&!media.src&&!music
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
    if(music)return music.advance(t,dt,rate)
    const audio=media.currentTime
    // Safari can signal 'playing' several frames before the audio device
    // starts its clock. Hold only the opening pose, never the moving sky.
    if(!t&&!audio&&performance.now()-started<450)return 0
    const next=t+dt
    if(media.readyState<2||media.seeking)return next
    const drift=audio-next
    const limit=dt*.21
    return next+Math.max(-limit,Math.min(limit,drift*.16))
  }

  signal.addEventListener('abort',()=>{
    stop()
    media.removeAttribute('src')
    media.load()
  },{once:true})
  return {begin,advance,stop,toggle,resume}
}
