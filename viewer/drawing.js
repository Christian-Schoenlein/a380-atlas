// Stage coordinates use the actual unscaled aircraft in metres. Only the
// three separated decks and barrel samples have an additional display offset.
const $=q=>document.getElementById(q)
const stage=$('sheet'),ctx=stage.getContext('2d',{alpha:true}),divider=$('divider')
const {dims,plates,outlines,seats}=book
const options=(key)=>Array.from(document.querySelectorAll('button[data-'+key+']'))
const geometry={
 Scan:{title:'Transverse scan',cx:0,cy:5.76,w:12,h:12,x:'Y',y:'Z'},
 Profile:{title:'Side elevation',cx:36.4,cy:12.05,w:75.5,h:27.2,x:'X',y:'Z'},
 Front:{title:'Front elevation',cx:0,cy:12.05,w:82,h:27.2,x:'Y',y:'Z'},
 Plan:{title:'Plan view',cx:36.4,cy:0,w:75,h:81,x:'X',y:'Y'},
 Decks:{title:'Passenger decks and cargo holds',cx:29,cy:0,w:61,h:36,x:'X',y:'Y'},
 Stations:{title:'Transverse sections',cx:0,cy:6.53,w:34.2,h:11.7,x:'Y',y:'Z'}
}
const decks=[['Upper',12,'Upper deck'],['Main',0,'Main deck'],['Lower',-12,'Cargo holds']]
const stations=[['A',-12.602,12.450,'First and Premium Economy'],['B',0,24.064,'Business and Economy'],['C',12.602,49.605,'Rear Economy cabins']]
const seatsById=new Map(seats.map(s=>[s[0],s]))
const clamp=(a,b,c)=>Math.min(c,Math.max(a,b))
const feet=1/.3048
const colors={model:'#eff6ff',cad:'#9eeaff',ink:'#0a2033',accent:'#ffd162',dim:'#c4ddee'}
const mono='"SFMono-Regular",Menlo,Consolas,monospace'
let units='m',plane='Profile',mode='split',section='Profile',ratio=.536
let cx=0,cy=0,scale=1,W=0,H=0,dpr=1,narrow=false,initial=0
let focus=null,inspecting=false,measure=[],hover=null,seat=null,override=''
let pending=false,dividerTouch=null,one=null,two=null,tap=null
const pointers=new Map(),loaded=new Map(),cache=new Map()
const src=k=>plates[k].sameAs||k
const face=()=>plane==='Profile'?section:plane
const exterior=()=>plane in outlines
const visible=()=>plane==='Decks'?decks.map(d=>d[0]):exterior()&&mode==='lines'?[]:[src(face())]
const split=()=>mode==='split'&&exterior()
const toScreen=([x,y])=>[W/2+(x-cx)*scale,H/2-(y-cy)*scale]
const toWorld=([x,y])=>[cx+(x-W/2)/scale,cy-(y-H/2)/scale]
const tuple=e=>{const b=stage.getBoundingClientRect();return [e.clientX-b.left,e.clientY-b.top]}
const dist=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1])
const mid=(a,b)=>[(a[0]+b[0])/2,(a[1]+b[1])/2]
const quantity=x=>x*(units==='m'?1:feet)
const format=(x,n=2)=>Number(quantity(x).toFixed(n)).toFixed(n)+' '+units
const caption=()=>plane==='Profile'?({Profile:'Side elevation',Section:'Passenger cabins',Systems:'Wings and systems'})[section]:geometry[plane].title
const partAt=([x,y])=>plane==='Decks'?decks[y>6?0:y< -6?2:1]:plane==='Stations'?stations[x< -6.301?0:x>6.301?2:1]:null
const nice=q=>{const s=10**Math.floor(Math.log10(q));return ([1,2,5,10].find(d=>d*s>=q)||10)*s}
const hide=(id,test)=>$(id).hidden=!!test
function setButton(key,value){
 for(const b of options(key))b.setAttribute('aria-pressed',String(b.dataset[key]===value))
}
function whenDrawn(){
 if(pending)return
 pending=true
 requestAnimationFrame(()=>{pending=false;draw()})
}
function imageFor(name){
 const key=src(name)
 if(loaded.has(key))return loaded.get(key)
 const bank=plates[key].tiles.map(t=>{
   const im=new Image()
   im.decoding='async'
   im.onload=whenDrawn
   im.onerror=()=>{override='The drawing image could not be decoded.';refresh()}
   im.src='data:image/webp;base64,'+t.image
   return {im,t}
 })
 loaded.set(key,bank)
 return bank
}
function refresh(){
 scanner.enabled(plane==='Scan')
 hide('sliceSeat',plane!=='Decks'||!seat)
 if(plane!=='Scan')stage.style.cursor=''
 const isCAD=exterior(),side=plane==='Profile',variable=split()
 hide('modes',!isCAD);hide('cuts',!side||mode==='lines')
 hide('rowPick',plane!=='Decks');hide('seat',plane!=='Decks');hide('frames',plane!=='Stations')
 hide('sourceKey',!isCAD);hide('modelChip',mode==='lines');hide('cadChip',mode==='model')
 $('sourceKey').classList.toggle('split',variable)
 $('modelChip').textContent=side?{Profile:'Model',Section:'Cabins',Systems:'Systems'}[section]:'Model'
 hide('divider',!variable)
 divider.style.pointerEvents=inspecting?'none':'auto'
 divider.setAttribute('aria-valuenow',String(Math.round(ratio*100)))
 divider.style.left=ratio*100+'%'
 setButton('sheet',plane);setButton('mode',mode);setButton('view',section)
 setButton('focus',focus||'all');setButton('zoom',seat?seat[3]:focus||'all')
 $('metric').textContent=units
 $('rule').setAttribute('aria-pressed',String(inspecting))
 stage.classList.toggle('measuring',inspecting)
 let title=plane==='Scan'?scanner.readout():caption()
 if(plane==='Profile')title+='   ·   '+format(dims[0])+' long'
 if(plane==='Front'||plane==='Plan')title+='   ·   '+format(dims[1])+' span'
 if(plane==='Decks')title=seat?'Seat '+seat[0]+'   ·   '+seat[3]+' deck':focus?decks.find(d=>d[0]===focus)[2]:'509 seats   ·   Two passenger decks'
 if(plane==='Stations'&&focus){
   const f=stations.find(a=>a[0]===focus)
   title=f[3]+'   ·   '+format(f[2])+' from the nose'
 }
 $('label').textContent=title
 const hint=inspecting?(measure.length===0?'Pick the first point':measure.length===1?'Pick the second point in this view':format(dist(measure[0],measure[1]))+' projected · Pick again to restart'):
 plane==='Scan'?scanner.hint():
 plane==='Decks'?'Enter a seat number or select a seat':
 plane==='Stations'?'Looking aft · Stations measured from the nose':
 variable?'Drag the divider · Pinch or scroll to zoom':mode==='overlay'?'Blue lines follow the model edges':'Orthographic outlines from the 3D model'
 $('hint').textContent=override||hint
 stage.setAttribute('aria-label',title+'. '+$('hint').textContent)
 stage.dataset.sheet=plane;stage.dataset.mode=mode;stage.dataset.layer=face()
 stage.dataset.measure=String(measure.length);stage.dataset.seat=seat?.[0]||''
 // Changing controls on small screens can change the available height.
 dimensions(false);whenDrawn()
}
function place(x,y,w,h){
 const margin=narrow?17:Math.min(W*.054,82)
 const hgap=H<350?Math.min(103,H*.47):narrow?97:Math.min(126,H*.26)
 return [x,y,Math.max(.01,Math.min((W-2*margin)/w,(H-hgap)/h))]
}
function centered(){
 if(plane==='Scan')return scanner.centered()
 const a=geometry[plane]
 return place(a.cx,a.cy,a.w,a.h)
}
function fit(){
 if(plane==='Scan')scanner.clear()
 ;[cx,cy,scale]=centered()
 initial=scale;focus=seat=null
 $('number').value='';$('number').removeAttribute('aria-invalid')
 hover=null;measure=[];override=''
 refresh()
}
function dimensions(restore=true){
 const w=stage.clientWidth,h=stage.clientHeight
 if(!(w&&h)||w===W&&h===H)return
 const ratio=scale/(initial||scale)
 W=w;H=h;narrow=W<=670
 dpr=Math.min(window.devicePixelRatio||1,2.25,Math.sqrt(10000000/(W*H)))
 stage.width=Math.round(W*dpr);stage.height=Math.round(H*dpr)
 initial=centered()[2]
 if(restore)scale=ratio*initial
 whenDrawn()
}
function choose(next){
 if(!Object.hasOwn(geometry,next))return
 plane=next
 if(next==='Profile')section='Profile'
 focus=seat=null;override=''
 $('number').removeAttribute('aria-invalid')
 pointers.clear();one=two=null
 refresh();fit()
}
function zoom(x,y,amount){
 const old=toWorld([x,y])
 scale=clamp(scale*amount,initial*.63,Math.max(initial*44,plane==='Scan'?3700:240))
 const next=toWorld([x,y])
 cx+=old[0]-next[0];cy+=old[1]-next[1]
 constrain();whenDrawn()
}
function constrain(){
 const o=geometry[plane]
 cx=clamp(cx,o.cx-o.w*.55,o.cx+o.w*.55)
 cy=clamp(cy,o.cy-o.h*.6,o.cy+o.h*.6)
}
function drawImage(key,dy=0){
 const tiles=imageFor(key)
 let ok=true
 for(const {im,t}of tiles){
  const [x,y]=toScreen([t.x,t.y+dy]),w=t.w*scale,h=t.h*scale
  if(x+w<0||x>W||y+h<0||y>H)continue
  if(!im.complete||!im.naturalWidth){ok=false;continue}
  // Draw only the core of each tile. Filtering sees two real extra
  // source pixels on every edge to avoid dark seams during zoom.
  const align=v=>Math.round(v*dpr)/dpr
  ctx.drawImage(im,2,2,im.width-4,im.height-4,align(x),align(y),align(x+w)-align(x),align(y+h)-align(y))
 }
 return ok
}
function segment(x,y,x1,y1,color,weight=1){
 ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x1,y1)
 ctx.lineWidth=weight;ctx.strokeStyle=color;ctx.stroke()
}
function grid(){
 const f=units==='m'?1:feet
 const step=nice(18*f/scale)/f
 const [left,top]=toWorld([0,0]),[right,bottom]=toWorld([W,H])
 const paint=(x,y,x2,y2,k)=>{
  const strong=k%5===0,zero=k===0
  segment(x,y,x2,y2,zero?'#b9dfff30':strong?'#9fceef24':'#8fc3e512',1)
 }
 for(let k=Math.ceil(left/step);k*step<=right;k++){
   const x=toScreen([k*step,0])[0]
   paint(x,0,x,H,k)
 }
 for(let j=Math.ceil(bottom/step);j*step<=top;j++){
   const y=toScreen([0,j*step])[1]
   paint(0,y,W,y,j)
 }
}
function lines(key,over){
 if(!cache.has(key))cache.set(key,new Path2D(outlines[key].trace))
 const p=cache.get(key)
 ctx.save();ctx.translate(W/2-cx*scale,H/2+cy*scale);ctx.scale(scale,-scale)
 ctx.lineJoin='round';ctx.lineCap='round'
 const width=clamp(.49+.17*Math.log2(Math.max(.5,scale/5)),.46,1.42)
 if(over){
   ctx.strokeStyle='#032c47b0';ctx.lineWidth=(width+1.24)/scale
   ctx.stroke(p)
   ctx.strokeStyle='#41c9ee';ctx.lineWidth=width/scale
 }else{ctx.strokeStyle='#abedff';ctx.lineWidth=(width+.16)/scale}
 ctx.stroke(p);ctx.restore()
}
function text(value,x,y,options={}){
 const {tint=colors.dim,size=narrow?10:12,align='center',badge=false,technical=false}=options
 ctx.save();ctx.font=(technical?'500 ':'550 ')+size+'px '+(technical?mono:'-apple-system, BlinkMacSystemFont, Arial, sans-serif')
 ctx.textAlign=align;ctx.textBaseline='middle'
 if(badge){
   const width=ctx.measureText(value).width
   ctx.fillStyle='#091a2deb';ctx.beginPath()
   ctx.roundRect(x-width/2-9,y-size*.5-5,width+18,size+10,6);ctx.fill()
 }
 ctx.fillStyle=tint;ctx.fillText(value,x,y);ctx.restore()
}
function dimension(a,b,y,label){
 const start=toScreen([a,0])[0],end=toScreen([b,0])[0]
 const mid=(start+end)/2
 ctx.strokeStyle='#c2dfef92';ctx.fillStyle=colors.dim
 const pad=narrow?41:50
 if(end-start<2*pad+17)return
 for(const [x,dir]of [[start,1],[end,-1]]){
   segment(x,y-8,x,y+5,'#b9ddee91')
   segment(x,y,mid-dir*pad,y,'#b9ddee91')
   ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x+dir*6,y-2.25);ctx.lineTo(x+dir*6,y+2.25);ctx.closePath();ctx.fill()
 }
 text(label,mid,y,{technical:true})
}
function labels(){
 if(scale/initial>1.17||inspecting||seat)return
 if(plane==='Profile'||plane==='Front'){
   const at=toScreen([0,0])[1]
   const y=Math.min(at+(H<290?19:28),H-44)
   if(y-at<13)return
   if(plane==='Profile')dimension(0,dims[0],y,format(dims[0]))
   else dimension(-dims[1]/2,dims[1]/2,y,format(dims[1]))
 }
 if(plane==='Plan'){
   const y=toScreen([0,-40])[1]
   if(y+17<H-11)dimension(0,dims[0],y+19,format(dims[0]))
 }
}
function dot(x,y,r,fill,line){
 ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fillStyle=fill;ctx.fill()
 if(line){ctx.strokeStyle=line;ctx.lineWidth=1.5;ctx.stroke()}
}
function decorate(){
 if(plane==='Decks'){
  for(const [k,dy,name]of decks){
   const [x,y]=toScreen([1.3,dy+4.57])
   if(!focus&&!seat&&scale<initial*1.35)text(name,x,y,{align:'left',size:narrow?10:12,tint:colors.dim})
  }
  if(seat){
    const row=decks.find(d=>d[0]===seat[3])
    const [x,y]=toScreen([seat[1],row[1]+seat[2]])
    ctx.save();ctx.shadowColor='#172638';ctx.shadowBlur=5
    dot(x,y,clamp(.32*scale,9,38),'#ffcf5444',colors.accent);dot(x,y,3.8,colors.accent)
    text(seat[0],x,Math.min(H-30,Math.max(28,y-27)),{badge:true,tint:colors.accent,size:13})
    ctx.restore()
  }
 }
 if(plane==='Stations'&&!focus)for(const [id,x,station]of stations){
    const p=toScreen([x,1.48])
    text(id+'  '+format(station),p[0],p[1],{technical:true,size:narrow?9:12,tint:colors.dim})
 }
}
function ruler(){
 const p=measure[0]
 if(!p)return
 const a=toScreen(p)
 const q=measure[1]||hover
 if(q&&partAt(q)===partAt(p)){
  const b=toScreen(q)
  segment(...a,...b,'#102233e8',3.7)
  segment(...a,...b,colors.accent,1.7)
  dot(...b,5,colors.ink,colors.accent)
  const middle=mid(a,b)
  text(format(dist(q,p)),clamp(middle[0],56,W-56),clamp(middle[1]-21,18,H-18),{badge:true,tint:colors.accent,size:13,technical:true})
 }
 dot(...a,5,colors.ink,colors.accent)
}
function scaleBar(){
 const f=units==='m'?1:feet
 let s=nice((narrow?17:38)/scale*f)
 const label=Number(s.toPrecision(3)).toString()+' '+units
 $('tick').style.width=(s/f*scale)+'px'
 $('length').textContent=label
}
function draw(){
 if(!W||!H)return
 ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,W,H)
 grid()
 let ready
 if(plane==='Scan')ready=scanner.draw()
 else{
 ready=visible().every(name=>imageFor(name).every(({im})=>im.complete&&im.naturalWidth>0))
 hide('wait',ready)
 const compare=split(),edge=Math.round(ratio*W)
 if(compare){ctx.save();ctx.beginPath();ctx.rect(0,0,edge,H);ctx.clip()}
 if(plane==='Decks'){for(const [key,y]of decks)drawImage(key,y)}
 else if(!exterior()||mode!=='lines')drawImage(face())
 if(compare){ctx.restore();ctx.save();ctx.beginPath();ctx.rect(edge,0,W-edge,H);ctx.clip()}
 if(exterior()&&mode!=='model')lines(plane,mode==='overlay')
 if(compare)ctx.restore()
 labels();decorate()
 }
 ruler();scaleBar()
 stage.dataset.ready=ready?'true':'false'
 stage.dataset.scale=scale.toFixed(5);stage.dataset.x=cx.toFixed(6);stage.dataset.y=cy.toFixed(6)
 stage.dataset.revision=String(Number(stage.dataset.revision||0)+1)
}

function cursor(pt){
 if(!pt){if(plane==='Scan')scanner.indicate(null);hover=null;$('readX').textContent=$('readY').textContent='';whenDrawn();return}
 const a=geometry[plane]
 let [x,y]=toWorld(pt)
 if(inspecting&&measure.length===1&&snap){
  const [u,v]=measure[0]
  if(Math.abs(x-u)>Math.abs(y-v))y=v
  else x=u
 }
 hover=[x,y]
 const group=partAt(hover)
 if(plane==='Decks')y-=group[1]
 if(plane==='Stations')x-=group[1]
 if(plane==='Scan')scanner.indicate(hover)
 if(plane==='Front'||plane==='Stations'||plane==='Scan')x=-x
 $('readX').textContent=a.x+' '+format(x)
 $('readY').textContent=a.y+' '+format(y)
 if(inspecting)whenDrawn()
}
function sheetFocus(row){
 if(row==='all'){fit();return}
 focus=row;seat=null;override='';measure=[];cursor(null)
 $('number').value='';$('number').removeAttribute('aria-invalid')
 if(plane==='Stations'){
  const pos=stations.find(s=>s[0]===row)
  ;[cx,cy,scale]=place(pos[1],6.53,9.75,10.5)
 }else{
  const dy=decks.find(s=>s[0]===row)[1]
  ;[cx,cy,scale]=place(29,dy,narrow?22:47,9)
 }
 refresh()
}
function seatView(a){
 if(!a)return
 seat=a;focus=null;override='';measure=[]
 const row=decks.find(d=>d[0]===a[3])
 cx=seat[1];cy=seat[2]+row[1]
 scale=place(0,0,narrow?4.7:9.5,5.6)[2]
 $('number').value=a[0];$('number').removeAttribute('aria-invalid')
 $('number').blur();cursor(null)
 refresh()
}
function choosePoint(pt){
 cursor(pt)
 if(inspecting){
  if(measure.length===2)measure=[]
  if(measure.length&&partAt(measure[0])!==partAt(hover)){
    override='Pick both points in the same section or deck.';refresh();return
  }
  measure.push(hover)
  override=''
  refresh();return
 }
 if(plane==='Scan'){scanner.select(hover);return}
 const item=partAt(hover)
 if(plane==='Stations'&&item){sheetFocus(item[0]);return}
 if(plane==='Decks'){
  const [x,y]=hover
  let best=Math.min(1.0,Math.max(14/scale,.38)),record=null
  for(const candidate of seats){
    if(item[0]!==candidate[3])continue
    const d=Math.hypot(candidate[1]-x,candidate[2]+item[1]-y)
    if(d<best){best=d;record=candidate}
  }
  if(record){seatView(record);return}
  if(!seat&&scale<=initial*1.1){sheetFocus(item[0]);return}
 }
}
function setMode(k){
 if(!exterior())return
 mode=k;override='';refresh()
}
function setSplit(k){
 ratio=clamp(k,Math.max(.017,17/W),1-Math.max(.017,17/W))
 divider.setAttribute('aria-valuenow',String(Math.round(ratio*100)))
 divider.style.left=ratio*100+'%'
 whenDrawn()
}
function setRuler(active){
 inspecting=active;measure=[];override='';cursor(null)
 // A pointer should always reach the drawing during measurement.
 if(active&&split())mode='overlay'
 refresh()
}
options('sheet').forEach(b=>b.onclick=()=>choose(b.dataset.sheet))
options('mode').forEach(b=>b.onclick=()=>setMode(b.dataset.mode))
options('view').forEach(b=>b.onclick=()=>{section=b.dataset.view;refresh()})
options('focus').forEach(b=>b.onclick=()=>sheetFocus(b.dataset.focus))
options('zoom').forEach(b=>b.onclick=()=>sheetFocus(b.dataset.zoom))
$('rule').onclick=()=>setRuler(!inspecting)
$('help').onclick=()=>$('about').showModal()
$('metric').onclick=()=>{units=units==='m'?'ft':'m';cursor(null);refresh()}
$('fit').onclick=fit
$('out').onclick=()=>zoom(W/2,H/2,1/1.53)
$('in').onclick=()=>zoom(W/2,H/2,1.53)
$('number').oninput=()=>{$('number').removeAttribute('aria-invalid');override='';refresh()}
$('seat').onsubmit=e=>{
 e.preventDefault()
 const seatId=$('number').value.trim().toUpperCase().replace(/\s+/g,'')
 const a=seatsById.get(seatId)
 if(a){if(inspecting)setRuler(false);seatView(a)}
 else{$('number').setAttribute('aria-invalid','true');override='Seat not found. Try 1A or 71A.';refresh()}
}
let snap=false
divider.onpointerdown=e=>{
 if(!e.isPrimary||e.button!==0)return
 divider.setPointerCapture(e.pointerId)
 dividerTouch=[e.pointerId,e.clientX,ratio]
 e.preventDefault()
}
divider.onpointermove=e=>{if(dividerTouch&&e.pointerId===dividerTouch[0])setSplit(dividerTouch[2]+(e.clientX-dividerTouch[1])/W)}
divider.onlostpointercapture=()=>{dividerTouch=null}
divider.onkeydown=e=>{
 const shift=e.shiftKey?.01:.05
 const value={ArrowLeft:ratio-shift,ArrowRight:ratio+shift,Home:0,End:1}[e.key]
 if(value!==undefined){e.preventDefault();e.stopPropagation();setSplit(value)}
}
stage.onwheel=e=>{
 e.preventDefault()
 const unit=e.deltaMode===1?16:e.deltaMode===2?H:1
 zoom(...tuple(e),Math.exp(clamp(-e.deltaY*unit*(e.ctrlKey?.012:.0024),-.65,.65)))
 cursor(tuple(e))
}
stage.onpointerdown=e=>{
 if(e.button!==0)return
 e.preventDefault()
 const p=tuple(e)
 pointers.set(e.pointerId,p);stage.setPointerCapture(e.pointerId)
 if(pointers.size===1){
  one={pt:p,cx,cy,scale,moved:false}
  cursor(p)
 }else if(pointers.size===2){
  const [a,b]=pointers.values()
  two={distance:Math.max(1,dist(a,b)),target:toWorld(mid(a,b)),scale}
  one=null;tap=null
 }
}
stage.onpointermove=e=>{
 const pt=tuple(e)
 if(!pointers.has(e.pointerId)){cursor(pt);return}
 pointers.set(e.pointerId,pt)
 if(pointers.size===1&&one){
  if(dist(pt,one.pt)>4)one.moved=true
  if(one.moved){
    cx=one.cx-(pt[0]-one.pt[0])/one.scale
    cy=one.cy+(pt[1]-one.pt[1])/one.scale
    constrain();whenDrawn()
  }
 }else if(pointers.size===2&&two){
  const [a,b]=pointers.values(),[x,y]=mid(a,b)
  scale=clamp(two.scale*dist(a,b)/two.distance,initial*.63,Math.max(initial*44,plane==='Scan'?3700:240))
  cx=two.target[0]-(x-W/2)/scale;cy=two.target[1]+(y-H/2)/scale
  constrain();whenDrawn()
 }
 cursor(pt)
}
function release(e){
 if(!pointers.has(e.pointerId))return
 const pt=tuple(e)
 pointers.delete(e.pointerId)
 if(e.type==='pointerup'&&one&&!one.moved&&dist(pt,one.pt)<6){
  const now=performance.now()
  if(!inspecting&&tap&&now-tap.time<320&&dist(tap.point,pt)<19){zoom(...pt,2.4);tap=null}
  else {tap={point:pt,time:now};choosePoint(pt)}
 }else tap=null
 two=null
 if(pointers.size===1)one={pt:Array.from(pointers.values())[0],cx,cy,scale,moved:true}
 else one=null
}
stage.onpointerup=stage.onpointercancel=stage.onlostpointercapture=release
stage.onpointerleave=()=>{if(!pointers.size)cursor(null)}
stage.oncontextmenu=e=>e.preventDefault()
document.addEventListener('keydown',e=>{
 if(e.target.nodeName==='INPUT'||document.querySelector('dialog[open]')||e.altKey||e.ctrlKey||e.metaKey)return
 if(scanner.key(e)){e.preventDefault();return}
 snap=e.shiftKey
 if(e.repeat&&['m','M'].includes(e.key))return
 const commands={m:()=>setRuler(!inspecting),M:()=>setRuler(!inspecting),'0':fit,
  '-':()=>zoom(W/2,H/2,1/1.45),'=':()=>zoom(W/2,H/2,1.45),'+':()=>zoom(W/2,H/2,1.45),
  Escape:()=>inspecting?setRuler(false):fit(),
  ArrowLeft:()=>{cx-=55/scale},ArrowRight:()=>{cx+=55/scale},
  ArrowUp:()=>{cy+=55/scale},ArrowDown:()=>{cy-=55/scale}}
 if(Object.hasOwn(commands,e.key)){e.preventDefault();commands[e.key]();constrain();whenDrawn()}
})
document.addEventListener('keyup',e=>{snap=e.shiftKey})
window.addEventListener('blur',()=>{snap=false})
const scanner=createScanner()
new ResizeObserver(()=>dimensions()).observe(stage)
const initialView=location.hash.slice(1)
choose(Object.hasOwn(geometry,initialView)?initialView:'Profile')
if(seatsById.has(initialView)){choose('Decks');seatView(seatsById.get(initialView))}
if(initialView.startsWith('Scan/'))scanner.go(decodeURIComponent(initialView.slice(5)))
