import {black,white,green,cyan,yellow,red,magenta,slate,pale,panel,rad,clamp,pad,flapLabels,heading,selected,altitude} from './avionics-paint.js'
import {airportTabs,ndModes} from './systems.js'
import {paintRadar} from './radar.js'

// The aircraft is parked. The heading bug and target readouts follow the
// selector knobs, but the horizon, map and speed tape stay with the airframe.
function horizon(p,x,y,r){
  const {c,line,box,shape,tick,clip,label}=p
  c.save()
  c.translate(x,y)
  c.scale(r/110,r/110)
  clip(-94,-110,188,220)
  c.beginPath()
  c.arc(0,0,110,0,2*Math.PI)
  c.clip()
  box(-110,-110,220,110,'#138de0')
  box(-110,0,220,110,'#98502f')
  line(white,1.8,-110,0,110,0)
  for(let i=-9;i<=9;i++)if(i){
    const y=i*9,w=i%4===0?32:i%2===0?16:8
    line(white,1.5,-w,y,w,y)
    if(i%4===0){
      label(-45,y,Math.abs(i*2.5),11)
      label(45,y,Math.abs(i*2.5),11)
    }
  }
  for(const a of [-45,-30,-20,-10,10,20,30,45])tick(0,0,110,a,a%30===0?11:7)
  line(white,1.3,-60,-86,60,-86)
  shape(yellow,-6,-99,0,-109,6,-99)
  box(-6,-97,12,4,yellow)
  for(const i of [-1,1]){
    for(const [color,w] of [[yellow,8],[black,4]])line(color,w,i*94,0,i*54,0,i*54,13)
  }
  box(-4,-4,8,8,black,yellow,2)
  c.restore()
  shape(yellow,-6,-120,6,-120,0,-111)
  c.restore()
}

function tape(p,s){
  const {label,line,clip,c,box,shape}=p
  const alt=s.cruise?s.alt:altitude(s)
  box(6,89,44,189,slate)
  line(white,1.5,6,89,50,89,50,278,6,278)
  clip(7,90,44,186)
  for(let i=s.cruise?-5:0;i<6;i++){
    const y=184-i*18
    line(white,1.8,43,y,50,y)
    if(Math.abs(i)%2===1)label(38,y,(s.cruise?s.spd:30)+i*10,13,white,'right')
  }
  c.restore()
  if(!s.cruise)for(let i=0;i<6;i++)box(50,189+15*i,4,8,red)
  line(yellow,2.4,1,184,57,184)
  shape(yellow,45,184,59,179,59,189)
  label(32,78,pad(s.spd,3),15,cyan)
  label(8,299,s.cruise?'.850':'V1 149',11,s.cruise?green:cyan,'left')
  box(280,89,53,189,slate)
  line(white,1.5,333,89,280,89,280,278,333,278)
  clip(279,88,54,190)
  for(let n=Math.round(alt/100)-6;n<=Math.round(alt/100)+6;n++){
    const y=184+(alt-n*100)*.184
    line(white,1.5,280,y,289,y)
    if(n%2===0)label(328,y,n<0?n*100:pad(n,2)+'00',13,white,'right')
  }
  c.restore()
  box(278,168,65,32,black,yellow,1.9)
  label(311,184,alt<0?String(alt):pad(alt,5),18,green,'center',60)
  shape(yellow,265,179,277,184,265,189)
  label(308,78,pad(s.alt,5),15,cyan)
  if(s.cruise)label(311,299,'STD',14,cyan)
  else{
    label(296,299,'QNH',12)
    label(337,299,s.qnh,14,cyan)
  }
  shape(slate,350,85,365,110,378,184,365,258,350,283)
  for(let i=-3;i<=3;i++){
    const y=184+i*25
    line(white,1.6,349,y,355,y)
    if(i)label(362,y,[0,1,2,6][Math.abs(i)],10)
  }
  line(green,2.5,344,184,379,184)
}

function headingTape(p,s){
  const {label,line,box,shape,clip,c}=p
  box(67,311,200,34,slate)
  line(white,1.4,67,311,267,311)
  clip(67,311,200,34)
  for(let i=-6;i<=6;i++){
    const x=167+i*17
    line(white,1.4,x,311,x,i%2?318:325)
    if(i%2===0)label(x,335,pad(heading/10+i/2),13)
  }
  c.restore()
  const offset=selected(s)
  const x=167+clamp(offset*3.4,-95,95)
  shape(cyan,x-6,312,x+6,312,x,322)
  label(clamp(x,79,255),301,pad(s.hdg%360,3),12,cyan)
  line(yellow,2.3,167,307,167,326)
}

function controls(p,s){
  const {line,label,box,shape}=p
  line(white,1.3,4,355,380,355)
  line(pale,1.3,184,357,184,487)
  label(12,373,'S',13,white,'left')
  label(166,373,'F',13,white,'right')
  label(86,373,flapLabels[s.flaps],16,s.flaps?green:white)
  line(white,1.8,66,409,78,404,103,405,122,410,67,410,66,409)
  for(let i=0;i<5;i++){
    const x=124+i*10,y=411+i*8
    line(white,2,x,y,x+4,y-4)
    if(i<4)label(x+7,y+10,i+1,9,pale)
  }
  for(let i=0;i<4;i++)line(white,2,62-i*12,411+i*8,59-i*12,407+i*8)
  const x=124+s.flaps*10,y=411+s.flaps*8
  line(green,2,118,410,x,y)
  shape(green,x-4,y,x+5,y+5,x+5,y-5)
  const u=Math.min(s.flaps,3)
  line(green,2,68,410,62-u*12,411+u*8)
  shape(green,65-u*12,411+u*8,56-u*12,406+u*8,56-u*12,416+u*8)
  label(90,466,'S / F',11,white)
  label(242,389,s.cruise?'THS':'T.O  THS',13)
  label(242,416,'33.4 %',17,cyan)
  label(242,445,'UP  1.2',13,green)
  box(298,363,47,114,slate,white)
  box(310,387,11,45,null,green)
  for(let i=0;i<8;i++){
    box(329,371+i*13,8,8,i%2?black:white)
    line(white,1.2,299,375+i*13,305,375+i*13)
  }
  line(magenta,2,315,375,315,456)
  line(green,3,300,407,324,407)
  shape(green,349,407,359,401,359,413)
  label(359,379,'NU',10)
  label(359,462,'ND',10)
}

export function pfd(p,s){
  const {label,box,line}=p
  for(const x of [76,155,232,303])line(pale,1.2,x,6,x,48)
  if(s.cruise){
    label(38,17,'MACH',14,green)
    label(115,17,'ALT CRZ',13,green)
    label(194,17,'NAV',14,green)
    label(342,16,'AP 1',13)
  }else if(s.fd){
    label(115,17,'SRS',13,cyan)
    label(194,17,'RWY',13,cyan)
    label(194,36,'NAV',12,cyan)
    label(342,16,'1 FD 2',13)
  }
  if(s.autoThrust)label(342,38,'A/THR',13,cyan)
  if(s.vs!==0)label(115,36,(s.vs>0?'+':'')+s.vs,12,cyan)
  horizon(p,167,184,110)
  tape(p,s)
  if(s.fd){
    line(green,2,118,184,216,184)
    line(green,2,167,135,167,233)
    box(163,180,8,8,black,yellow,2)
  }
  if(s.layers.LS){
    label(38,17,'ILS 25C',13,magenta)
    label(38,35,'250°',13,magenta)
    for(const n of [-2,-1,1,2]){
      p.arc(270,184+n*20,3,0,360,white,1.3)
      p.arc(167+n*20,286,3,0,360,white,1.3)
    }
    p.shape(magenta,264,184,270,176,276,184,270,192)
    p.shape(magenta,159,286,167,281,175,286,167,291)
  }
  if(!s.cruise)label(167,271,'0',18,green)
  headingTape(p,s)
  controls(p,s)
}

function aircraft(p,x,y,r=1){
  const {c,line}=p
  c.save()
  c.translate(x,y)
  c.scale(r,r)
  line(yellow,3,0,-20,0,18)
  line(yellow,3,-18,5,0,-2,18,5)
  line(yellow,2.6,-7,15,0,12,7,15)
  c.restore()
}
function compass(p,s,r,x,y){
  const {c,label,arc,line,shape,tick}=p
  arc(x,y,r,-51,51,white,1.5)
  for(let i=-10;i<=10;i++){
    const a=5*i
    tick(x,y,r,a,i%2?6:11,white,1.7)
    if(i%2===0&&Math.abs(i)<10){
      c.save()
      c.translate(x,y)
      c.rotate(a*rad)
      label(0,-r-15,pad((heading+a)/10),13)
      c.restore()
    }
  }
  line(yellow,2.2,x,65,x,87)
  const a=selected(s)
  if(Math.abs(a)<=43){
    c.save()
    c.translate(x,y)
    c.rotate(a*rad)
    shape(cyan,-6,-r,6,-r,0,-r+11)
    c.restore()
  }
  label(192,28,pad(s.hdg%360,3)+'°',13,cyan)
}

// Schematic departure and profile for this exhibit. Coordinates are relative
// to the simulated stand and deliberately do not form a navigation dataset.
// Lateral and forward offsets, fix, UTC, speed, height, track. The FMS
// and the map use the same leg table, including the vertical profile.
export const course=[
  [0,0,'EDDF25C','06:10','---',360,250],[-1.2,3.8,'DF012','06:11',158,1800,232],
  [-2,7,'DF090','06:12',180,2500,238],[-1.7,10,'DF141','06:13',210,3100,257],
  [.7,14,'DF150','06:15',230,4600,280],[1.9,19,'MARUN','06:16',244,6100,263],
  [4,28,'TAU','06:18',250,9200,266],[9,35,'KORAB','06:20',275,11400,281],
  [19,55,'DIPOR','06:24',300,18000,277],[44,110,'NELSA','06:33',305,33000,275],
  [60,212,'NORKU','06:48',305,33000,259],[95,330,'SULIV','07:04',305,33000,267],
  [221,536,'NAT','07:34',305,33000,271]]
const aids=[[-3,4,'FFM'],[3.6,5,'FSO'],[-7,10,'ETAR'],[9,12,'WUR'],[-14,20,'WIB'],
  [14,23,'RID'],[-25,27,'RUD'],[22,45,'DUS'],[-36,72,'LUX'],[48,60,'KAS'],
  [58,125,'HAM'],[-90,142,'DUS'],[-116,238,'AMS'],[165,247,'BER'],[208,438,'CPH']]
function profile(p,s){
  const {label,line,clip,c,box}=p
  box(0,363,384,129,black)
  line(white,1.4,4,363,380,363)
  label(49,374,'FT',10,cyan,'right')
  const span=s.range||40,step=span<=10?2000:span<=40?5000:10000
  for(let i=0;i<=4;i++){
    const y=462-i*19
    line(slate,1,55,y,365,y)
    label(49,y,i*step,10,white,'right')
  }
  for(let i=0;i<=4;i++){
    const x=55+i*77
    line(pale,1,x,382,x,465)
    label(x,477,Number((span*i/4).toFixed(1)),11,cyan)
  }
  clip(55,380,310,83)
  const y=ft=>462-ft*19/step
  const x=nm=>55+310*nm/span
  const path=[]
  for(const leg of course){
    path.push(x(leg[1]),y(leg[5]))
    if(leg[1]>span)break
  }
  if(course.at(-1)[1]<span)path.push(x(span),y(course.at(-1)[5]))
  line(green,2.2,...path)
  line(cyan,1.5,55,y(s.alt),364,y(s.alt))
  if(span>20)line(magenta,2,x(19),385,x(19),464)
  c.restore()
}

// Track-up arc, rotating roses and north-up plan all use one map transform.
// The display remains parked. Only the selected heading, range and display
// settings move while comparing the two screens.
const symbols={
  VORD:aids,
  WPT:[[-3.4,5,'DF191'],[4,6,'DF620'],[-6,13,'SOBRA'],[10,18,'ANEKI'],[-16,22,'KOMIB'],
    [11,33,'TAKIT'],[-17,47,'NOVUM'],[34,54,'BIBTI'],[-52,110,'TIMIS'],[132,350,'BETEX']],
  ARPT:[[-4,3,'EDFE'],[3.2,6,'EDFZ'],[-8.5,15,'EDFM'],[12,18,'EDFK'],[-17,24,'EDFH'],
    [14,39,'ETAR'],[-27,51,'EDDK'],[36,71,'EDDL'],[-37,125,'EBBR'],[111,210,'EHAM']],
  NDB:[[-3,5,'FR'],[4.2,5,'FW'],[8,13,'WIB'],[-10,17,'MZ'],[13,22,'RDE'],
    [-18,34,'KBO'],[18,63,'KN'],[-35,114,'LUX'],[77,211,'EH']]
}
function north(p,x,y){
  p.label(x,y-15,'N',12)
  p.shape(white,x,y-5,x+5,y+11,x,y+7,x-5,y+11)
}
function rose(p,s,x,y,r,plan){
  const {c,arc,label,tick,line,shape}=p
  arc(x,y,r,0,360,white,1.5)
  if(plan){
    for(const [a,d] of ['N','E','S','W'].entries()){
      const t=a*Math.PI*.5
      label(x+(r+14)*Math.sin(t),y-(r+14)*Math.cos(t),d,14)
    }
    north(p,347,70)
  }else{
    for(let i=0;i<72;i++){
      const a=i*5
      tick(x,y,r,a,i%2?5:9)
      if(i%6===0){
        c.save()
        c.translate(x,y)
        c.rotate(a*rad)
        label(0,-r-13,pad((heading+a)%360/10),12)
        c.restore()
      }
    }
    line(yellow,2.1,x,y-r-10,x,y-r+8)
    c.save()
    c.translate(x,y)
    c.rotate(selected(s)*rad)
    shape(cyan,-6,-r,6,-r,0,-r+11)
    c.restore()
  }
  c.setLineDash([6,5])
  arc(x,y,r*.5,0,360,pale,1)
  c.setLineDash([])
  label(x-.5*r,y-12,s.range*.5,11,cyan)
}
function navigation(p,s,mode,x,y,r){
  const {line,c,arc,label,box,shape}=p
  const route=s.cruise?.legs??course
  const plan=mode==='PLAN',rotation=plan?heading*rad:0
  const scale=r/s.range,du=Math.cos(rotation)*scale,dv=Math.sin(rotation)*scale
  const project=(u,v)=>[x+du*u+dv*v,y+dv*u-du*v]
  // Keep the scale and radio bearings readable when layers are combined.
  const labels=[[x-20,y-22,x+20,y+22]]
  for(let i=0;i<2;i++)if(s.layers['VOR'+(i+1)]){
    const [u,v]=aids[i],bearing=Math.atan2(u,v)+rotation
    const cx=x+(r-21)*Math.sin(bearing),cy=y-(r-21)*Math.cos(bearing)
    labels.push([cx-10,cy-10,cx+10,cy+10])
  }
  paintRadar(p,s,x,y,r,rotation)
  if(mode==='ARC'){
    compass(p,s,r,x,y)
    c.setLineDash([6,5])
    for(let i=1;i<=3;i++)arc(x,y,r*i/4,-78,78,white,1.1)
    c.setLineDash([])
    for(let i=1;i<=3;i++){
      const d=r*i/4,u=x-.74*d,v=y-7-.74*d
      label(u,v,s.range*i/4,11,cyan)
      labels.push([u-12,v-7,u+12,v+7])
    }
  }else{
    rose(p,s,x,y,r,plan)
    labels.push([x-.5*r-12,y-19,x-.5*r+12,y-5])
  }

  c.save()
  c.beginPath()
  c.arc(x,y,r-1,0,Math.PI*2)
  c.clip()
  const a=selected(s)*rad+rotation
  if(mode==='NAV'||mode==='PLAN'||mode==='ARC'&&Math.abs(selected(s))<=50){
    c.setLineDash([10,7])
    line(cyan,1.2,x,y,x+r*Math.sin(a),y-r*Math.cos(a))
    c.setLineDash([])
  }
  if(mode==='LS'||mode==='VOR'){
    const approach=mode==='LS',color=approach?magenta:cyan
    c.save()
    c.translate(x,y)
    c.rotate(approach?0:Math.atan2(aids[0][0],aids[0][1]))
    for(const i of [-2,-1,1,2])arc(23*i,0,3,0,360,white,1.4)
    line(color,2.4,0,-r+6,0,-32,0,-48,-8,-34,0,-48,8,-34)
    line(color,2.4,0,32,0,r-10)
    line(color,3,0,-27,0,27)
    c.restore()
  }else{
    line(green,2.2,...route.flatMap(([u,v])=>project(u,v)))
  }

  // Draw constraints and then optional aids, in that order. Keep the
  // symbol labels clear of the aircraft and more important flight-plan text.
  function space(u,v,right,bottom){
    if(labels.some(([a,b,c,d])=>u<c&&v<d&&right>a&&bottom>b))return false
    labels.push([u,v,right,bottom])
    return true
  }
  function mark(leg,route,layer){
    const [u,v,name,,,ft]=leg
    const [sx,sy]=project(u,v)
    const constraint=route&&s.layers.CSTR
    const d=Math.hypot(u,v)*scale
    if(d<(route?28:40)||d>r-12||sx<7||sx>377)return
    // Keep both the label and the fix inside the circle. In north-up
    // plan a first fix off the left wing often needs a left-facing label.
    const w=name.length*6.7+2,h=constraint?25:13
    function place(side){
      const end=sx+side*(w+7)
      return end>2&&end<382&&Math.hypot(end-x,sy-14-y)<r-2&&
        space(Math.min(sx-6,end),sy-16,Math.max(sx+6,end),sy+(constraint?14:7))
    }
    const dx=place(1)?1:place(-1)?-1:0
    if(!dx)return
    const color=route?green:magenta
    if(layer==='ARPT'){
      for(let i=0;i<4;i++)p.tick(sx,sy,6,i*45,12,color)
    }else if(layer==='NDB'){
      arc(sx,sy,5,0,360,color,1.5)
      box(sx-1,sy-1,2,2,color)
    }else if(layer==='VORD'){
      line(color,1.5,sx-5,sy,sx-2.5,sy-4,sx+2.5,sy-4,sx+5,sy,sx+2.5,sy+4,sx-2.5,sy+4,sx-5,sy)
    }else line(color,1.5,sx,sy-5,sx+5,sy,sx,sy+5,sx-5,sy,sx,sy-5)
    const align=dx>0?'left':'right'
    box(sx+7*dx-(dx<0?w:0),sy-14,w,h,black)
    label(sx+8*dx,sy-7,name,11,color,align)
    if(constraint)label(sx+8*dx,sy+6,ft>=10000?'FL'+ft/100:ft,11,magenta,align)
  }
  if(mode!=='LS'&&mode!=='VOR')for(const leg of route)mark(leg,true)
  for(const [key,points] of Object.entries(symbols)){
    if(s.layers[key])for(const point of points)mark(point,false,key)
  }
  if(s.layers.TRAF){
    for(const [u,v,text] of [[-2.1,2,'+09'],[3,4,'+24'],[-5,7,'+35'],[12,9,'+52'],[-15,28,'+96'],[29,48,'+140']]){
      const [tx,ty]=project(u,v)
      const dist=Math.hypot(u,v)*scale
      const w=3.5*text.length+1
      if(dist<22||dist>r-19||!space(tx-w,ty-21,tx+w,ty+7))continue
      box(tx-w,ty-20,2*w,13,black)
      shape(cyan,tx,ty-6,tx+5,ty,tx,ty+6,tx-5,ty)
      label(tx,ty-13,text,11,cyan)
      line(cyan,1.4,tx+8,ty+6,tx+8,ty-5,tx+6,ty-2,tx+8,ty-5,tx+10,ty-2)
    }
  }
  c.restore()
  c.save()
  c.translate(x,y)
  c.rotate(rotation)
  aircraft(p,0,0,mode==='ARC'?1:.86)
  c.restore()
}

export function nd(p,s){
  const {label,c,line,clip,box}=p
  const mode=ndModes[s.ndMode],{VV,WX,TERR,TRAF}=s.layers
  const arc=mode==='ARC',bottom=VV?362:492
  const r=arc?(VV?247:355):(VV?129:161)
  const x=192,y=arc?73+r:(VV?194:244)
  clip(0,0,384,bottom)
  navigation(p,s,mode,x,y,r)
  label(8,15,s.cruise?'GS 467  TAS 494':'GS  0  TAS  ---',12,white,'left')
  label(8,33,s.cruise?'250° / 27':'250° / 08',13,green,'left')
  if(!arc)label(192,15,mode,13,cyan)
  label(376,15,s.cruise?s.cruise.legs[1][2]:mode==='LS'?'ILS 25C':mode==='VOR'?'FFM':'EDDF  25C',13,green,'right')
  label(376,33,s.range+' NM',13,cyan,'right')
  if(WX||TERR)label(8,56,WX?'WX':'TERR',12,cyan,'left')
  if(TRAF)label(8,75,'TRAF',11,cyan,'left')
  for(const [i,side] of [-1,1].entries()){
    const key='VOR'+(i+1)
    if(!s.layers[key])continue
    const [u,v,id]=aids[i]
    const bearing=Math.atan2(u,v)+(mode==='PLAN'?heading*rad:0)
    const a=side<0?8:376,align=side<0?'left':'right'
    box(side<0?3:307,bottom-41,74,40,black)
    label(a,bottom-30,key+' '+id,11,white,align)
    label(a,bottom-14,Math.hypot(u,v).toFixed(1)+' NM',12,green,align)
    c.save()
    c.translate(x,y)
    c.rotate(bearing)
    line(white,1.6,-5,-r+23,0,-r+15,5,-r+23)
    if(i)line(white,1.5,-5,-r+28,0,-r+20,5,-r+28)
    c.restore()
  }
  c.restore()
  if(VV)profile(p,s)
}

// One schematic for both displays. All crops follow the same painted
// centreline from our stand, through the taxiway to the runway.
export function airportPlan(p,x,y,scale,focusX=0,focusY=0,angle=.35){
  const {c,label,line,box}=p
  c.save()
  c.translate(x,y)
  c.scale(scale,scale)
  c.rotate(angle)
  c.translate(-focusX,-focusY)
  for(const sign of [-1,1]){
    const y=sign*155
    box(-310,y-14,620,28,'#465368',pale)
    if(sign<0){
      for(const pos of [-284,284]){
        box(pos-23,y-13,46,26,'#2d3747')
        label(pos,y+1,pos<0?'07C':'25C',14)
      }
    }
    c.setLineDash([9,7]);line(white,1.4,-310,y,310,y);c.setLineDash([])
    for(let i=0;i<2;i++)line(yellow,1.9,-310,y-sign*(28+i*17),310,y-sign*(28+i*17))
    for(let i=-5;i<=5;i++){
      const x=i*58
      line(yellow,1.8,x+sign*17,y,x,y-sign*28,x,y-sign*50,x-10,y-sign*63)
      label(x+12,y-sign*36,(sign<0?'N':'S')+(i+6),9,yellow)
    }
    line(yellow,1.6,-300,y-sign*63,300,y-sign*63)
  }
  for(let i=-2;i<=2;i++){
    const x=i*108-39
    line(yellow,1.7,x+54,-90,x+54,92)
    const offset=i*6
    box(x-12,-54+offset,24,108,'#99a9b9',white)
    box(x-27,-17+offset,54,34,'#627b96',pale)
    label(x,offset,String.fromCharCode(67+i),13)
    for(let j=-2;j<=2;j++){
      const y=j*20+offset
      for(const d of [-1,1]){
        line(pale,3,x+d*12,y,x+d*24,y,x+d*31,y+5)
        box(x+d*30-3,y+2,6,6,pale)
        line('#beaa6f',1,x+d*36,y+5,x+d*54,y+5)
      }
    }
    box(x+45,75,18,11,black)
    label(x+54,81,'L'+(i+5),9,yellow)
  }
  line(cyan,3,0,0,15,0,15,-92,131,-92,135,-110,135,-127,118,-155)
  p.shape(cyan,116,-155,126,-149,119,-145)
  if(scale>1.3){
    box(75,-144,36,14,'#323744')
    label(93,-137,'25C',10)
  }
  c.restore()
  const px=x-scale*(focusX*Math.cos(angle)-focusY*Math.sin(angle))
  const py=y-scale*(focusX*Math.sin(angle)+focusY*Math.cos(angle))
  aircraft(p,px,py,clamp(scale*.91,.72,1.3))
}

const charts={
  MAP:[1,0,0,'PPOS','0.5 NM'],ARPT:[.53,0,0,'AIRPORT','1 NM'],
  RWY:[1.78,128,-124,'RUNWAY  25C','0.3 NM'],TWY:[1.53,73,-70,'TAXIWAY','0.3 NM'],
  STAND:[2.64,6,-5,'STAND  C','0.2 NM']
}
export function airport(p,s){
  const {c,label,box,clip}=p
  const [scale,dx,dy,title,range]=charts[s.airport]||charts.MAP
  clip(0,37,384,377)
  box(0,37,384,377,'#161f2a')
  airportPlan(p,185,221,scale,dx,dy)
  c.restore()
  box(0,0,384,38,black)
  label(10,20,'EDDF',17,green,'left')
  label(374,20,'FRANKFURT',14,white,'right')
  label(9,438,title,14,green,'left')
  label(375,438,range,13,cyan,'right')
  for(const [i,name] of airportTabs.entries()){
    const active=name===s.airport
    box(4+i*63,457,60,27,active?slate:panel,active?cyan:pale,1)
    label(34+i*63,471,name,12,cyan)
  }
}

export function standby(p,s){
  const {label,box,line}=p
  horizon(p,80,74,68)
  const alt=s.cruise?s.alt:altitude(s)
  for(const [x,t] of [[21,s.cruise?s.spd:'030'],[138,alt<0?String(alt):pad(alt,4)]]){
    box(x-20,65,40,18,black,yellow)
    label(x,75,t,13,green,'center',36)
  }
  for(const dir of [-1,1])for(let i=-3;i<=3;i++){
    if(i)line(white,1.3,80+dir*56,74+i*14,80+dir*63,74+i*14)
  }
  label(80,151,s.cruise?'STD':s.qnh,13,cyan)
}
export function ddr(p){
  p.label(80,13,'HDG  '+heading+'°',14,green)
  p.arc(80,93,61,0,360,white)
  for(let i=0;i<72;i++){
    const a=i*5
    p.tick(80,93,61,a,i%2?4:8,white,1.3)
    if(i%6===0)p.label(80+43*Math.sin(a*rad),93-43*Math.cos(a*rad),pad((heading/10+i/2)%36),10)
  }
  aircraft(p,80,93,.83)
}
