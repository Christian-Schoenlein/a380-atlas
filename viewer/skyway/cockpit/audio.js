// Procedural sounds keep the deck responsive while the samples load,
// or when a device cannot decode them. Both mixes are illustrative.
const tau=Math.PI*2
const limit=x=>Math.min(1,Math.max(0,x))
// Table lookup keeps cold synthesis off the critical path of a switch tap.
const wave=Float32Array.from({length:4096},(_,i)=>Math.sin(tau*i/4096))
const cycle=turns=>wave[Math.floor(turns*4096)&4095]
const air={
  fans:[[112,47,.3],[218,12,.42],[411,275,1],[801,470,.6],[1850,1010,.23],[411,0,.12]],
  vent:[[149,119,.64],[433,224,1],[968,429,.72],[1650,891,.28],[3200,1300,.19]],
  apu:[[81,49,.7],[159,58,1],[245,28,.35],[659,168,.32],[1035,9,.24],[1282,245,.13],[240,0,.29],[1035,0,.22]],
  starter:[[365,220,.85],[684,40,.52],[1273,660,1],[2050,126,.36],[3113,1100,.33],[690,0,.58],[1381,0,.22]],
  core:[[91,56,.92],[162,32,.61],[276,207,1],[520,271,.44],[1010,21,.29],[1392,244,.14],[142,0,.57],[283,0,.28],[1010,0,.32]],
  fan:[[63,36,1],[107,45,.85],[188,71,.47],[337,185,.45],[550,19,.32],[813,272,.18],[158,0,.41],[550,0,.29],[1100,0,.11]],
}

// Each loop starts in the middle of continuous turbulence. Warm up each
// resonator with the end of the same noise buffer to eliminate a seam.
function atmosphere(context,bands){
  const rate=16000,length=rate*4
  const buffer=context.createBuffer(1,length,rate)
  const samples=buffer.getChannelData(0),noise=new Float32Array(length)
  for(let i=0;i<length;i++)noise[i]=Math.random()-.5
  for(const [hz,width,level] of bands){
    if(!width){
      // Rotating machinery. Small fluctuations in the blade tone keep
      // the four engines from locking phase when they settle at idle.
      for(let i=0;i<length;i++){
        const t=i/length
        samples[i]+=.58*level*cycle(4*hz*t+.078*cycle(7*t)+.029*cycle(29*t))
      }
      continue
    }
    const r=Math.exp(-Math.PI*width/rate)
    const a=2*r*Math.cos(tau*hz/rate),b=r*r,gain=level*Math.sqrt(1-b)
    let y1=0,y2=0
    for(let i=-Math.ceil(rate*4/width);i<length;i++){
      const j=i<0?length+i:i
      const y=a*y1-b*y2+gain*(noise[j]-noise[j<2?j+length-2:j-2])
      if(i>=0)samples[i]+=y
      y2=y1;y1=y
    }
  }
  let energy=0
  for(let i=0;i<length;i++)energy+=samples[i]*samples[i]
  const scale=.17*Math.sqrt(length/energy)
  for(let i=0;i<length;i++)samples[i]*=scale
  return buffer
}

// Impacts are time, strength, body resonance and decay, in seconds and Hz.
const impacts={
  dial:[[0,.57,1190,.003],[.004,.2,290,.01]],
  key:[[0,.76,763,.006],[.003,.24,270,.013],[.054,.45,984,.004],[.059,.22,454,.01]],
  toggle:[[0,.5,710,.004],[.014,.85,1428,.005],[.018,.4,603,.009],[.021,.28,279,.024]],
  lever:[[0,.59,438,.007],[.033,.19,763,.013],[.069,.93,327,.012],[.075,.65,136,.028],[.082,.33,644,.008]],
  power:[[0,.87,501,.012],[.043,.83,179,.023],[.055,.43,882,.006],[.059,.47,97,.032],[.154,.57,320,.015]]
}
function cue(context,kind){
  const rate=24000,chime=kind==='chime'
  const buffer=context.createBuffer(1,rate*(chime?2.4:kind==='dial'?.1:.35),rate)
  const out=buffer.getChannelData(0)
  if(chime){
    for(const [start,hz] of [[0,880],[.45,660]]){
      for(let i=start*rate;i<out.length;i++){
        const t=i/rate-start,p=hz*t
        out[i]+=.122*Math.min(1,t*150)*Math.exp(-t*3.2)*
          (cycle(p)+.21*cycle(p*2.003)+.075*cycle(p*3.97)*Math.exp(-t*7))
      }
    }
  }else{
    for(const [start,gain,hz,decay] of impacts[kind]){
      let shell=0
      for(let j=0;j<rate*decay*8;j++){
        const t=j/rate,p=hz*t
        const crack=Math.random()-.5
        shell+=.36*(crack-shell)
        const tap=cycle(p)+.49*cycle(p*2.34)+.24*cycle(p*4.09)
        out[Math.round(start*rate)+j]+=gain*(.112*tap+.52*shell+.17*crack*Math.exp(-t*860))*
          Math.exp(-t/decay)*Math.min(1,t*12000)
      }
    }
  }
  // Two short, subdued reflections from the hard surfaces by the pilots.
  for(let i=out.length-1;i>=300;i--)out[i]+=.14*out[i-139]-.073*out[i-300]
  return buffer
}

// Safari's ambient channel follows the silent switch. Only claim the
// media channel while playing after an explicit gesture, as for Explore.
function playback(){
  try{
    const session=navigator.audioSession,prior=session?.type
    if(prior!=='ambient'&&prior!=='auto')return
    session.type='playback'
    return ()=>{try{if(session.type==='playback')session.type=prior}catch{}}
  }catch{}
}

export function createAudio(sounds){
  let context,bus,restore,latest,clock,enabled=false,muted=false,hidden=false,closed=false
  let sleeping=false,ring
  const beds=new Map(),buffers=new Map(),voices=new Set()
  const live=()=>enabled&&!closed&&!muted&&!hidden
  const phases=[],starts=[]
  let bank,bleed=false,valve,button=false,click=false,lastSlide=-Infinity

  // Let any short clicks finish. Crossfade sustained voices at their current
  // speed so a slow connection cannot restart an already running motor.
  if(sounds instanceof Map)bank=sounds
  else sounds?.then(loaded=>{
    if(!loaded||closed)return
    bank=loaded
    const spinning=beds.size>0
    for(const v of beds.values())fade(v,.54)
    beds.clear()
    if(latest&&live()&&context)mix(latest,spinning)
  })

  function sleep(){
    if(closed||voices.size||!context)return
    restore?.();restore=null
    sleeping=true
    context.suspend().catch(()=>{})
  }
  function wake(){
    if(!live())return false
    clearTimeout(clock)
    try{
      restore??=playback()
      if(!context){
        context=new AudioContext()
        // Leave the normal mix linear. Catch overlapping impacts if a
        // visitor drums on the switches with several fingers at once.
        bus=context.createWaveShaper()
        bus.curve=Float32Array.from({length:1025},(_,i)=>{
          const x=i/512-1,d=Math.abs(x)-.54
          return d<=0?x:Math.sign(x)*(.54+.4*Math.tanh(d/.4))
        })
        bus.connect(context.destination)
      }
      if(sleeping||context.state!=='running')context.resume().catch(()=>{})
      sleeping=false
      if(!voices.size)clock=setTimeout(sleep,520)
      return true
    }catch{
      restore?.();restore=null
      return false
    }
  }
  function voice(kind,pan,loop,rate,level){
    let sample=bank?.get(kind)||buffers.get(kind)
    if(!sample){
      sample=loop?atmosphere(context,air[kind]):cue(context,kind)
      buffers.set(kind,sample)
    }
    const source=context.createBufferSource(),gain=context.createGain()
    const pair=context.createStereoPanner?.()||context.createGain()
    source.buffer=sample
    source.loop=loop
    source.playbackRate.value=rate
    gain.gain.value=level
    if(pair.pan)pair.pan.value=pan
    source.connect(gain).connect(pair).connect(bus)
    const v={source,gain,rate,level}
    voices.add(v)
    source.onended=()=>{
      source.disconnect();gain.disconnect();pair.disconnect()
      voices.delete(v)
      if(v===ring)ring=null
      if(!voices.size)sleep()
    }
    source.start(context.currentTime,loop?Math.random()*sample.duration:0)
    return v
  }
  function fade(v,seconds){
    const now=context.currentTime
    v.gain.gain.setTargetAtTime(0,now,seconds/6)
    v.source.stop(now+seconds)
  }
  function bed(key,kind,pan,rate,level,spin=false){
    let v=beds.get(key)
    if(level<.0005){
      if(v){fade(v,.32);beds.delete(key)}
      return
    }
    if(!v){
      if(!wake())return
      v=voice(kind,pan,true,spin?rate*.32:rate,0)
      beds.set(key,v)
    }
    if(Math.abs(level-v.level)>.0003)
      v.gain.gain.setTargetAtTime(v.level=level,context.currentTime,spin?.24:.075)
    if(Math.abs(rate-v.rate)>.0005)
      v.source.playbackRate.setTargetAtTime(v.rate=rate,context.currentTime,spin?.37:.062)
  }
  // The air starter follows the high-pressure shaft. The low fan and
  // compressor keep separate pitch curves as the throttle is moved.
  function engines(s){
    for(let i=0;i<4;i++){
      const e=s.engines[i],n=limit(e.n1/91),core=limit((e.n2+e.n3)/200)
      const pan=[-.68,-.31,.31,.68][i],distance=i===1||i===2?1:.79
      const crank=e.phase==='crank',light=e.phase==='light'
      const speed=1+pan*.011
      const drive=crank?1:light?limit((.56-core)/.385):0
      const throttle=limit((e.n1-21)/70)
      const idle=limit(e.n1/21),rotor=limit(core/.61)
      const starter=.243+.609*limit(e.n3/46)**.72
      bed(5*i,'starter',pan,speed*starter,distance*drive*(.051+.048*starter))
      bed(5*i+1,'core',pan,speed*(.26+core*1.03),distance*rotor*(.122+.027*throttle))
      bed(5*i+2,'fan',pan,speed*(.46+.32*idle+.72*throttle),distance*Math.sqrt(idle)*(.11+.064*throttle))
      bed(5*i+3,'rush',pan,speed*(.38+.68*n),distance*throttle**.67*.207)
      bed(5*i+4,'buzz',pan,speed*(.13+.96*n),distance*limit((throttle-.042)/.958)**.74*.274)
      if(light&&phases[i]==='crank')
        starts[i]=voice('ignition',pan,false,.94+pan*.065,.80*distance)
      if(!light&&starts[i]){
        if(voices.has(starts[i]))fade(starts[i],.22)
        starts[i]=null
      }
    }
  }
  function update(s){
    if(closed)return
    latest=s
    if(live()&&context)mix(s)
    bleed=s.bleed
    for(let i=0;i<4;i++)phases[i]=s.engines[i].phase
  }
  function mix(s,spinning=false){
    const power=+s.power,apu=limit(s.apu.rpm/100)
    bed('left','fans',-.69,.937,.055*power,!spinning)
    bed('right','fans',.67,1.077,.051*power,!spinning)
    const packFlow=s.packs?(+s.packs[0]+ +s.packs[1])*.5:1
    const supply=s.bleed?apu:+s.engines.some((e,i)=>e.phase==='run'&&s.air?.[i])
    if(bank){
      if(s.bleed&&!bleed)valve=voice('valve',-.12,false,1,.85)
      if(!s.bleed&&valve){
        if(voices.has(valve))fade(valve,.17)
        valve=null
      }
      bed('bleed','vent',-.04,.89,.041*supply*packFlow)
      bed('tail','apu',.08,.3+.81*apu,.143*Math.sqrt(apu))
      bed('whine','starter',.04,.21+.52*apu,.0365*Math.sqrt(apu)*(1-.68*apu))
      return engines(s)
    }
    bed('bleed','vent',-.04,1.05,.075*supply*packFlow)
    bed('tail','apu',.08,.25+.75*apu,.136*Math.sqrt(apu))
    for(let i=0;i<4;i++){
      const e=s.engines[i],n=limit(e.n1/95),core=limit((e.n2+e.n3)/200)
      const pan=[-.68,-.31,.31,.68][i],distance=i===1||i===2?1:.79
      const crank=e.phase==='crank',light=e.phase==='light'
      const speed=1+pan*.01
      const drive=crank?1:light?limit((.48-core)/.35):0
      const surge=light?.137*limit((.56-core)/.4):0
      bed(3*i,'starter',pan,.36+1.54*Math.sqrt(core),distance*drive*.14)
      bed(3*i+1,'core',pan,speed*(.24+core*.98),distance*(core*.196+surge))
      bed(3*i+2,'fan',pan,speed*(.39+1.53*n),distance*(n**.85*.34))
    }
  }
  function effect(kind){
    if(!bank&&(kind==='selector'||kind==='slide'))kind='dial'
    if((kind!=='chime'&&kind!=='selector'&&kind!=='slide'&&!Object.hasOwn(impacts,kind))||!wake())return
    if(bank){
      if(kind==='slide'){
        if(context.currentTime-lastSlide<.09)return
        lastSlide=context.currentTime
      }
      if(kind==='key'&&(button=!button))kind='button'
      if(kind==='dial'&&(click=!click))kind='click'
    }
    const fixed=kind==='chime'
    if(fixed&&ring)fade(ring,.065)
    const v=voice(kind,fixed?0:(Math.random()-.5)*.4,false,fixed?1:.95+Math.random()*.1,bank&&kind==='power'?.72:1)
    if(fixed)ring=v
  }
  function hush(){
    clearTimeout(clock)
    for(const v of voices)fade(v,.06)
    beds.clear()
    ring=valve=null
    starts.length=0
    restore?.();restore=null
  }
  function sync(){
    if(closed)return
    if(!live())hush()
    else if(wake()&&latest)update(latest)
  }
  return {
    enable(){enabled=true;sync()},
    mute(value){if(value!==muted){muted=value;sync()}},
    suspend(value){if(value!==hidden){hidden=value;sync()}},
    update,effect,
    dispose(){
      if(closed)return
      closed=true
      hush()
      latest=bank=null
      buffers.clear()
      if(context)setTimeout(()=>{
        context.close().catch(()=>{})
        voices.clear()
      },80)
    }
  }
}
