import {vector,route,boston,munich,geography,clamp,telemetry} from './globe.js'

const labels={
  en:['Munich','North Atlantic','Altitude','Ground speed','Time left','Outside air','Flight map','Zoom in','Zoom out','Follow aircraft','Whole route'],
  de:['München','Nordatlantik','Flughöhe','Tempo','Restzeit','Außenluft','Flugkarte','Vergrößern','Verkleinern','Flugzeug folgen','Gesamte Route'],
  fr:['Munich','Atlantique nord','Altitude','Vitesse sol','Temps restant','Extérieur','Carte du vol','Zoom avant','Zoom arrière','Suivre l’avion','Trajet complet'],
  it:['Monaco','Atlantico nord','Altitudine','Velocità','Tempo residuo','Esterno','Mappa di volo','Ingrandisci','Riduci','Segui l’aereo','Intero volo'],
  es:['Múnich','Atlántico norte','Altitud','Velocidad','Falta','Exterior','Mapa del vuelo','Acercar','Alejar','Seguir avión','Ruta completa']
}
export const words=lang=>labels[lang]||labels.en
const translated={
  de:{Lisbon:'Lissabon',Rome:'Rom',Vienna:'Wien',Brussels:'Brüssel',Copenhagen:'Kopenhagen',Milan:'Mailand'},
  es:{Lisbon:'Lisboa',Rome:'Roma',Vienna:'Viena',Brussels:'Bruselas',Copenhagen:'Copenhague',Milan:'Milán',London:'Londres',Stockholm:'Estocolmo',Berlin:'Berlín',Paris:'París',Dublin:'Dublín',Edinburgh:'Edimburgo'},
  it:{Lisbon:'Lisbona',Rome:'Roma',London:'Londra',Brussels:'Bruxelles',Copenhagen:'Copenaghen',Milan:'Milano',Berlin:'Berlino',Paris:'Parigi',Dublin:'Dublino',Edinburgh:'Edimburgo',Stockholm:'Stoccolma'},
  fr:{Lisbon:'Lisbonne',Vienna:'Vienne',London:'Londres',Brussels:'Bruxelles',Copenhagen:'Copenhague',Barcelona:'Barcelone',Edinburgh:'Édimbourg',Frankfurt:'Francfort'}
}
const points=[
  [-21.95,64.14,'Reykjavík'],[-53.8,47.55,'St. John’s'],[-73.6,45.5,'Montréal'],
  [-9.13,38.72,'Lisbon'],[2.35,48.86,'Paris'],[-.128,51.5,'London'],
  [-63.5,44.6,'Halifax'],[10.75,59.9,'Oslo'],[-6.26,53.35,'Dublin'],
  [-3.19,55.95,'Edinburgh'],[-74,40.71,'New York'],[-3.7,40.42,'Madrid'],
  [4.9,52.37,'Amsterdam'],[8.68,50.11,'Frankfurt'],[13.4,52.52,'Berlin'],
  [-8.47,51.9,'Cork'],[-2.24,53.48,'Manchester'],[-4.25,55.86,'Glasgow'],
  [4.35,50.85,'Brussels'],[12.57,55.68,'Copenhagen'],[18.07,59.33,'Stockholm'],
  [8.54,47.38,'Zürich'],[12.49,41.9,'Rome'],[16.37,48.2,'Vienna'],[-9.05,53.27,'Galway'],
  [10,53.55,'Hamburg'],[2.17,41.39,'Barcelona'],[9.19,45.46,'Milan'],[-1.9,52.48,'Birmingham'],
  [-5.93,54.6,'Belfast'],[-4.48,48.39,'Brest'],[-1.55,47.22,'Nantes'],[6.96,50.94,'Köln'],
  [-71.006,42.364], [11.786,48.354],[-79.38,43.65],[-75.69,45.42],[-75.17,39.95],
  [-77.04,38.91],[-87.63,41.88],[-71.21,46.81],[-66.64,45.96],[-68.77,44.8],
  [-70.26,43.66],[-64.78,46.09],[-63.13,46.24],[-72.68,41.76],[-71.41,41.82],
  [21.01,52.23],[14.43,50.08],[7.1,50.74],[9.18,48.77],[7.75,48.58],[4.83,45.76],
  [1.44,43.6],[-.58,44.84],[-8.61,41.15],[5.37,43.30],[.12,52.21],[-2.59,51.45],
  [-3.18,51.48],[-2.98,53.41],[-1.55,53.8],[-1.61,54.97],[-8.63,52.66],
  [-9.3,38.78],[24.94,60.17],[30.31,59.93],[37.62,55.75],[28.98,41.01]
]
const cities=points.map(([lon,lat,name])=>[vector(lon,lat),name])
let seed=938
const rand=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)
// Illustrative clusters, clipped to real coastlines. Keep all randomness
// in geographic coordinates so the points never shimmer when panning.
const lamps=[]
for(const [lon,lat] of points){
  const n=lon<-50&&lon>-70||lat>60?12:54
  const tilt=rand()*Math.PI
  for(let i=0;i<n;i++){
    const d=rand()**2*1.6,a=rand()*Math.PI*2,u=d*Math.cos(a),v=d*Math.sin(a)*.5
    lamps.push(vector(lon+u*Math.cos(tilt)-v*Math.sin(tilt),lat+(v*Math.cos(tilt)+u*Math.sin(tilt))*.68))
  }
}
const stars=Array.from({length:750},()=>[rand(),rand(),rand()**4+.2])
const paths=Array.from({length:151},(_,i)=>route(i/150))
const gold='#ffc854'
let aircraft
const outline=()=>aircraft??=new Path2D('M26 0 Q25 2.8 19 3 L8 3 L3 11 L5 11 L5 14 L1 14 L-2 19 L0 19 L0 21 L-4 21 L-7 26 L-10 26 L-5 3 L-17 2 L-23 10 L-25 10 L-23 0 L-25 -10 L-23 -10 L-17 -2 L-5 -3 L-10 -26 L-7 -26 L-4 -21 L0 -21 L0 -19 L-2 -19 L1 -14 L5 -14 L5 -11 L3 -11 L8 -3 L19 -3 Q25 -2.8 26 0Z')
function dot(c,x,y,r,color){
  c.beginPath();c.arc(x,y,r,0,Math.PI*2);c.fillStyle=color;c.fill()
}
function halo(c,x,y,r,color){
  const f=c.createRadialGradient(x,y,0,x,y,r)
  f.addColorStop(0,color);f.addColorStop(1,'transparent')
  c.fillStyle=f;c.fillRect(x-r,y-r,2*r,2*r)
}
export function terrain(c,g,w,h){
  const {x,y,r,project}=g
  c.fillStyle='#030d20';c.fillRect(0,0,w,h)
  c.fillStyle='#e7f5ff99'
  for(const [u,v,d] of stars)c.fillRect(u*w,v*h,d,d)
  const {land,grid,coast}=geography(c,g)
  const f=c.createRadialGradient(x,y,0,x,y,r+32)
  const edge=r/(r+32)
  for(const [p,color] of [[0,'#061b36'],[.76,'#09284a'],[.94,'#0f416b'],[.993,'#2273a8'],[.999,'#a8eeff']])f.addColorStop(p*edge,color)
  f.addColorStop(edge,'#66c9ff')
  f.addColorStop(edge+(1-edge)*.15,'#2083db69')
  f.addColorStop(1,'#1560c000')
  c.fillStyle=f;c.fillRect(0,0,w,h)
  c.save()
  c.beginPath();c.arc(x,y,r,0,Math.PI*2);c.clip()
  const t=c.createLinearGradient(0,0,w,h)
  t.addColorStop(0,'#336581');t.addColorStop(.6,'#19495d');t.addColorStop(1,'#326b76')
  c.fillStyle=t;c.fill(land,'evenodd')
  c.strokeStyle='#7cc5d577';c.lineWidth=.85;c.stroke(coast)
  c.strokeStyle='#93c4e12b';c.lineWidth=.65;c.stroke(grid)
  c.save();c.clip(land,'evenodd')
  for(const [p] of cities){
    const [u,v,z]=project(p)
    if(z>0&&u>=-50&&u<=w+50&&v>=-50&&v<h+50)halo(c,u,v,clamp(r*.032,6,45),'#fbb96255')
  }
  const size=clamp(r/900,.55,1.3)
  for(let i=0;i<lamps.length;i++){
    const [u,v,z]=project(lamps[i])
    if(z<=0||u<0||u>w||v<0||v>h)continue
    c.fillStyle=i%4?'#ffe3a49c':'#ffc060'
    c.fillRect(u,v,size,size)
  }
  c.restore()
  const haze=c.createRadialGradient(x,y,r*.92,x,y,r)
  haze.addColorStop(0,'#459aff00');haze.addColorStop(.9,'#73bcff32');haze.addColorStop(1,'#b7f2ffea')
  c.fillStyle=haze;c.fillRect(0,0,w,h)
  c.restore()
}
const fonts='-apple-system,BlinkMacSystemFont,"Helvetica Neue",Arial,sans-serif'
function type(c,txt,x,y,size,color='#fff',weight=500,halo=true){
  c.font=weight+' '+size+'px '+fonts
  c.textAlign='center';c.textBaseline='middle'
  if(halo){c.lineJoin='round';c.lineWidth=3;c.strokeStyle='#06172daf';c.strokeText(txt,x,y)}
  c.fillStyle=color;c.fillText(txt,x,y)
}

export function chart(c,g,w,h,flight,l,compact,language){
  const {project}=g,{progress}=flight
  const a=project(route(progress)),nose=project(route(progress+.0001))
  const s=clamp(w/810,.61,1.12)*clamp(g.r/w*2,.64,1)
  const blocked=[[0,0,compact?41:64,compact?41:64],[w-(compact?38:56),0,w,h]]
  const box=(x,y,b,d)=>[x-b/2-3,y-d/2-3,x+b/2+3,y+d/2+3]
  const fits=b=>b[0]>2&&b[2]<w-2&&b[1]>1&&b[3]<h-1&&
    blocked.every(p=>p[0]>=b[2]||p[2]<=b[0]||p[1]>=b[3]||p[3]<=b[1])
  function drawRoute(done){
    c.beginPath()
    let started=false
    const path=pt=>{
      const [x,y,z]=project(pt)
      if(z>0){
        if(started)c.lineTo(x,y)
        else c.moveTo(x,y)
      }
      started=z>0
    }
    if(!done)path(route(progress))
    for(let i=0;i<paths.length;i++)if((i/150<=progress)===done)path(paths[i])
    if(done)path(route(progress))
    c.lineCap='round'
    c.strokeStyle='#00102877';c.lineWidth=5*s;c.stroke()
    if(!done)c.setLineDash([4*s,6*s])
    c.strokeStyle=done?gold:'#dcf5ff';c.lineWidth=(done?3.15:2.4)*s;c.stroke();c.setLineDash([])
  }
  drawRoute(false);drawRoute(true)
  for(const p of paths.filter((_,i)=>!(i%4))){
    const [x,y,z]=project(p)
    if(z>0)blocked.push(box(x,y,8,7))
  }
  if(a[2]>0)blocked.push(box(a[0],a[1],49*s,51*s))
  for(const [p,label] of [[boston,'Boston'],[munich,l[0]]]){
    const [x,y,z]=project(p)
    if(z<=0||x<0||x>w||y<0||y>h)continue
    dot(c,x,y,8*s,'#041b30');dot(c,x,y,5.7*s,gold);dot(c,x,y,2.7*s,'#15243a')
    const font=Math.max(12,18*s)
    c.font='700 '+font+'px '+fonts
    const b=c.measureText(label).width
    const u=clamp(x,b/2+8,w-(compact?44:62)-b/2)
    for(const dy of [25,-25,44,-44,67,-67]){
      const v=y+dy*s,k=box(u,v,b,font)
      if(!fits(k))continue
      type(c,label,u,v,font,'#ffffff',700);blocked.push(k)
      break
    }
  }
  if(a[2]>0){
    c.save();c.translate(a[0],a[1]);c.rotate(Math.atan2(nose[1]-a[1],nose[0]-a[0]))
    c.scale(s*.87,s*.87)
    c.lineWidth=3;c.strokeStyle='#031429a0';c.stroke(outline());c.fillStyle='#fff';c.fill(aircraft);c.restore()
    const y=a[1]-28*s-(compact?12:15),k=box(a[0],y,compact?38:52,compact?10:13)
    if(fits(k)){type(c,'LH 425',a[0],y,compact?10:13,'#fff',700);blocked.push(k)}
  }
  if(!compact&&g.r>w*.5){
    const [x,y,z]=project(vector(-35,36))
    const k=box(x,y,194,13)
    if(z>0&&fits(k)){
      type(c,l[1].toUpperCase().split('').join(' '),x,y,11,'#84bad9',600,false)
      blocked.push(k)
    }
  }
  for(const [p,name] of cities){
    const label=translated[language]?.[name]||name
    if(!label)continue
    const [x,y,z]=project(p)
    if(z<.13||x<0||x>w||y<0||y>h)continue
    const size=compact?10:12.5
    c.font='500 '+size+'px '+fonts
    const b=c.measureText(label).width
    for(const sign of [1,-1]){
      const u=x+sign*(b/2+7),k=box(u,y,b+9,size+3)
      if(!fits(k))continue
      dot(c,x,y,compact?1.5:2,'#b5deff')
      type(c,label,u,y,size,'#c7e2f5');blocked.push(k)
      break
    }
  }
  return [a[0],a[1],a[2]>0&&a[1]<h&&a[1]>0&&a[0]>0&&a[0]<w?s:0]
}

export function legend(c,w,h,top,flight,l,locale,compact){
  const {remaining,utc}=flight
  const minutes=Math.ceil(remaining/60)
  const readable=s=>String(s).padStart(2,'0')
  const clock=readable(Math.floor(utc/3600))+':'+readable(Math.floor(utc/60)%60)
  const {altitude,speed,temperature}=telemetry(remaining)
  const landed={en:'Arrived',de:'Gelandet',fr:'Arrivé',it:'Arrivato',es:'Llegada'}
  const duration=!minutes?landed[locale]:(minutes>=60?Math.floor(minutes/60)+' h ':'')+readable(minutes%60)+' min'
  const values=[altitude.toLocaleString(locale)+' ft',speed+' km/h',duration,String(temperature).replace('-','−')+' °C']
  c.fillStyle='#07172e';c.fillRect(0,top,w,h-top)
  c.fillStyle='#93c5f022';c.fillRect(0,top,w,.8)
  const count=compact?4:5
  for(let i=0;i<count;i++){
    const u=(i+.5)*w/count
    type(c,i===4?'UTC':l[2+i],u,top+(h-top)*.3,compact?9.5:12,'#a4bfd8',500,false)
    type(c,i===4?clock:values[i],u,top+(h-top)*.69,compact?12:17,i===2?gold:'#f3f8ff',600,false)
  }
  const x=compact?20:30,y=compact?26:37
  c.save();c.translate(x,y)
  dot(c,0,-5,18,'#06172eac')
  type(c,'N',0,-14,10,'#b6d6f1',600,false)
  for(const dir of [1,-1]){
    c.beginPath();c.moveTo(0,-8);c.lineTo(5*dir,7);c.lineTo(0,4)
    c.fillStyle=dir>0?'#84b8df':'#f3f8ff';c.fill()
  }
  c.restore()
}
