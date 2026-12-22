import * as T from 'three'
import {bagTabs,airportTabs,ndRows} from './systems.js'

// Match the millimetre work planes in src/cockpit.py. A control's pivot,
// lamp, hit target and camera all share the aircraft's own coordinates.
export const radians=Math.PI/180
export function panel(x,y,z,theta,yaw=0){
  const c=Math.cos(theta*radians),s=Math.sin(theta*radians)
  const a=Math.sin(yaw*radians),b=Math.cos(yaw*radians)
  const u=new T.Vector3(a,b,0),v=new T.Vector3(-b*s,a*s,c),w=new T.Vector3(b*c,-a*c,s)
  const matrix=new T.Matrix4().makeBasis(u,v,w).setPosition(x*.001,y*.001,z*.001)
  const at=(i=0,j=0,k=0)=>new T.Vector3(i*.001,j*.001,k*.001).applyMatrix4(matrix)
  return Object.assign(at,{matrix,u,v,w})
}

export const overhead=panel(3188,0,7490,-74),pedestal=panel(3071,0,6305,90)
export const main=panel(2434,0,6540,10),lower=panel(2614,0,6348,70)
export const glare=panel(2480,0,6775,5)
// Work plane, centre and dimensions of each recessed digital strip (mm).
export const readoutFaces=[
  [glare,-144,15.8,6.03,38,16],[glare,-68,15.8,6.03,40,16],
  [glare,65,15.8,6.03,50,16],[glare,140,15.8,6.03,50,16],
  [glare,-367,18,4.8,49,17],[glare,367,18,4.8,49,17],
  [pedestal,0,-304,6.72,63,18]
]
export const EFB=[-1,1].map(side=>panel(2582,1004*side,6511,13,42*side))
export const controls=[]
function control(id,view,kind,p,x,y,z,size,other={}){
  const item={id,view,kind,p,x,y,z,size,at:p(x,y,z),...other}
  controls.push(item)
  return item
}
function bank(view,x,y,w,h,rows){
  const step=(h-17)/rows.length
  rows.forEach((cols,j)=>{
    if(!cols)return
    const pitch=(w-24)/cols.length
    cols.forEach((v,i)=>{
      if(!v)return
      const kind=v.startsWith('#')?'toggle':v.startsWith('@')?'dial':'key'
      const id=v.replace(/^[#@]/,'')
      const a=x+(i-(cols.length-1)/2)*pitch,b=y+h/2-18-step*(j+.5)
      const off=kind==='toggle'?5:kind==='dial'?3:4
      control(id,view,kind,overhead,a,b-off,kind==='toggle'?22:kind==='dial'?19:6.25,24,
        {reverse:i%2===1,led:kind==='key',height:Math.min(19,step*.47)})
    })
  })
}
bank('electric',0,-224,419,190,[
  ['bat1','bat2','apuBat',null,null,'bat3','bat4'],
  ['gen1','gen2','apuGen1','apuGen2','gen3','gen4'],
  [null,null,'ext1','ext2','ext3','ext4',null,null],null
])
bank('fuel',0,-26,419,204,[null,['main1',null,'main2',null,'main3',null,'main4',null],null,null])
bank('apu',-329,101,209,205,[['apu','start',null],null,null])
bank('air',0,-403,419,166,[
  ['pack1','air1','air2',null,'air3','air4','pack2'],
  [null,null,null,'bleed',null,null,null],null
])
bank('lights',0,-555,419,137,[
  ['#strobe','#beacon',null,'#nav','#turn','#taxi','#nose'],
  ['#landing','#landingR','@domeLevel','#belts',null,null]
])
bank('interior',329,-524,209,199,[
  ['@brightness','@glare','@flood'],['#storm','#dome','#lampTest'],['@wiper','#washer','@consoleLevel']
])
control('mode','ignition','dial',overhead,128,345,29,41)
for(let i=0;i<4;i++){
  const n=i+1
  control('eng'+n,'engines','lever',pedestal,(i-1.5)*50,4,48.75,39)
  // The number on the lever and the top of the grip can be quite far
  // apart in projection. Both belong to the same drag target.
  const x=(i-1.5)*41
  control('thrust'+n,'thrust','thrust',pedestal,x,193.7,153,40,
    {label:{p:pedestal,at:pedestal(x,136.55,111.4),size:31}})
  control(['spd','hdg','alt','vs'][i],'fcu','dial',glare,[-144,-68,65,140][i],-17,23,36)
}
control('fd','fcu','key',glare,0,14,6,21,{led:true,height:16})
control('autoThrust','fcu','key',glare,0,-41,6,21,{led:true,height:16})
control('qnh','efis','dial',glare,-367,-16,18,30)
control('ndMode','efis','dial',glare,-298,-27,20,30)
control('range','efis','dial',glare,-222,-27,20,30)
for(const [row,keys] of ndRows.entries())for(const [i,name] of keys.entries())
  control('nd:'+name,'efis','key',glare,-320+i*30,48-49*row,6,21,{led:true,strip:true,height:10})
for(const [i,name] of ['LS','VV'].entries())
  control('nd:'+name,'efis','key',glare,-379+i*24,-44,6,17,{height:12})
for(const [i,id] of ['bagPage','bagLight','contrast'].entries())
  control(id,'ois','dial',EFB[0],i*55-110,103,13,22,{offset:i*23})
// Display taps use the exact texture rectangles on the tilted glass.
for(const [i,id] of bagTabs.entries())control('bag:'+id,'ois','tab',EFB[0],
  (i*89+44-222)*277/444,-19+(150-53)*187/300,5.18,88*277/444,{height:24*187/300})
for(const [i,id] of airportTabs.entries())control('map:'+id,'airport','tab',main,
  405+(34+i*63-192)*191/384,(246-471)*245/492,3.18,60*191/384,{height:27*245/492})
control('park','brake','lever',pedestal,-266,-424,26,52)
control('flaps','brake','lever',pedestal,165,-257,88,48)
control('spoilers','brake','lever',pedestal,-165,-257,80,48)
for(const [i,row] of [['ENG','BLEED','PRESS','ELEC','HYD'],['APU','COND','DOOR','F/CTL','WHEEL','ALL']].entries()){
  row.forEach((name,j)=>{
    control(name==='ALL'?'nextPage':'sd:'+name,'ecam','key',pedestal,(j-2.5)*31,-117-i*31,6,24)
  })
}
control('nextPage','system','screen',lower,0,0,3.18,193,{height:247})
for(let i=0;i<3;i++){
  control('radio:swap'+(i+1),'radio','key',pedestal,-308,-4-26*i,6,20)
  control('radio:select'+(i+1),'radio','key',pedestal,-126,-4-26*i,6,20)
}
for(const [i,key] of ['1','2','3','4','5','6','7','8','9','clear','0','erase'].entries()){
  control('radio:'+key,'radio','key',pedestal,-217+(i%3-1)*21,-86-Math.floor(i/3)*20,6.3,17)
}
export const byID=new Map(controls.slice().reverse().map(c=>[c.id,c]))
for(const c of controls)if(c.label)c.label.rest=c.label.at.clone()
export function controlValue(s,id){
  const n=+id.slice(-1)-1
  if(/^eng[1-4]$/.test(id))return s.engines[n].master
  if(/^thrust[1-4]$/.test(id))return s.engines[n].thrust
  if(id==='apu')return s.apu.master
  if(id==='start')return s.apu.available||s.apu.start
  if(id==='mode')return s.mode==='IGN'
  if(id==='nextPage')return s.page
  if(id.startsWith('nd:'))return s.layers[id.slice(3)]
  if(id.startsWith('bag:'))return bagTabs[s.bagPage]===id.slice(4)
  if(id.startsWith('map:'))return s.airport===id.slice(4)
  if(id.startsWith('sd:'))return s.page===id.slice(3)
  const bank={bat:'batteries',ext:'ground',pack:'packs',apuGen:'apuGenerators'}[id.slice(0,-1)]||id.slice(0,-1)
  if(Array.isArray(s[bank]))return s[bank][n]
  return s[id]
}
