import {black,white,green,cyan,amber,red,pale,slate,panel,clamp,fuel,gross,utc,flapLabels} from './avionics-paint.js'
import {isStarting as starting,atIdle} from './systems.js'

const positions=[46,126,258,338]
const mode={off:'OFF',crank:'START',light:'IGN',run:'AVAIL',stop:'STOP'}
const lighted=e=>atIdle(e)||e.phase==='light'
const pressure=s=>s.bleed&&s.apu.available
const totalFlow=s=>s.engines.reduce((val,e)=>val+e.ff,0)

function dial(p,x,y,r,f,legend,hot=false){
  const {arc,tick,label}=p
  const stop=hot?90:104
  const start=-stop
  arc(x,y,r,start,stop,white,2)
  arc(x,y,r+.3,stop-15,stop,red,3.8)
  for(let i=0;i<5;i++)tick(x,y,r,start+(stop*2-15)*i/5,i%2?4:6,white,1.5)
  if(f>0)arc(x,y,r-3,start,start+clamp(f)*(stop*2-15),green,2)
  tick(x,y,r+3,start+clamp(f,0,1.05)*(stop*2-15),r+3,green,2.7)
  label(x,y+(hot?12:17),legend,hot?18:19,green)
}

export function ewd(p,s){
  const {label,line,arc,box,tick}=p
  label(10,12,s.autoThrust?'A/THR':'MAN',12,s.autoThrust?cyan:white,'left')
  label(192,12,s.mode==='IGN'?'IGN / START':'NORM',12,s.mode==='IGN'?cyan:white)
  label(374,12,s.cruise?'CLB  91.0 %':'TOGA  96.2 %',12,cyan,'right')
  for(const [i,e] of s.engines.entries()){
    const x=positions[i],lit=lighted(e)
    const color=e.phase==='run'?green:starting(e)?cyan:e.phase==='stop'?amber:pale
    if(!s.cruise&&(lit||starting(e)))box(x-32,24,64,18,null,color,1.4)
    label(x,33,s.cruise?String(i+1):(i+1)+' '+mode[e.phase],13,s.cruise?white:color)
    const thrust=lit?clamp((e.n1/91)**2):0
    arc(x,70,21,-62,62,white,1.8)
    if(thrust>0)arc(x,70,18,-62,-62+124*thrust,green,3)
    tick(x,70,24,-62+124*thrust,9,green,2.2)
    label(x,71,Math.round(thrust*100),13,green)
    dial(p,x,117,33,e.n1/100,e.n1.toFixed(1))
    dial(p,x,190,31,e.egt/950,Math.round(e.egt),true)
    label(x,229,e.n3.toFixed(1),15,green)
    label(x,250,(e.ff/1000).toFixed(2),15,green)
  }
  for(const [y,t,u] of [[53,'THR','%'],[100,'N1','%'],[174,'EGT','°C']]){
    label(192,y,t,13)
    label(192,y+16,u,12,cyan)
  }
  label(192,229,'N3 %',12,cyan)
  label(192,250,'FF T/H',11,cyan)
  line(white,1.5,8,266,376,266)
  line(pale,1.25,189,270,189,450)
  // Two independent memo columns keep an engine transition legible while
  // overhead selections change.
  const hot=s.engines.findIndex(starting)
  const ready=s.engines.some(e=>e.phase!=='off')
  label(11,285,hot>=0?'ENG START':ready?'ENGINES':'ELEC',14,white,'left')
  line(white,1.4,11,294,hot>=0?87:ready?70:44,294)
  let y=310
  const memo=(v,color=green)=>{label(11,y,v,14,color,'left');y+=21}
  if(s.cruise){
    memo('F.USED  '+(s.cruise.blockFuel-fuel(s))+' KG')
    memo('FF   '+(totalFlow(s)/1000).toFixed(2)+' T/H')
  }else if(hot>=0||ready){
    for(const [i,e] of s.engines.entries())if(e.phase!=='off'){
      const phase=e.phase==='crank'?'CRANK':e.phase==='light'?'IGNITION':e.phase==='run'?'AVAIL':'STOP'
      memo('ENG '+(i+1)+'   '+phase,starting(e)?cyan:e.phase==='stop'?amber:green)
    }
  }else{
    if(s.external)memo('EXT PWR')
    if(s.battery)memo('BAT AUTO')
    if(s.apu.master)memo(s.apu.available?'APU AVAIL':s.apu.start?'APU START':'APU MASTER',s.apu.available?green:cyan)
  }
  if(s.mode==='IGN')memo('ENG MODE IGN',cyan)
  if(s.pumps)memo('FUEL PUMPS ON')
  else memo('FUEL PUMP OFF',amber)
  let right=285
  for(const [on,v] of [
    [s.bleed,'APU BLEED'],[s.belts,'SEAT BELTS'],[s.park,'PARK BRK ON'],
    [s.beacon,'BEACON ON'],[s.nav,'NAV & LOGO'],
    [s.landing||s.landingR,'LDG LT  '+(s.landing?'L ':'')+(s.landingR?'R':'')],
    [s.strobe,'STROBE ON'],[s.taxi,'TAXI LT']
  ])if(on){
    label(204,right,v,14,green,'left')
    right+=21
  }
  line(white,1.5,8,456,376,456)
  label(11,474,'FOB',13,white,'left')
  label(110,474,fuel(s),16,green,'right')
  label(117,474,'KG',12,cyan,'left')
  label(373,474,utc(s),15,white,'right')
}

// Systems are drawn as synoptics. Green paths carry power, fuel or bleed
// air. An open circuit is distinct from a connected but inactive one.
function valve(p,x,y,open,live,vertical=true,r=8){
  const color=live?green:white
  p.box(x-r+1,y-r+1,r*2-2,r*2-2,black)
  p.arc(x,y,r,0,360,color,1.7)
  p.tick(x,y,r,open===vertical?0:90,2*r,color,2)
}
function bar(p,x,y,r,value,legend){
  p.arc(x,y,r,-90,90,white,1.6)
  p.arc(x,y,r,-85,-65,amber,3.2)
  p.tick(x,y,r+1,-90+180*clamp(value),r+1,green,2.5)
  p.label(x,y+11,legend,15,green)
}
function column(p,x,y,v,t,w=63,on=true){
  p.box(x-w/2,y-14,w,28,null,white,1.25)
  p.label(x,y-24,t,12)
  p.label(x,y,v,14,on?green:pale)
}

function engine(p,s){
  const {label,line}=p
  label(372,17,'TRENT  970',12,cyan,'right')
  for(const [i,e] of s.engines.entries()){
    const x=positions[i]
    label(x,45,'ENG '+(i+1),14,starting(e)?cyan:white)
    label(x,73,e.n2.toFixed(1),17,green)
    label(x,98,e.n3.toFixed(1),17,green)
    line(slate,1.4,x-33,117,x+33,117)
    bar(p,x,165,27,e.oil/160,Math.round(e.oil))
    const heat=clamp((e.egt-16)/450)
    label(x,202,Math.round(16+heat*64),15,green)
    label(x,226,(19.3-heat*.9-i*.2).toFixed(1),15,green)
    line(slate,1.4,x-33,243,x+33,243)
    const vib=(v,m)=>(v*(.004+m*.001)+.035*Math.sin(s.time*1.6+i+m)*clamp(v/20)).toFixed(1)
    label(x,269,vib(e.n1,1),15,green)
    label(x,293,vib(e.n2,2),15,green)
    label(x,317,vib(e.n3,3),15,green)
    label(x,352,Math.round(e.ff),15,green)
  }
  for(const [y,t] of [[73,'N2'],[98,'N3'],[138,'OIL'],[202,'TEMP'],[226,'QTY'],[248,'VIB'],[269,'N1'],[293,'N2'],[317,'N3'],[345,'FF']])
    label(192,y,t,12)
  label(210,73,'%',10,cyan); label(210,98,'%',10,cyan)
  label(192,159,'PSI',12,cyan);label(217,202,'°C',10,cyan)
  label(214,226,'QT',10,cyan);label(192,360,'KG/H',11,cyan)
}

function apu(p,s){
  const {label,line,arc,tick}=p
  const a=s.apu
  label(373,17,a.available?'AVAIL':a.start?'START':a.master?'MASTER ON':'OFF',15,a.available?green:cyan,'right')
  for(const [x,name,v,ratio,unit] of [[102,'N',a.rpm,a.rpm/110,'%'],[282,'EGT',a.egt,a.egt/980,'°C']]){
    label(x,49,name,15)
    arc(x,142,72,-115,115,white,2.2)
    arc(x,142,72,93,115,red,5)
    for(let i=0;i<=5;i++)tick(x,142,72,-115+i*42,9)
    tick(x,142,75,-115+230*clamp(ratio),70,green,3)
    label(x,163,Math.round(v),25,green)
    label(x,185,unit,13,cyan)
  }
  line(pale,1,16,203,368,203)
  for(const [i,x] of [68,194].entries()){
    const out=a.available&&s.apuGenerators[i]
    label(x,228,'APU GEN '+(i+1),13)
    p.box(x-50,244,100,86,null,white,1.2)
    for(const [j,t] of ['%','V','HZ'].entries()){
      label(x+5,261+j*26,out?[s.external?0:21+i,115,400][j]:'--',16,out?green:pale,'right')
      label(x+14,261+j*26,t,12,cyan,'left')
    }
  }
  label(318,228,'BLEED',13)
  line(pressure(s)?green:white,2,318,247,318,296)
  valve(p,318,272,s.bleed,pressure(s),true,11)
  label(318,313,pressure(s)?'42':'0',17,green);label(318,333,'PSI',12,cyan)
  label(10,355,a.rpm>2?'FLAP OPEN':'FLAP CLOSED',12,a.rpm>2?green:white,'left')
  label(372,355,'OIL QTY  NORMAL',12,green,'right')
}

function electric(p,s){
  const {label,line,box}=p
  const apuOn=s.apu.available&&s.apuGen
  const ac=s.external||apuOn||s.engines.some((e,i)=>atIdle(e)&&s.gen[i])
  const dc=ac||s.battery
  label(192,17,'APU BAT  '+(s.apuBat?'ON':'OFF'),12,s.apuBat?green:pale)
  label(372,17,ac?'AC BUS':'DC BUS',13,ac?green:cyan,'right')
  for(const [i,x] of [47,143,241,337].entries()){
    const on=s.batteries?.[i]??s.battery
    column(p,x,70,on?(ac?'28 V':'25 V'):'OFF','BAT '+(i+1),64,on)
    line(on?green:white,1.8,x,85,x,117)
    valve(p,x,101,on,on)
    const gen=atIdle(s.engines[i])&&s.gen[i]
    column(p,x,331,gen?'115 V':s.gen[i]?'--':'OFF','GEN '+(i+1),64,gen)
    line(gen?green:white,1.8,x,239,x,273)
    valve(p,x,256,gen,gen)
    box(x-32,273,64,21,null,s.ground[i]?green:pale,1.3)
    label(x,284,'EXT '+(i+1),12,s.ground[i]?green:pale)
    label(x,358,gen?'400 HZ':'-- HZ',11,gen?green:pale)
  }
  for(const [y,t,on] of [[132,'DC',dc],[225,'AC',ac]]){
    box(21,y-13,342,26,panel)
    for(const [i,x] of [47,143,241,337].entries())label(x,y,t+' '+(i+1),14,on?green:white)
    for(const x of [95,192,289])line(on?green:pale,2,x-21,y,x+21,y)
  }
  for(const x of [47,337]){
    line(ac?green:white,1.8,x,146,x,212)
    box(x-18,165,36,26,black,white)
    label(x,178,'TR',13)
  }
  for(const [i,x] of [143,241].entries()){
    const on=s.apu.available&&s.apuGenerators[i]
    label(x,164,'APU '+(i+1),13,s.apuGenerators[i]?white:pale)
    line(on?green:white,1.8,x,176,x,211)
    valve(p,x,192,on,on)
  }
}

function bleed(p,s){
  const {label,line,box}=p
  const source=pressure(s)||s.engines.some((e,i)=>atIdle(e)&&s.air[i])
  for(const [i,x] of [87,297].entries()){
    const on=s.packs?.[i]!==false&&source
    box(x-60,54,120,70,null,white,1.3)
    label(x,72,'PACK '+(i+1),13)
    label(x,94,on?'21 °C':'OFF',16,on?green:pale)
    line(on?green:white,2,x,125,x,173)
    valve(p,x,149,s.packs?.[i]!==false,on)
    line(source?green:white,2,x-44,173,x+44,173)
    label(x,192,source?'42 PSI':'0 PSI',12,green)
    for(let j=0;j<2;j++){
      const n=i*2+j,e=s.engines[n],gas=atIdle(e)&&s.air[n]
      const ax=x+(j-.5)*88
      line(gas?green:white,2,ax,173,ax,257)
      valve(p,ax,227,s.air[n],gas)
      column(p,ax,301,gas?'ON':s.air[n]?'--':'OFF','ENG '+(n+1),62,gas)
      label(ax,336,gas?Math.round(e.egt*.46)+'°':'--',13,gas?green:pale)
    }
  }
  const apu=pressure(s),ink=apu?green:white
  line(ink,1.9,131,173,253,173)
  line(ink,1.9,192,173,192,253)
  valve(p,192,227,s.bleed,apu)
  label(192,271,'APU',14,ink)
  label(192,294,apu?'AVAIL':'--',12,apu?green:pale)
}


function fuelPage(p,s){
  const {label,line,box}=p
  label(372,17,'FUEL QTY   KG',12,cyan,'right')
  const q=fuel(s)
  label(192,45,'FOB',12)
  label(192,64,q,18,green)
  const trim=2*Math.round(q*.071/2),outer=Math.round(q*.064),feed=Math.round(q*.147)
  const mid=Math.round(q*.087),inner=(q-4*feed-2*outer-2*mid-trim)/2
  for(const [i,x] of [43,131,253,341].entries()){
    const y=i===0||i===3?73:93
    const pump=s.main[i]
    label(x,y-22,'ENG '+(i+1),12)
    line(pump?green:white,2,x,y,x,181)
    valve(p,x,y+18,pump,pump)
    box(x-11,129,22,18,black,pump?green:white)
    label(x,138,'P',12,pump?green:white)
    box(x-33,181,66,43,panel,white)
    label(x,203,feed,15,green)
    box(x-22,155,44,13,black)
    label(x,161,'FEED '+(i+1),10)
  }
  for(const sign of [-1,1]){
    for(const [i,[name,v]] of [['INNER',inner],['MID',mid],['OUTER',outer]].entries()){
      const x=192+sign*(37+i*58)
      box(x-29,224,58,50,panel,white)
      label(x,238,name,10)
      label(x,257,v,13,green)
    }
  }
  for(const x of [87,297]){
    line(white,1.8,x-43,124,x+43,124)
    valve(p,x,124,false,false,false)
  }
  line(white,1.7,192,271,192,302)
  valve(p,192,288,false,false)
  box(132,302,120,56,panel,white)
  label(192,317,'TRIM',12)
  label(192,339,trim,16,green)
  label(64,317,'ALL ENG FF',11)
  label(64,335,Math.round(totalFlow(s)/60),15,green)
  label(64,351,'KG/MIN',11,cyan)
  label(317,317,'FUEL TEMP',11)
  label(317,339,'+12 °C',14,green)
}

function hydraulics(p,s){
  const {label,line,box}=p
  for(const [i,x] of [98,286].entries()){
    const motors=s.engines.slice(i*2,i*2+2)
    const ratio=clamp(Math.max(...motors.map(e=>e.n2))/48)
    const live=ratio>.8
    label(x,47,i?'YELLOW':'GREEN',15)
    bar(p,x,122,50,ratio*.82,Math.round(ratio*100)*50)
    label(x,153,'PSI',12,cyan)
    line(live?green:white,2,x,168,x,198)
    line(live?green:white,2,x-42,214,x-42,185,x+42,185,x+42,214)
    for(const [i2,e] of motors.entries()){
      const a=x-42+i2*84,on=e.n2>38
      valve(p,a,222,on,on)
      label(a,248,'ENG '+(i*2+i2+1),12,on?green:white)
    }
    line(white,1.4,x-42,263,x-42,279,x+42,279,x+42,263)
    line(white,1.4,x,280,x,303)
    box(x-31,303,62,54,null,white)
    box(x-29,314+i*3,58,41-i*3,panel)
    line(green,2,x-29,314+i*3,x+29,314+i*3)
    label(x,337,i?'72 %':'78 %',13,green)
  }
  line(slate,1.3,192,50,192,361)
}

function door(p){
  const {label,line,box}=p
  label(302,17,'OXYGEN',15)
  line(white,1.3,272,29,333,29)
  line(pale,1.4,231,3,231,357)
  for(const dir of [-1,1]){
    const x=115+dir*54
    line(white,1.7,115,31,115+dir*28,49,x,99,x,274,115+dir*24,340,115,357)
    line(white,1.7,x,167,115+dir*108,186)
    line(white,1.7,x,263,115+dir*87,277)
    line(pale,1.25,115,89,115+dir*23,101,115+dir*23,270,115,287)
    for(let i=0;i<5;i++){
      const y=103+i*43
      box(x-9,y-11,18,22,black,green)
      label(x,y,i+1,12,green)
    }
    for(let i=0;i<3;i++){
      const a=115+dir*23,y=127+i*63
      box(a-7,y-9,14,18,black,green)
      label(a,y,i+1,10,green)
    }
  }
  label(115,72,'MAIN',11)
  label(115,105,'UPPER',10)
  for(const [i,v] of ['CKPT','CABIN','CREW'].entries()){
    label(303,70+i*73,v,12)
    label(303,92+i*73,i<2?[1830,1870][i]+' PSI':'NORMAL',14,green)
  }
  line(pale,1,242,262,367,262)
  label(303,302,'CAB PRESS',12)
  label(303,326,'NORMAL',14,green)
}

function environment(p,s){
  const {label,line,box}=p
  const flow=pressure(s)||s.engines.some((e,i)=>atIdle(e)&&s.air[i])
  if(s.page==='PRESS'){
    for(const [i,v] of ['Δ P','CAB V/S','CAB ALT'].entries()){
      const x=66+i*126
      label(x,69,v,13)
      bar(p,x,143,50,[0,.5,.036][i],['0.0','0','360'][i])
      label(x,177,['PSI','FT/MIN','FT'][i],12,cyan)
    }
    line(white,2,24,290,24,269,50,235,332,235,357,255,357,310,24,310,24,284)
    label(192,260,'CABIN',12)
    label(192,284,'AUTO',16,green)
    for(const x of [78,153,231,306]){
      box(x-15,303,30,17,black)
      line(white,1.7,x-16,295,x-16,310,x-10,310)
      line(green,2.4,x+17,310,x-10,327)
    }
    label(192,349,'OUTFLOW VALVES',11)
    return
  }
  for(let i=0;i<2;i++){
    const y=81+i*91
    label(32,y+10,i?'MAIN':'UPPER',11)
    box(66,y-23,300,67,null,white)
    for(let j=0;j<5;j++){
      const x=96+j*60
      if(j)line(pale,1,x-30,y-23,x-30,y+44)
      label(x,y,(''+(21+(j+i)%3))+'°',16,green)
      label(x,y+24,['FWD','MID 1','MID 2','MID 3','AFT'][j],11)
    }
  }
  line(white,1.5,110,216,110,242,276,242,276,216)
  for(const [i,x] of [110,276].entries()){
    const on=s.packs?.[i]!==false&&flow
    line(on?green:white,2,x,242,x,300)
    valve(p,x,272,on,on,true,11)
    label(x,316,'PACK '+(i+1),13)
    label(x,340,on?'ON':'OFF',14,on?green:pale)
  }
}

function wheel(p,s){
  const {label,line,box,arc}=p
  const axle=(x,y,n)=>{
    line(white,2,x,y,x,y+42*(n-1))
    for(let i=0;i<n;i++){
      const row=y+i*42
      line(white,2,x-24,row,x+24,row)
      for(const sign of [-1,1]){
        const xx=x+sign*24
        box(xx-12,row-17,24,34,slate,white)
        if(n>1&&i<2){
          label(xx,row,20+i*5,12,green)
          arc(xx,row,14,-48,48,green,2)
        }
      }
    }
  }
  label(192,44,'NLG',12)
  axle(192,75,1)
  for(const dir of [-1,1]){
    label(192+dir*143,100,'WLG',12)
    axle(192+dir*143,135,2)
    label(192+dir*56,165,'BLG',12)
    axle(192+dir*56,198,3)
  }
  label(192,120,'BRK TEMP °C',12,cyan)
  label(192,327,'PARK BRK  '+(s.park?'ON':'OFF'),16,s.park?green:white)
  label(192,354,'ANTI SKID',12,green)
}

function surfaces(p,s){
  const {label,line,box}=p
  for(const dir of [-1,1]){
    const x=192
    line(white,2,x+dir*12,56,x+dir*175,139,x+dir*167,162,x+dir*17,116)
    for(let j=0;j<8;j++){
      const a=192+dir*(26+j*17),b=93+j*6
      const top=b-s.spoilers*4
      line(pale,1.4,a,b,a,b-17)
      line(green,2,a-6,top,a+6,top)
    }
    for(let j=0;j<3;j++){
      const a=192+dir*(48+j*49),b=140+j*16
      box(a-19,b,38,47,slate)
      line(white,1.6,a,b,a,b+46)
      line(green,3,a-11,b+9+s.flaps*8,a+11,b+9+s.flaps*8)
    }
    line(white,2,192+dir*12,241,192+dir*93,280,192+dir*88,299,192+dir*12,287)
    line(green,3,192+dir*13,287,192+dir*87,299)
  }
  label(192,48,'SPLR',12)
  label(192,219,'FLAPS  '+flapLabels[s.flaps],15,green)
  label(192,325,'RUD',12)
  line(white,1.7,109,343,275,343)
  line(green,2,192,335,192,351)
}

const pages={ENG:engine,APU:apu,ELEC:electric,BLEED:bleed,FUEL:fuelPage,HYD:hydraulics,
  DOOR:door,PRESS:environment,COND:environment,WHEEL:wheel,'F/CTL':surfaces}
export function systems(p,s){
  const {label,line}=p
  const title=pages[s.page]?s.page:'ENG'
  label(10,17,title,17,white,'left')
  line(white,1.6,10,29,10+title.length*10.4,29)
  pages[title](p,s)
  for(const y of [373,439])line(white,1.3,8,y,376,y)
  for(const x of [108,240])line(pale,1.25,x,373,x,439)
  for(const [i,t] of ['TAT','SAT'].entries()){
    label(11,394+i*25,t,12,white,'left')
    label(60,394+i*25,s.cruise?(i?'-51':'-19'):'+16',13,green)
    label(88,394+i*25,'°C',11,cyan)
  }
  label(174,392,'UTC',12)
  label(174,417,utc(s),17,green)
  for(const [i,t] of ['GW','CG','FOB'].entries()){
    const y=387+i*20
    label(248,y,t,12,white,'left')
    label(346,y,[gross(s),'33.4',fuel(s)][i],13,green,'right')
    label(364,y,i===1?'%':'KG',11,cyan)
  }
  const i=s.engines.findIndex(starting)
  label(192,466,i>=0?'ENG '+(i+1)+'   START':s.apu.start&&!s.apu.available?'APU   START':'STATUS   NORMAL',14,i>=0?cyan:green)
}
