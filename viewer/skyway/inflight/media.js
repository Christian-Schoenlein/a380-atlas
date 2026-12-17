import {catalog,movies,music} from './panel.js'

// One media element and clock for every view, including music while
// checking the flight map. A closed panel saves its exact playback point.
export function media(element,state,{change,update,signal}){
  let current=null,failure=false,pending=false,serial=0,audio,gain
  const on=(event,listener)=>element.addEventListener(event,listener,{signal})
  element.playsInline=true
  element.disablePictureInPicture=true
  element.preload='metadata'
  function volume(interactive=false){
    const value=state.volume/100
    element.muted=value===0
    // Mobile Safari can leave element.volume read-only. Route playback
    // through a gain node in that case, created inside a user gesture.
    if(!gain){
      try{element.volume=value}catch{}
      if(!interactive||Math.abs(value-element.volume)<.001||!window.AudioContext)return
      try{
        audio=new AudioContext()
        gain=audio.createGain()
        audio.createMediaElementSource(element).connect(gain).connect(audio.destination)
        element.volume=1
      }catch{gain=null}
    }
    if(gain){
      if(interactive&&audio.state==='suspended')audio.resume().catch(()=>{})
      gain.gain.setTargetAtTime(value,audio.currentTime,.015)
    }
  }
  function remember(){
    if(current&&element.readyState>=1)state.times[current.id]=element.ended?0:element.currentTime
  }
  function start(item,play=true){
    if(!item||signal.aborted)return
    if(item!==current||failure){
      remember()
      current=item
      serial++
      failure=false
      state.current=item.id
      element.src=item.file
      element.poster=item.video?item.poster:''
      pending=true
      element.load()
    }
    if(play){resume();change(item)}
    update()
  }
  function resume(){
    if(element.ended)element.currentTime=0
    volume(true)
    const stamp=serial
    element.play()?.catch(e=>{
      if(stamp!==serial||signal.aborted||e.name==='AbortError')return
      failure=e.name!=='NotAllowedError'
      pending=false
      update()
    })
  }
  function toggle(first){
    if(!current||failure){start(current||first||music[0]);return}
    if(element.paused){resume();if(current.video)change(current)}
    else element.pause()
    update()
  }
  function skip(by,playlist){
    const list=playlist?.length?playlist:current?.video?movies:music
    const n=list.indexOf(current)
    start(list[n<0?(by<0?list.length-1:0):(n+list.length+by)%list.length])
  }
  function seek(t){
    if(current&&element.readyState>=1){
      element.currentTime=Math.max(0,Math.min(t,element.duration||current.duration))
      update()
    }
  }
  on('loadedmetadata',()=>{
    const pos=state.times[current?.id]
    if(pos>0&&pos<element.duration-.3)seek(pos)
    if(element.paused)pending=false
    update()
  })
  for(const name of ['canplay','playing','seeked','pause','ended'])on(name,()=>{
    pending=false
    update()
  })
  for(const name of ['waiting','seeking'])on(name,()=>{pending=true;update()})
  for(const name of ['play','durationchange','timeupdate','volumechange'])on(name,update)
  on('error',()=>{failure=true;pending=false;update()})
  on('ended',()=>{
    remember()
    if(current&&!current.video&&current!==music.at(-1))skip(1)
  })
  signal.addEventListener('abort',()=>{
    serial++
    remember()
    element.pause()
    element.removeAttribute('src')
    element.load()
    audio?.close().catch(()=>{})
  },{once:true})
  const restore=()=>{
    const item=catalog.find(v=>v.id===state.current)
    if(item)start(item,false)
  }
  return {start,toggle,skip,seek,volume,remember,restore,
    get current(){return current},
    get busy(){return pending&&!element.paused},
    get playing(){return !element.paused&&!element.ended},
    get error(){return failure},
    get position(){return element.readyState?element.currentTime:state.times[current?.id]||0},
    get seconds(){return element.duration||current?.duration||1}
  }
}
