// Original simulated flight deck artwork. The route and aircraft values
// belong to the exhibit. All time, light and movement follow its state.
import {brush,black,white,green,cyan,amber,pale,slate,panel,clamp,utc,gross,fuel,flapLabels,pad} from './avionics-paint.js'
import {ewd,systems} from './avionics-engines.js'
import {pfd,nd,airport,standby,ddr,course} from './avionics-flight.js'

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
const arrivalFuel=s=>Math.max(0,fuel(s)/1000-taxi-trip)
function plan(p,s){
  const {label,line,box}=p
  fms(p,1)
  label(10,69,'FROM',12,white,'left')
  for(const [x,t] of [[101,'UTC'],[198,'SPD / ALT'],[301,'DIST'],[352,'TRK']])label(x,69,t,12)
  for(let i=0;i<12;i++){
    const [,distance,name,time,speed,alt,track]=course[i]
    const y=95+i*25,color=i?green:white
    label(10,y,name,14,color,'left')
    label(101,y,time,12,color)
    label(198,y,speed+' / '+pad(alt,5),12,color)
    line(green,1.3,265,y-12,265,y+13)
    line(green,1.3,261,y,269,y)
    label(301,y,Math.round(distance),12,color)
    label(352,y,track+'°',12,color)
  }
  line(white,1.4,6,391,378,391)
  for(const [x,name,v] of [[29,'DEST','KLAX'],[101,'UTC','17:45'],[198,'EFOB',arrivalFuel(s).toFixed(1)],[316,'DIST','5040 NM']]){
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
  const {label,box,line}=p
  box(0,0,444,40,'#133969')
  label(11,21,'Lufthansa',21,white,'left')
  label(435,21,'DLH380    D-AIMK',14,white,'right')
  for(const [i,t] of ['FLIGHT','TAKEOFF','LANDING','AIRPORT','DOCS'].entries()){
    box(i*89,41,88,24,i===1?'#416594':panel)
    label(i*89+44,53,t,12)
  }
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
  box(0,274,444,26,slate)
  label(222,288,'PERFORMANCE   |   A380-841   |   '+utc(s).slice(0,5)+' UTC',12)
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

export function renderDisplay(ctx,kind,s){
  const [w,h]=faces[kind]||[384,492]
  const p=brush(ctx)
  ctx.save()
  try{
    ctx.setTransform(ctx.canvas.width/w,0,0,ctx.canvas.height/h,0,0)
    ctx.textBaseline='middle'
    ctx.lineJoin='round'
    p.box(0,0,w,h,black)
    if(s.power===false)return
    if(s.boot<1&&kind!=='CLOCK'&&kind!=='BRAKE')selfTest(p,kind,s.boot,w,h)
    else painters[kind]?.(p,s)
  }finally{ctx.restore()}
}
