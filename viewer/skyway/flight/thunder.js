import {requestPlayback} from './score.js'

// Render a low, rolling shock front from overlapping bands of filtered
// noise. A narrow central crack gives way to decorrelated stereo echoes.
// The wind loops on its crossfade. No sound is fetched or saved.
function texture(context,wind){
  const rate=24000,n=rate*(wind?8:7),overlap=wind?rate/2:0
  const buffer=context.createBuffer(2,n,rate)
  let seed=wind?1033:447
  const random=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/2147483648-1)
  const shared=Float32Array.from({length:n+overlap},random)
  let peak=0
  for(let side=0;side<2;side++){
    const channel=buffer.getChannelData(side)
    const source=wind?new Float32Array(n+overlap):channel
    let low=0,sub=0,body=0,air=0,dust=0,swell=0,gust=0,envelope=0,crack=0
    const returns=[[0,.84],[.041,.51],[.098,.72],[.21,.32],[.43,.32],[.68,.22],
      [1.32,.24],[1.60,.17],[2.12,.14],[2.47,.12],[3.62,.08],[4.32,.043]]
    let event=0
    for(let i=0;i<source.length;i++){
      const t=i/rate
      const x=shared[i]+random()*(wind?.62:.18+Math.min(1.,t*.74))
      gust+=.00086*(random()-gust)
      swell+=.00035*(gust-swell)
      air+=.39*(x-air)
      dust+=.092*(air-dust)
      body+=.04*(dust-body)
      low+=.022*(body-low)
      sub+=.007*(low-sub)
      if(wind){
        const pressure=.73+.18*Math.cos(2.4*t)+.18*Math.sin(t*4.85)+4*swell
        source[i]=pressure*((body-sub)*.72+(dust-body)*.24+(air-dust)*.043)
      }else{
        if(event<returns.length&&t>=returns[event][0]){
          const gain=returns[event++][1]
          envelope+=gain
          crack+=gain*gain
        }
        const distance=Math.min(1.,t*.74)
        const bass=(low-sub)*2.8+(body-sub)*.71
        const pressure=bass+.14*(dust-body)*(1-distance)
        const snap=1.13*(dust-low)+.14*(air-dust)
        const roll=pressure*envelope*(.89+Math.min(.4,12*swell))+snap*crack
        source[i]=Math.tanh(roll)*Math.min(1.,t*73,(7-t)*1.3)
        envelope*=.999942
        crack*=.99921
      }
      peak=Math.max(peak,Math.abs(source[i]))
    }
    if(wind){
      channel.set(source.subarray(0,n))
      for(let j=0;j<overlap;j++){
        const f=.5-.5*Math.cos(j*Math.PI/overlap)
        channel[j]=channel[j]*f+source[j+n]*(1-f)
      }
    }
  }
  for(let side=0;side<2;side++){
    const channel=buffer.getChannelData(side)
    for(let i=0;i<n;i++)channel[i]*=(wind?.083:.435)/peak
  }
  return buffer
}

export function stormAudio(){
  let context,bus,restore,wind,roll,enabled=false,paused=false
  const voices=new Set()
  function play(buffer,when,rate=1,pan=0){
    const src=context.createBufferSource()
    src.buffer=buffer
    src.loop=buffer===wind
    src.playbackRate.value=rate
    const panner=context.createStereoPanner()
    panner.pan.value=pan
    src.connect(panner).connect(bus)
    src.start(when)
    voices.add(src)
    src.onended=()=>{voices.delete(src);src.disconnect();panner.disconnect()}
  }
  function stop(){
    if(!context||!bus)return
    const t=context.currentTime,output=bus
    bus=null
    output.gain.setTargetAtTime(0,t,.029)
    for(const src of voices)src.stop(t+.18)
    voices.clear()
    setTimeout(()=>{
      output.disconnect()
      if(context&&!bus){
        context.suspend().catch(()=>{})
        restore?.();restore=null
      }
    },230)
  }
  function sync(){
    if(!enabled||paused||document.hidden){stop();return}
    if(bus)return
    try{
      restore??=requestPlayback()
      context??=new AudioContext()
      if(context.state!=='running')context.resume().catch(()=>{})
      wind??=texture(context,true)
      roll??=texture(context,false)
      bus=context.createGain()
      bus.gain.value=0
      bus.gain.setTargetAtTime(1,context.currentTime,.25)
      bus.connect(context.destination)
      play(wind,context.currentTime)
    }catch{
      enabled=false
      if(bus)stop()
      else {restore?.();restore=null}
    }
  }
  document.addEventListener('visibilitychange',sync)
  addEventListener('pagehide',stop)
  addEventListener('pageshow',sync)
  return {
    toggle(on){enabled=on;sync();return enabled},
    pause(value){paused=value;sync()},
    strike(index,pan){
      if(!bus||!enabled)return
      const distance=.51+.39*Math.sin(index*3.79)
      play(roll,context.currentTime+.51+distance*1.35,1.14-.31*distance,pan*.60)
    }
  }
}
