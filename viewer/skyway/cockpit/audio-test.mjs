// Standalone browser tests. Listen upstream of a zero-gain node, never
// change the system volume or audio session, and use no recordings.
import {strict as assert} from 'node:assert'
import {chromium,webkit} from 'playwright'
import {build} from 'esbuild'
import {fileURLToPath} from 'node:url'

const code=await build({
  stdin:{resolveDir:fileURLToPath(new URL('.',import.meta.url)),contents:`
    import {createAudio} from './audio.js'
    import {initialState} from './systems.js'
    Object.assign(window,{createAudio,initialState})
  `},bundle:true,write:false
})

async function exercise(){
  const check=(v,why)=>{if(!v)throw Error(why)}
  const session={type:'auto'}
  Object.defineProperty(navigator,'audioSession',{value:session})
  const proxy=(ctx,overrides)=>new Proxy(ctx,{
    get(target,key){
      if(key in overrides)return overrides[key]
      const value=target[key]
      return typeof value==='function'?value.bind(target):value
    }
  })
  const Context=window.AudioContext
  let live,created=0,meter
  window.AudioContext=function(){
    ++created
    live=new Context()
    meter=live.createAnalyser()
    meter.fftSize=4096
    const silent=live.createGain()
    silent.gain.value=0
    meter.connect(silent).connect(live.destination)
    return proxy(live,{destination:meter})
  }
  const poll=async (test,why)=>{
    for(let i=0;i<100;i++){
      if(test())return
      await new Promise(resolve=>setTimeout(resolve,35))
    }
    throw Error(why)
  }
  const levels=new Float32Array(4096)
  const audible=()=>{
    meter.getFloatTimeDomainData(levels)
    return levels.some(x=>Math.abs(x)>.001)
  }
  const a=createAudio(),model=initialState()
  model.power=true
  a.update(model);a.effect('power');a.mute(true);a.mute(false)
  check(!created&&session.type==='auto','Audio began before a gesture')
  const play=()=>{a.enable();a.enable();a.effect('power')}
  document.querySelector('button').onclick=play
  await poll(()=>created,'Gesture never reached the context')
  await poll(audible,'No electrical sound')
  check(created===1&&session.type==='playback','Activation is not idempotent')
  a.effect('chime')
  a.mute(true);a.effect('dial')
  await poll(()=>live.state==='suspended','Muted audio still running')
  check(session.type==='auto','Playback session still held')
  a.suspend(true);a.mute(false)
  check(live.state==='suspended','Hidden view woke up')
  a.suspend(false)
  await poll(()=>live.state==='running'&&audible(),'Missing sound after unmute')
  a.suspend(true)
  await poll(()=>live.state==='suspended','Background sound still running')
  model.power=false
  a.update(model);a.suspend(false);a.effect('toggle')
  await poll(()=>live.state==='suspended'&&session.type==='auto','Silent deck never slept')
  a.effect('lever')
  await poll(()=>live.state==='running'&&audible(),'Click did not wake the deck')
  a.dispose();a.dispose()
  await poll(()=>live.state==='closed','AudioContext leaked')
  a.update(model);play()
  check(created===1&&session.type==='auto','Disposed audio started again')
  window.AudioContext=function(){throw Error('Unavailable')}
  const b=createAudio()
  b.enable();b.effect('power');b.update(model);b.dispose()
  check(session.type==='auto','Unavailable device left its session open')

  // Schedule the same graph on an offline clock to check the actual mix
  // on both browser engines without a device or wall-clock timing jitter.
  const rate=24000
  const render=new OfflineAudioContext(2,rate*14,rate)
  let time=0
  window.AudioContext=function(){
    return proxy(render,{
      get currentTime(){return time},state:'running',
      suspend:async()=>{},close:async()=>{}
    })
  }
  const deck=createAudio(),s=initialState()
  deck.enable()
  const keys=['dial','key','toggle','lever','power','chime']
  for(const [i,key] of keys.entries()){
    time=.1+i*.36
    deck.effect(key)
  }
  const run=(i,n1=21)=>Object.assign(s.engines[i],{
    phase:'run',master:true,n1,n2:n1>30?95:58,n3:n1>30?97:65
  })
  const stop=i=>Object.assign(s.engines[i],{phase:'off',master:false,n1:0,n2:0,n3:0})
  const paint=t=>{time=t;deck.update(s)}
  s.power=true;paint(4.5)
  s.apu.rpm=100;s.bleed=true;paint(5.5)
  s.power=false;s.apu.rpm=0;s.bleed=false;paint(6.5)
  s.air.fill(false)
  Object.assign(s.engines[0],{phase:'crank',n3:8});paint(7)
  Object.assign(s.engines[0],{phase:'light',n2:23,n3:40});paint(8)
  run(0);paint(9)
  stop(0);run(3);paint(10)
  for(let i=0;i<4;i++)run(i)
  paint(11)
  for(let i=0;i<4;i++)run(i,91)
  paint(12)
  for(let i=0;i<4;i++)stop(i)
  paint(13)
  const output=await render.startRendering()
  deck.dispose()
  const channels=[output.getChannelData(0),output.getChannelData(1)]
  function rms(a,b,c=0){
    let sum=0
    for(let i=Math.round(rate*a);i<Math.round(rate*b);i++)sum+=channels[c][i]**2
    return Math.sqrt(sum/((b-a)*rate))
  }
  for(const [i,key] of keys.entries()){
    const t=.1+i*.36
    check(rms(t,t+.12)>.001,'Missing '+key+' sound')
  }
  check(rms(2.42,2.7)>.01,'Missing second chime')
  check(rms(5,5.5)>.003&&rms(6,6.5)>rms(5,5.5),'Missing fans or APU')
  check(rms(7.5,8)>.005&&rms(8.5,9)>.005,'Missing starter or ignition')
  check(rms(9.5,10)>2*rms(9.5,10,1)&&rms(10.5,11,1)>2*rms(10.5,11),'Engine panning')
  const idle=rms(11.5,12),power=rms(12.5,13)
  check(idle>.01&&power>1.45*idle,'Flat engine response')
  check(rms(13.5,14)<1e-6&&rms(13.5,14,1)<1e-6,'Audible after shutdown')
  for(const channel of channels)check(channel.every(x=>Math.abs(x)<.95),'Invalid or clipped audio')
  return 'Lifecycle and mix pass. Four-engine idle / thrust RMS '+idle.toFixed(3)+' / '+power.toFixed(3)
}

for(const engine of [chromium,webkit]){
  const browser=await engine.launch({headless:true})
  try{
    const page=await browser.newPage()
    const failures=[]
    page.on('pageerror',e=>failures.push(e.message))
    page.on('request',r=>failures.push(r.url()))
    await page.setContent('<button>Start</button>')
    await page.addScriptTag({content:code.outputFiles[0].text})
    const result=page.evaluate(exercise)
    await page.waitForFunction(()=>document.querySelector('button').onclick)
    await page.click('button')
    console.log(engine.name(),await result)
    assert.deepEqual(failures,[])
  }finally{await browser.close()}
}
