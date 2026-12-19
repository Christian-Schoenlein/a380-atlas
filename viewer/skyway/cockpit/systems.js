// A deliberately compressed, parked-aircraft exhibit. These interpolated curves
// and permissives illustrate cause and effect, not aircraft performance data.
export const pages=['ENG','APU','BLEED','ELEC','FUEL','HYD','PRESS','COND','DOOR','F/CTL','WHEEL']
export const ranges=[10,20,40,80,160,320,640]
export const washDuration=6.8
export const bagTabs=['FLIGHT','TAKEOFF','LANDING','AIRPORT','DOCS']
export const airportTabs=['MAP','ARPT','RWY','TWY','STAND','EXIT']
export const ndModes=['LS','VOR','NAV','ARC','PLAN']
export const ndRows=[['CSTR','WPT','VORD','NDB','ARPT'],['VOR1','WX','TERR','TRAF','VOR2']]
export const isStarting=e=>e.phase==='crank'||e.phase==='light'
export const atIdle=e=>e.phase==='run'
const clamp=(v,b=0,t=1)=>Math.min(t,Math.max(b,v))
const ramp=(t,a,b)=>clamp((t-a)/(b-a))
const ease=(t,a,b)=>{const x=ramp(t,a,b);return x*x*(3-2*x)}
const lag=(a,b,t)=>a+(b-a)*t
const all=(n,value)=>Array(n).fill(value)
const ambient=16

export function initialState(){
  return {
    time:0,power:false,boot:0,battery:true,batteries:all(4,true),apuBat:true,
    gen:all(4,true),apuGenerators:[true,true],apuGen:true,ground:all(4,false),external:false,
    packs:[true,true],air:all(4,true),bleed:false,mode:'NORM',pumps:true,main:all(4,true),
    page:'ELEC',fuel:104280,apu:{master:false,start:false,available:false,elapsed:0,rpm:0,egt:ambient},
    engines:Array.from({length:4},()=>({
      master:false,phase:'off',elapsed:0,n1:0,n2:0,n3:0,egt:ambient,ff:0,oil:0,thrust:0
    })),
    hdg:250,alt:5000,vs:0,spd:160,qnh:1016,range:40,fd:true,autoThrust:false,
    ndMode:3,layers:{CSTR:false,WPT:false,VORD:true,NDB:false,ARPT:false,
      VOR1:true,WX:false,TERR:false,TRAF:false,VOR2:true,LS:false,VV:true},
    beacon:false,nav:false,taxi:false,landing:false,landingR:false,turn:false,nose:false,
    strobe:false,belts:false,park:true,flaps:0,spoilers:0,
    brightness:1,glare:1,consoleLevel:1,flood:.35,dome:false,domeLevel:1,storm:false,lampTest:false,
    wiper:0,washer:false,wash:0,
    bagPage:1,bagLight:1,contrast:1,airport:'MAP',
    radio:{selected:0,input:'',active:['123.900','132.375','DATA'],standby:['120.500','121.500','120.150']}
  }
}

function electrical(s){
  s.external=s.ground.some(Boolean)
  s.battery=s.batteries.every(Boolean)
  s.apuGen=s.apuGenerators.some(Boolean)
  s.pumps=s.main.every(Boolean)
  const bus=s.external||s.apuGen&&s.apu.available||s.engines.some((e,i)=>atIdle(e)&&s.gen[i])
  if(bus!==s.power){
    s.power=bus
    s.boot=0
    if(!bus){s.bleed=false;s.autoThrust=false;s.lampTest=false;s.wash=0;s.washer=false}
  }
}

function stop(e){
  e.master=false
  e.thrust=0
  if(e.phase!=='off'&&e.phase!=='stop'){e.phase='stop';e.elapsed=0}
}

// The guide and all switches read the same live state. Any order is allowed.
// A rejected command returns the control to look at next. It never queues
// a start to be performed without a new gesture.
function beforeStart(s,i){
  if(!s.power)return 'ext1'
  if(!s.apu.master)return 'apu'
  if(!s.apu.available)return s.apu.start?'apuWait':'start'
  if(!s.bleed)return 'bleed'
  if(!s.main[i])return 'main'+(i+1)
  if(s.mode!=='IGN')return 'mode'
  if(!s.park)return 'park'
  if(s.engines[i].phase==='stop')return 'coast'
  if(s.engines.filter(isStarting).length>=2)return 'spooling'
  if(s.engines[i].thrust>.001)return 'idle'+(i+1)
  return null
}

const toggles=['beacon','nav','taxi','landing','landingR','turn','nose','strobe','belts',
  'dome','storm','lampTest','park','fd','autoThrust','apuBat']
const banks={ext:'ground',bat:'batteries',gen:'gen',apuGen:'apuGenerators',pack:'packs',air:'air',main:'main'}
export const dimmers={
  brightness:[.2,1.3,.05],glare:[.1,1.4,.05],consoleLevel:[.1,1.4,.05],
  flood:[0,1,.05],domeLevel:[0,1,.05],bagLight:[.1,1.4,.05],contrast:[.5,1.4,.05]
}
export const dials={
  spd:[100,399,1],hdg:[0,359,1],alt:[0,43000,100],vs:[-6000,6000,100],
  qnh:[950,1050,1],range:[0,6,1],flaps:[0,4,1],spoilers:[0,4,1],
  wiper:[0,2,1],bagPage:[0,bagTabs.length-1,1],ndMode:[0,ndModes.length-1,1],...dimmers
}
export function adjust(s,id,by,absolute=false){
  if(!Number.isFinite(by))return
  const thrust=id==='thrust'||/^thrust[1-4]$/.test(id)
  if(thrust){
    const target=id==='thrust'?s.engines:[s.engines[+id.slice(-1)-1]]
    const v=clamp(absolute?by:target[0].thrust+by*.05)
    for(const e of target)e.thrust=v
    return
  }
  if(!Object.hasOwn(dials,id))return
  let [lo,hi,step]=dials[id]
  const current=id==='range'?ranges.indexOf(s.range):s[id]
  const value=absolute?by:current+by*step
  const n=Math.round(value/step)*step
  const bounded=clamp(Math.round(n*100)/100,lo,hi)
  s[id]=id==='range'?ranges[bounded]:id==='hdg'?(n%360+360)%360:bounded
  if(id==='domeLevel')s.dome=bounded>0
  if(id==='flaps'||id==='spoilers')s.page='F/CTL'
}

// A local radio display. The outer line keys select and exchange the two
// windows. No frequency data is transmitted or used outside this exhibit.
function tune(r,key){
  if(key.startsWith('select')||key.startsWith('swap')){
    const channel=+key.slice(-1)-1
    if(channel<0||channel>2||!Number.isInteger(channel))return
    r.selected=channel
    r.input=''
    if(key.startsWith('swap')){
      const previous=r.active[channel]
      r.active[channel]=r.standby[channel]
      r.standby[channel]=previous
    }
  }else if(key==='clear')r.input=''
  else if(key==='erase')r.input=r.input.slice(0,-1)
  else if(/^\d$/.test(key)){
    r.input+=key
    if(r.input.length===6){
      r.standby[r.selected]=r.input.slice(0,3)+'.'+r.input.slice(3)
      r.input=''
    }
  }
}
export function operate(s,id){
  const n=+id.slice(-1)-1,bank=banks[id.slice(0,-1)]
  const a=s.apu
  if(id.startsWith('nd:')&&Object.hasOwn(s.layers,id.slice(3))){
    if(!s.power)return 'ext1'
    const key=id.slice(3),on=!s.layers[key]
    // The top row shares one overlay. Weather and terrain also share
    // their raster layer, independently of bearings and traffic.
    if(ndRows[0].includes(key))for(const item of ndRows[0])s.layers[item]=false
    if(key==='WX'||key==='TERR')s.layers.WX=s.layers.TERR=false
    s.layers[key]=on
  }else if(id.startsWith('bag:')&&bagTabs.includes(id.slice(4))){
    if(!s.power)return 'ext1'
    s.bagPage=bagTabs.indexOf(id.slice(4))
  }else if(id.startsWith('map:')&&airportTabs.includes(id.slice(4))){
    if(!s.power)return 'ext1'
    s.airport=id==='map:EXIT'?'MAP':id.slice(4)
  }else if(id.startsWith('radio:')){
    if(!s.power)return 'ext1'
    tune(s.radio,id.slice(6))
  }else if(bank&&s[bank]?.[n]!==undefined){
    s[bank][n]=!s[bank][n]
    s.page=bank==='main'?'FUEL':bank==='packs'||bank==='air'?'BLEED':'ELEC'
    if(bank==='main'&&!s.main[n])stop(s.engines[n])
  }else if(toggles.includes(id)){
    if(id==='lampTest'&&!s.power)return 'ext1'
    s[id]=!s[id]
    if(id==='dome'&&s.dome&&!s.domeLevel)s.domeLevel=1
    if(id==='park')s.page='WHEEL'
  }else if(id==='washer'){
    if(!s.power)return 'ext1'
    s.washer=true
    s.wash=washDuration
  }else if(id==='apu'){
    if(!a.master&&!s.power)return 'ext1'
    a.master=!a.master
    if(!a.master){a.start=false;a.available=false;s.bleed=false}
    s.page='APU'
  }else if(id==='start'){
    if(!a.master)return 'apu'
    if(!s.apuBat)return 'apuBat'
    if(!s.power)return 'ext1'
    if(a.available||a.start)return null
    if(a.rpm>2)return 'coast'
    a.start=true
    a.elapsed=0
    s.page='APU'
  }else if(id==='bleed'){
    if(!s.bleed&&!a.available)return !a.master?'apu':a.start?'apuWait':'start'
    if(!s.power)return 'ext1'
    s.bleed=!s.bleed
    s.page='BLEED'
  }else if(id==='mode'){
    s.mode=s.mode==='IGN'?'NORM':'IGN'
    s.page='ENG'
  }else if(/^eng[1-4]$/.test(id)){
    const e=s.engines[n]
    if(e.master)stop(e)
    else{
      const reason=beforeStart(s,n)
      if(reason)return reason
      e.master=true
      e.phase='crank'
      e.elapsed=0
    }
    s.page='ENG'
  }else if(id.startsWith('sd:')&&pages.includes(id.slice(3))){
    s.page=id.slice(3)
  }else if(id==='nextPage'){
    s.page=pages[(pages.indexOf(s.page)+1)%pages.length]
  }else if(Object.hasOwn(dials,id)){
    const [min,max]=dials[id]
    if(id==='range'&&s.range===ranges.at(-1))s.range=ranges[0]
    else if(s[id]===max)adjust(s,id,min,true)
    else adjust(s,id,Object.hasOwn(dimmers,id)?3:1)
  }
  electrical(s)
  return null
}

function turbine(s,e,i,dt){
  e.elapsed+=dt
  if(isStarting(e)&&(!s.bleed||!s.power||s.mode!=='IGN'))stop(e)
  const t=e.elapsed
  const spool=1-Math.exp(-dt*1.6)
  if(e.phase==='stop'||e.phase==='off'){
    e.ff=0
    e.egt=lag(e.egt,ambient,1-Math.exp(-dt*.146))
    if(e.phase==='stop'){
      e.n1*=Math.exp(-dt*.62)
      e.n2*=Math.exp(-dt*.82)
      e.n3*=Math.exp(-dt*.92)
      e.oil*=Math.exp(-dt*.96)
      if(e.n1<.52&&e.n3<.72){e.phase='off';e.n1=e.n2=e.n3=e.oil=0}
    }
    return
  }
  const bias=[.12,-.18,.08,-.09][i],idle=21+bias
  if(isStarting(e)){
    const finish=9+i*.12
    e.phase=t<2.4?'crank':t<finish?'light':'run'
    const fire=ease(t,2.4,finish)
    e.n3=24*ease(t,0,2.75)+(41+bias)*fire
    e.n2=8*ease(t,.6,3)+(50+bias)*ease(t,2.9,finish)
    e.n1=2.2*ease(t,1.45,3.8)+(idle-2.2)*ease(t,3.5,finish)
    e.ff=Math.round((760+27*i)*ease(t,2.38,3.26)-(165+24*i)*ease(t,5,finish))
    const heat=ambient+(575+4*i)*ease(t,2.42,5.25)-(188+4*i)*ease(t,5.25,finish)
    e.egt=Math.max(heat,e.egt*Math.exp(-dt*.13))
    e.oil=53*ease(t,.18,4.2)-3*fire
  }else{
    const n=e.thrust,drift=.072*Math.sin(s.time*1.5+i*2.35)
    e.n1=lag(e.n1,idle+70*n+drift,spool*.62)
    e.n2=lag(e.n2,58+37*n+bias+drift,spool*.8)
    e.n3=lag(e.n3,65+32*n+bias+drift,spool)
    e.ff=lag(e.ff,595+3*i+8670*n**1.7,spool)
    e.oil=lag(e.oil,50+19*n,spool)
    e.egt=lag(e.egt,403+396*n+bias*13+drift*4,spool*.45)
  }
}
function tick(s,dt){
  s.time+=dt
  if(s.wash){
    s.wash=Math.max(0,s.wash-dt)
    if(s.wash<washDuration-.3)s.washer=false
  }
  const a=s.apu
  if(a.start&&!a.available&&(!s.power||!s.apuBat))a.start=false
  if(a.master&&(a.start||a.available)){
    const t=a.elapsed+=dt
    a.rpm=100*ease(t,0,7)
    a.egt=ambient+604*ease(t,1.14,4)-212*ease(t,4,7)
    if(t>=7){a.available=true;a.start=false}
  }else{
    a.rpm=Math.max(0,a.rpm-dt*20)
    a.egt=lag(a.egt,ambient,1-Math.exp(-dt*.2))
  }
  let flow=a.rpm*.96
  for(let i=0;i<4;i++){
    const e=s.engines[i]
    turbine(s,e,i,dt)
    flow+=e.ff
  }
  s.fuel=Math.max(0,s.fuel-flow*dt/3600)
  electrical(s)
  if(s.power)s.boot=Math.min(1,s.boot+dt/2.4)
}

export function advance(s,delta){
  if(!Number.isFinite(delta)||delta<=0)return
  // Fixed maximum substep keeps cut-outs and spool races consistent at low FPS.
  while(delta>0){
    const dt=Math.min(delta,.05)
    tick(s,dt)
    delta-=dt
  }
}

export function guide(s){
  // The number attached to a step represents completed actions. Wait states
  // have no target and are advanced by actual engine readings, never a timer.
  const step=(index,id,view,progress=0)=>({index,id,view,progress})
  if(!s.power)return step(0,'ext1','electric')
  const complete=s.engines.every(atIdle)
  if(!complete){
    if(!s.apu.master)return step(1,'apu','apu')
    if(!s.apu.available){
      if(!s.apuBat)return step(2,'apuBat','electric')
      if(s.apu.start)return step(3,'apuWait','system',s.apu.rpm/100)
      if(s.apu.rpm>2)return step(2,'apuCool','system',1-s.apu.rpm/100)
      return step(2,'start','apu')
    }
    if(!s.bleed)return step(3,'bleed','air')
  }
  if(!s.beacon)return step(4,'beacon','lights')
  if(!complete){
    if(s.mode!=='IGN')return step(5,'mode','ignition')
    if(!s.park)return step(5,'park','brake')
    const i=s.engines.findIndex(e=>!e.master)
    const busy=s.engines.filter(isStarting)
    const started=s.engines.filter(e=>e.master).length
    if(i===-1||busy.length>=2||started===2&&busy.length){
      const frac=Math.min(...busy.map(e=>e.elapsed/9.36))
      return step(6+started,'spooling','instruments',clamp(frac))
    }
    const e=s.engines[i]
    if(!s.main[i])return step(6+started,'main'+(i+1),'fuel')
    if(e.phase==='stop')return step(6+started,'cool','engines',1-clamp(e.n1/36))
    if(e.thrust>.001)return step(6+started,'idle'+(i+1),'thrust')
    return step(6+started,'eng'+(i+1),'engines')
  }
  if(s.mode!=='NORM')return step(10,'normal','ignition')
  return step(11,'running','deck',1)
}
