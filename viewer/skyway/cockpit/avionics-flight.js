import {black,white,green,cyan,yellow,red,magenta,slate,pale,panel,rad,clamp,pad,flapLabels,heading,selected,altitude} from './avionics-paint.js'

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
  const alt=altitude(s)
  box(6,89,44,189,slate)
  line(white,1.5,6,89,50,89,50,278,6,278)
  clip(7,90,44,186)
  for(let i=0;i<6;i++){
    const y=184-i*18
    line(white,1.8,43,y,50,y)
    if(i%2===1)label(38,y,30+i*10,13,white,'right')
  }
  c.restore()
  for(let i=0;i<6;i++)box(50,189+15*i,4,8,red)
  line(yellow,2.4,1,184,57,184)
  shape(yellow,45,184,59,179,59,189)
  label(32,78,pad(s.spd,3),15,cyan)
  label(8,299,'V1 149',11,cyan,'left')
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
  label(296,299,'QNH',12)
  label(337,299,s.qnh,14,cyan)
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
  label(242,389,'T.O  THS',13)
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
  if(s.fd){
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
  label(167,275,'0',18,green)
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
function waypoint(p,x,y,name,color=green){
  p.line(color,1.5,x,y-5,x+5,y,x,y+5,x-5,y,x,y-5)
  p.box(x+7,y-14,name.length*6.7+2,13,black)
  p.label(x+8,y-7,name,11,color,'left')
}
function compass(p,s){
  const {c,label,arc,line,shape,tick}=p
  const r=247,x=192,y=320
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

export function nd(p,s){
  const {c,label,arc,line,clip}=p
  const span=s.range||40,scale=247/span
  clip(0,0,384,362)
  label(8,15,'GS  0  TAS  ---',12,white,'left')
  label(8,33,'250° / 08',13,green,'left')
  label(376,15,'EDDF  25C',13,green,'right')
  label(376,33,span+' NM',13,cyan,'right')
  compass(p,s)
  c.setLineDash([6,5])
  for(let i=1;i<=3;i++)arc(192,320,247*i/4,-78,78,white,1.1)
  c.setLineDash([])
  for(let i=1;i<=3;i++){
    const r=247*i/4
    label(192-.74*r,313-.74*r,Number((span*i/4).toFixed(1)),11,cyan)
  }
  const marks=[]
  function mark(x,y,name,color){
    if(marks.some(([u,v])=>Math.abs(u-x)<51&&Math.abs(v-y)<21))return
    marks.push([x,y])
    waypoint(p,x,y,name,color)
  }
  const a=selected(s)
  if(Math.abs(a)<=50){
    c.setLineDash([10,7])
    line(cyan,1.2,192,320,192+246*Math.sin(a*rad),320-246*Math.cos(a*rad))
    c.setLineDash([])
  }
  c.save()
  c.beginPath()
  c.arc(192,320,246,0,Math.PI*2)
  c.clip()
  for(let i=1;i<course.length;i++){
    const [u,v]=course[i-1],[x,y]=course[i]
    if(v>span)break
    line(green,2.2,192+u*scale,320-v*scale,192+x*scale,320-y*scale)
  }
  let last=320
  for(const [x,y,t] of course){
    const sx=192+x*scale,sy=320-y*scale
    if(Math.hypot(x,y)*scale>232||last-sy<28)continue
    mark(sx,sy,t,green)
    last=sy
  }
  for(const [x,y,t] of aids)if(Math.hypot(x,y)*scale<216&&y*scale>62&&Math.abs(x*scale)<142)
    mark(192+x*scale,320-y*scale,t,magenta)
  c.restore()
  aircraft(p,192,320)
  c.restore()
  profile(p,s)
}

export function airport(p){
  const {c,label,line,box,clip}=p
  clip(0,0,384,413)
  box(0,0,384,415,'#161f2a')
  c.translate(185,221)
  c.rotate(.35)
  for(const sign of [-1,1]){
    const y=sign*155
    box(-310,y-14,620,28,'#465368',pale)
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
  c.restore()
  aircraft(p,185,221,.91)
  box(0,0,384,38,black)
  label(10,20,'EDDF',17,green,'left')
  label(374,20,'FRANKFURT',14,white,'right')
  label(9,438,'PPOS',14,green,'left')
  label(375,438,'0.5 NM',13,cyan,'right')
  for(const [i,name] of ['MAP','ARPT','RWY','TWY','STAND','EXIT'].entries()){
    box(4+i*63,457,60,27,i?panel:slate,pale,1)
    label(34+i*63,471,name,12,cyan)
  }
}

export function standby(p,s){
  const {label,box,line}=p
  horizon(p,80,74,68)
  const alt=altitude(s)
  for(const [x,t] of [[21,'030'],[138,alt<0?String(alt):pad(alt,4)]]){
    box(x-20,65,40,18,black,yellow)
    label(x,75,t,13,green,'center',36)
  }
  for(const dir of [-1,1])for(let i=-3;i<=3;i++){
    if(i)line(white,1.3,80+dir*56,74+i*14,80+dir*63,74+i*14)
  }
  label(80,151,s.qnh,13,cyan)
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
