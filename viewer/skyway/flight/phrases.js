// Rotation is in 4/4 at 128 BPM. Give the camera more time on slow
// downloads by joining the music on a downbeat, never by changing pitch
// or slowing its clock. The scan has no drums, just a sustained note.
const bar=4*60/128
// Shot in, edit point, extension, required mesh, optional look-ahead.
const phrases=[
  [0,2*bar,bar,'ribs','engine'],
  [3*bar,4*bar,bar,'engine'],
  [5*bar,7*bar,bar,'cockpit','section'],
  [16.4,18.28125,bar/2,'section'],
  [18.75,21.5,1.40,'aisle','cargo'],
  [24.375,26.25,bar,'cargo','crew'],
  [26.25,28.125,bar,'crew','washroom'],
  [28.125,30,bar,'washroom','window'],
  [30,31.875,bar,'window']
]

// Times are seconds on the audio hardware clock. Commit the next bar
// slightly early, so a busy animation frame can't cut a hole in the mix.
export function arrange(t,pacing,join,offset=t){
  let index=phrases.findIndex(row=>row[1]>t+.25)
  let origin=-offset,velocity=1,last=0,locked=false
  return (now,ready)=>{
    const time=now-origin,dt=now-last
    last=now
    const row=phrases[index]
    if(!row||t<row[0])return t=time
    const [,end,period,must,next]=row
    const left=end-t
    let room=end-time
    if(!locked){
      const look=next?pacing.waitFor(next)-(phrases[index+1][1]-end):0
      const wait=pacing.waitFor(must)
      // The camera is still on the previous frame. Compare both clocks
      // there, or even a 21 ms audio tick can request an extra bar.
      const behind=left-(room+dt)
      let bars=Math.max(0,Math.ceil((Math.max(behind,wait-room,look-room)-.06)/period))
      if(room<.28){
        if(bars||wait||!ready){
          // Let a long engine orbit use the complete two-bar rhythm.
          const repeat=end===7*bar&&bars>1?2:1
          join(end+origin,end,period*repeat)
          room+=period*repeat
          bars=Math.max(0,bars-repeat)
          origin+=period*repeat
        }else{
          join(end+origin,end,0)
          locked=true
        }
      }
      // On the first orbit the far wing and decks appear separately.
      // Ease into each reveal while its own download is in progress.
      let speed=Math.min(1.09,left/(room+dt+period*bars))
      if(index===0){
        const bank=pacing.waitFor('bank'),decks=pacing.waitFor('decks')
        if(bank)speed=Math.min(speed,(.405-t)/Math.max(.5,bank))
        if(decks)speed=Math.min(speed,(1.86-t)/Math.max(.5,decks))
      }
      if(now<.08||speed<velocity*.5)velocity=speed
      else velocity+=(speed-velocity)*(1-Math.exp(-dt*5))
      t+=Math.min(left,dt*Math.max(0,velocity))
    }else if(room>0){
      t+=dt*left/(room+dt)
    }else{
      locked=false
      velocity=1
      index++
      t=time
    }
    return t
  }
}

// Fast starts use one continuous master. On slower connections a short
// opening cue can play while the master is still downloading.
export function adaptiveScore(ctx,pacing,signal,failed,onIdle){
  let master,opening,voice,clock,started,active=false,idleTimer,attempt=0
  const voices=new Set()
  async function decode(name){
    const res=await fetch('story/'+name+'.m4a',{signal,priority:'high'})
    if(!res.ok)throw Error('Missing soundtrack')
    return ctx.decodeAudioData(await res.arrayBuffer())
  }
  async function load(early){
    if(early){
      // A stalled optional cue must not hold up the full recording.
      const lead=decode('rotation-opening').then(b=>{opening=b}).catch(()=>{})
      await Promise.race([lead,new Promise(resolve=>setTimeout(resolve,1500))])
    }
    if(signal.aborted)return
    master=await decode('rotation')
  }
  let loading
  // Fade before the kick, leaving the attack of the next bar intact.
  function play(buffer,when,offset,fade=0){
    const source=ctx.createBufferSource(),gain=ctx.createGain()
    // A late animation frame can put the planned edit in the past.
    // Keep its beat offset while leaving time for a short crossfade.
    const origin=when-offset
    when=Math.max(when,ctx.currentTime+Math.min(fade,.024))
    const begin=Math.max(ctx.currentTime,when-fade)
    if(voice){
      voice.gain.setValueAtTime(1,begin)
      voice.gain.linearRampToValueAtTime(0,when)
      voice.source.stop(when)
      gain.gain.setValueAtTime(0,begin)
      gain.gain.linearRampToValueAtTime(1,when)
    }
    source.buffer=buffer
    source.connect(gain).connect(ctx.destination)
    source.onended=()=>{
      voices.delete(source)
      source.disconnect()
      gain.disconnect()
      if(voice?.source===source&&buffer===master)stop()
    }
    voices.add(source)
    source.start(begin,Math.max(0,begin-origin))
    voice={source,gain:gain.gain,origin}
  }
  function join(at,end,period){
    const when=started+at
    const intro=voice.source.buffer===opening
    if(period&&intro){
      // Play through eight musical bars before returning to bar three.
      if(when-voice.origin+period<opening.duration)return
      play(opening,when-.012,2*bar-.012,.048)
    }else if(period){
      const fade=end===21.5 ? .18 : .048
      play(master,when-.012,end-period-.012,fade)
    }else if(intro){
      play(master,when-.012,end-.012,.04)
      opening=null
    }
  }
  function stop(){
    active=false
    clock=voice=null
    for(const source of voices){
      source.stop()
      source.disconnect()
    }
    voices.clear()
    // Sources stop immediately. A seek restarts on the next frame, so
    // don't race an asynchronous device suspension against that restart.
    clearTimeout(idleTimer)
    if(signal.aborted)return onIdle()
    idleTimer=setTimeout(()=>{
      if(active)return
      if(ctx.state==='running')ctx.suspend().catch(()=>{})
      onIdle()
    },160)
  }
  let fromStart=false,requestTime=0
  function resume(t){
    clearTimeout(idleTimer)
    const id=++attempt
    active=true
    fromStart=t===0
    requestTime=performance.now()
    ctx.resume().catch(()=>{if(active&&attempt===id)failed()})
    if(!loading)loading=load(t<3.5&&pacing.tight(t)).catch(()=>{
      loading=null
      if(active)failed()
    })
  }
  function advance(t,dt,rate){
    if(!clock){
      const buffer=t<3.5&&opening&&(!master||pacing.waitFor('ribs')>3.75-t)?opening:master
      if(!buffer||ctx.state!=='running'){
        // Keep the original pickup for fast starts. Sky and fans keep moving.
        const pending=performance.now()-requestTime
        if(buffer&&ctx.state==='suspended'&&pending>2200)failed()
        return fromStart&&!t&&pending<300?0:t+dt*rate
      }
      started=ctx.currentTime+.025
      const offset=fromStart&&t<1.85?0:t
      play(buffer,started,offset)
      clock=arrange(t,pacing,join,offset)
    }
    return clock(Math.max(0,ctx.currentTime-started),!!master)
  }
  ctx.addEventListener('statechange',()=>{
    if(active&&clock&&ctx.state!=='running')failed()
  },{signal})
  signal.addEventListener('abort',()=>{
    stop()
    ctx.close().catch(()=>{})
  },{once:true})
  return {stop,resume,advance}
}
