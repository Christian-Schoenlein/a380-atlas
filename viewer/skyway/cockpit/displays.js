// Original simulated flight deck artwork. The route and aircraft values
// belong to the exhibit. All time, light and movement follow its state.
import {brush,black,white,green,cyan,amber,pale,slate,panel,clamp,utc,gross,fuel,flapLabels,pad} from './avionics-paint.js'
import {ewd,systems} from './avionics-engines.js'
import {pfd,nd,airport,airportPlan,standby,ddr,course} from './avionics-flight.js'
import {bagTabs,atIdle} from './systems.js'

function fms(p,side){
  const {label,box}=p
  label(9,12,'FMS '+side,12,cyan,'left')
  label(375,12,'DLH380',12,white,'right')
  for(const [i,t] of ['ACTIVE','POSITION','SEC INDX','DATA'].entries()){
    box(4+94*i,25,92,25,i?panel:slate,pale,1)
    label(44+94*i,38,t,11)
    p.shape(white,81+94*i,35,90+94*i,35,85+94*i,41)
  }
}
const taxi=.7,trip=91.2
// The planned trip includes the fuel already burned in the cruise insert.
const arrivalFuel=s=>Math.max(0,(s.cruise?.blockFuel??fuel(s))/1000-taxi-trip)
function plan(p,s){
  const {label,line,box}=p
  fms(p,1)
  label(10,69,'FROM',12,white,'left')
  for(const [x,t] of [[101,'UTC'],[198,'SPD / ALT'],[301,'DIST'],[352,'TRK']])label(x,69,t,12)
  const start=s.cruise?.from??0
  for(let i=0;i<Math.min(12,course.length-start);i++){
    const [,distance,name,time,speed,alt,track]=course[start+i]
    const y=95+i*25,color=i?green:white
    label(10,y,name,14,color,'left')
    label(101,y,time,12,color)
    label(198,y,speed+' / '+pad(alt,5),12,color)
    line(green,1.3,265,y-12,265,y+13)
    line(green,1.3,261,y,269,y)
    label(301,y,Math.round(Math.max(0,distance-(s.cruise?.along??0))),12,color)
    label(352,y,track+'°',12,color)
  }
  line(white,1.4,6,391,378,391)
  for(const [x,name,v] of [[29,'DEST','KLAX'],[101,'UTC','17:45'],[198,'EFOB',arrivalFuel(s).toFixed(1)],[316,'DIST',Math.round(5040-(s.cruise?.along??0))+' NM']]){
    label(x,410,name,12)
    label(x,431,v,15,green)
  }
  for(const [i,t] of ['NEXT','F-PLN INFO','DIR TO'].entries()){
    box(8+126*i,451,114,30,panel,pale,1)
    label(65+126*i,467,t,12)
  }
}
function init(p,s){
  const {label,box}=p
  fms(p,2)
  label(192,75,'INIT  /  FUEL PRED',16)
  const fw=(fuel(s)/1000).toFixed(1),gw=(gross(s)/1000).toFixed(1)
  const rows=[
    ['FROM / TO','EDDF / KLAX','ALTN','KONT'],['CO RTE','FRALAX01','FLT NBR','DLH380'],
    ['COST INDEX','086','CRZ FL','FL 330'],['ZFW / ZFWCG','343.9 / 33.4','FOB',fw],
    ['TAXI',taxi,'TRIP / TIME',trip+' / 11:35'],['RTE RSV','3.2 / 3.5','ALTN / TIME','3.4 / 00:28'],
    ['FINAL','4.1 / 00:30','EXTRA',(arrivalFuel(s)-10.7).toFixed(1)],['GW',gw,'LW',(343.9+arrivalFuel(s)).toFixed(1)]]
  for(const [i,item] of rows.entries()){
    const y=105+i*47
    for(const j of [0,1]){
      const x=97+j*190
      label(x,y,item[j*2],11)
      box(x-78,y+9,156,25,panel,pale,1)
      label(x,y+22,item[1+j*2],14,i<5?cyan:green)
    }
  }
}

function efb(p,s){
  const {label,box}=p
  box(0,0,444,40,'#133969')
  label(11,21,'Lufthansa',21,white,'left')
  label(435,21,'DLH380    D-AIMK',14,white,'right')
  for(const [i,t] of bagTabs.entries()){
    box(i*89,41,88,24,i===s.bagPage?'#416594':panel)
    label(i*89+44,53,t,12)
  }
  const pages=[flight,takeoff,landing,diagram,documents]
  const category=pages[s.bagPage](p,s)
  box(0,274,444,26,slate)
  label(222,288,category+'   |   A380-841   |   '+utc(s).slice(0,5)+' UTC',12)
}

function flight(p,s){
  const {label,line,arc,c,shape,box}=p
  for(const [x,code,city,t] of [[56,'FRA','FRANKFURT',course[0][3]],[388,'LAX','LOS ANGELES','17:45']]){
    label(x,103,code,31)
    label(x,130,city,13,pale)
    label(x,151,t,16,cyan)
  }
  c.beginPath()
  c.moveTo(117,131);c.quadraticCurveTo(222,58,327,131)
  c.lineWidth=1.5;c.strokeStyle=green;c.stroke()
  for(const x of [117,327])arc(x,131,3.8,0,360,green,2)
  // Flight symbol follows the arc tangent at its apex.
  box(198,88,48,13,black)
  shape(green,243,95,238,93,228,93,216,79,212,79,218,93,208,93,
    203,88,200,88,202,95,200,102,203,102,208,97,218,97,212,111,
    216,111,228,97,238,97)
  label(222,124,'5 040 NM',14)
  label(222,145,'11 H 35',13,pale)
  line(slate,1,12,175,432,175)
  for(const [i,[title,val]] of [
    ['AIRCRAFT','A380-841'],s.cruise?['PHASE','CRUISE']:['STAND','C'],s.cruise?['LEVEL','FL 330']:['DEPARTURE','25C'],
    ['GROSS WT',(gross(s)/1000).toFixed(1)+' T'],['FUEL',(fuel(s)/1000).toFixed(1)+' T'],['DEST FUEL',arrivalFuel(s).toFixed(1)+' T']
  ].entries()){
    const x=10+i%3*143,y=184+43*Math.floor(i/3)
    box(x,y,138,39,panel)
    label(x+12,y+11,title,11,pale,'left')
    label(x+126,y+29,val,14,green,'right')
  }
  return 'FLIGHT PLAN'
}

function takeoff(p,s){
  const {label,box,line}=p
  const pills=['EDDF / FRA','RWY  25C','INT  B','DRY','WND  250 / 08','OAT   +16°C','QNH   '+s.qnh,'PACKS  '+(s.packs.some(Boolean)?'ON':'OFF')]
  for(const [i,t] of pills.entries()){
    const y=83+24*i
    box(9,y-10,134,20,panel,slate,1)
    label(18,y,t,12,cyan,'left')
  }
  label(294,89,'TAKEOFF DATA',17)
  const rows=[['GW',(gross(s)/1000).toFixed(1)+' T'],['THRUST','TOGA'],['FLAPS',flapLabels[s.flaps]],
    ['V1','149 KT'],['VR','154 KT'],['V2','162 KT'],['TRIM','UP 1.2']]
  for(const [i,[t,v]] of rows.entries()){
    const y=117+22*i
    label(166,y,t,13,white,'left')
    label(426,y,v,15,green,'right')
    line(slate,1,166,y+10,426,y+10)
  }
  return 'PERFORMANCE'
}

function landing(p,s){
  const {label,line,box}=p
  label(12,88,'KLAX     LOS ANGELES',17,white,'left')
  label(432,88,'ETA   17:45 UTC',14,cyan,'right')
  const fuel=arrivalFuel(s)
  for(const [i,[key,val]] of [['EST LDG WT',343.9+fuel],['DEST FUEL',fuel]].entries()){
    const x=12+i*214
    box(x,106,206,36,panel)
    label(x+9,124,key,12,pale,'left')
    label(x+196,124,val.toFixed(1)+' T',16,green,'right')
  }
  label(12,165,'CURRENT CONFIGURATION',13,pale,'left')
  const lamps=s.landing?s.landingR?'L + R':'L':s.landingR?'R':'OFF'
  for(const [i,[key,value]] of [['FLAPS',flapLabels[s.flaps]],['SPEED BRAKE',s.spoilers*25+'%'],
    ['LANDING LIGHTS',lamps],['PARK BRAKE',s.park?'ON':'OFF']].entries()){
    const y=188+22*i
    label(14,y,key,13,white,'left')
    label(428,y,value,14,green,'right')
    line(slate,1,12,y+10,432,y+10)
  }
  return 'ARRIVAL'
}

function diagram(p){
  const {label,c,box,clip}=p
  label(10,82,'EDDF   FRANKFURT',14,white,'left')
  label(434,82,'RWY  25C',14,cyan,'right')
  clip(9,96,426,169)
  box(9,96,426,169,'#161f2a')
  airportPlan(p,222,181,.74,44,-45,.035)
  c.restore()
  return 'GROUND MAP'
}

function documents(p,s){
  const {label,line,box}=p
  const engines=s.engines.filter(atIdle).length
  const rows=[
    ['ELECTRICAL POWER',s.power],['APU AVAILABLE',s.apu.available],['APU BLEED',s.bleed],
    ['BEACON',s.beacon],['ENGINES RUNNING',engines===4,engines+' / 4'],['ENG MODE SELECTOR',s.mode==='NORM',s.mode]
  ]
  label(12,87,'START STATUS',16,white,'left')
  label(432,87,'LIVE',13,green,'right')
  for(const [i,[labelText,ok,value]] of rows.entries()){
    const y=117+26*i
    const colour=ok?green:pale
    box(15,y-7,14,14,panel,colour)
    if(ok)line(green,2,17,y-1,21,y+4,28,y-4)
    label(44,y,labelText,13,white,'left')
    label(428,y,value||(ok?'ON':'OFF'),13,colour,'right')
    line(slate,1,14,y+13,430,y+13)
  }
  return 'AIRCRAFT LOG'
}

function radio(p,s){
  const {active,standby,selected,input}=s.radio
  for(const [i,a] of active.entries()){
    const y=28+52*i
    const typed=input.padEnd(6,'–')
    const b=i===selected&&input?typed.slice(0,3)+'.'+typed.slice(3):standby[i]
    p.label(57,y,a,21,white)
    p.label(157,y,'VHF '+(i+1),14,white)
    p.label(260,y,b,21,i===selected?cyan:white)
    if(i<2)p.line(white,1.9,5,y+24,315,y+24)
  }
  p.box(207,3+52*selected,106,46,null,cyan,1.6)
  p.label(262,11+52*selected,'STBY',10,cyan)
}

function brake(p,s){
  const drive=Math.max(...s.engines.map(e=>e.n2))
  for(const [x,y,r] of [[80,81,69],[44,125,27],[116,125,27]]){
    p.arc(x,y,r,-90,90,white,2)
    p.arc(x,y,r,-7,68,green,5)
    for(let i=0;i<11;i++)p.tick(x,y,r,-90+18*i,r*.14,white,1.4)
    const v=y===81?Math.max(.7,clamp(drive/72)):(s.park?.71:.04)
    p.tick(x,y,r-3,v*180-90,r-2,white,3)
    p.arc(x,y,3,0,360,white,4)
  }
  p.label(80,61,'ACCU',13)
  p.label(80,146,'BRAKES',13)
}

const segments=['abcdef','bc','abdeg','abcdg','bcfg','acdfg','acdefg','abc','abcdefg','abcdfg']
function clock(p,s){
  // The clock is mounted on a 71 x 16 mm strip. Its eight character cells
  // (including the colons) match the pitch of the original segment geometry.
  p.c.translate(12.4,2)
  p.c.scale(.75,.95)
  let x=0
  for(const digit of utc(s)){
    if(digit===':'){
      for(const y of [28,53])p.box(x+11.5,y,4,5.25,amber)
      x+=34
      continue
    }
    const strokes=segments[+digit]
    for(const [k,dx,dy] of [['a',3,16],['g',3,41],['d',3,66]]){
      const u=x+dx
      p.shape(strokes.includes(k)?amber:'#271c11',u,dy,u+3,dy-2.5,u+18,dy-2.5,u+21,dy,u+18,dy+2.5,u+3,dy+2.5)
    }
    for(const [k,dx,dy] of [['f',2,17],['b',25,17],['e',2,42],['c',25,42]]){
      const u=x+dx
      p.shape(strokes.includes(k)?amber:'#271c11',u,dy,u+2.5,dy+3,u+2.5,dy+20,u,dy+23,u-2.5,dy+20,u-2.5,dy+3)
    }
    x+=34
  }
}

const painters={EWD:ewd,SD:systems,PFD:pfd,ND:nd,OANS:airport,ISIS:standby,DDR:ddr,
  FPLN:plan,INIT:init,EFB:efb,RMP:radio,BRAKE:brake,CLOCK:clock}
const faces={ISIS:[160,160],DDR:[160,160],BRAKE:[160,160],EFB:[444,300],RMP:[320,158],CLOCK:[224,84]}

function selfTest(p,kind,progress,w,h){
  const scale=Math.min(w/384,h/300)
  const {c,line,box,label}=p
  c.save()
  c.translate(w*.5,h*.5)
  c.scale(scale,scale)
  label(0,-58,kind,17,white)
  label(0,-21,'SELF TEST',21,white)
  const n=clamp((progress-.06)/.62)
  const stripes=[white,cyan,green,amber,'#fb5471','#ff70ed']
  for(let i=0;i<6;i++)if(i<6*n)box(-72+i*24,7,22,10,stripes[i])
  line(slate,2,-72,30,72,30)
  line(white,2,-72,30,144*progress-72,30)
  c.restore()
}

export function renderDisplay(ctx,kind,s,tile){
  const [w,h]=faces[kind]||[384,492]
  const p=brush(ctx)
  ctx.save()
  try{
    if(tile){
      const [x,y,width,height]=tile
      ctx.setTransform(width/w,0,0,height/h,x,y)
      ctx.beginPath()
      ctx.rect(0,0,w,h)
      ctx.clip()
    }else ctx.setTransform(ctx.canvas.width/w,0,0,ctx.canvas.height/h,0,0)
    ctx.textBaseline='middle'
    ctx.lineJoin='round'
    p.box(0,0,w,h,black)
    if(s.power===false)return
    if(s.boot<1&&kind!=='CLOCK'&&kind!=='BRAKE')selfTest(p,kind,s.boot,w,h)
    else painters[kind]?.(p,s)
  }finally{ctx.restore()}
}
