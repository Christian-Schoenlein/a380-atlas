// Optical cuts of the parked aircraft. Compressed records are decoded only
// when their station is visited. Each segment preserves its original mesh ID.
function createScanner(){
 const {stations:stops,parts,groups,units_per_m:quantum}=book.scan
 const metres=1/quantum
 function frame(x,y,w,h){
   return [x,y,Math.max(.01,Math.min((W-Math.min(W*.1,85))/w,(H-Math.min(74,H*.17))/h))]
 }
 const t=$('stationRange'),root=$('surface'),list=$('partList')
 const palettes=['#bce3ff','#67c7eb','#ffd273','#77dec4','#a8daf8','#f4bd86','#a5d6ff','#a2ecc7']
 const data=new Map(),seatIndex=new Map(),frames=new Map()
 stops.forEach((s,i)=>{
  if(s.frame)frames.set(s.frame,i)
  for(const name of s.seats||[])seatIndex.set(name,i)
 })
 let layer='photo',bounds='body',index=stops.findIndex(s=>s.mm===24064)
 let active=-1,current=null,pointed=-1,updateFrame=0
 let needsList=true,held=false,requested=null
 const entry=()=>stops[index],step=()=>String(index+1).padStart(3,'0')
 const natural=code=>code.replaceAll('  ',' ').trim()
 const nameOf=id=>natural(parts[id][0]).replace(/^P42 E(\d) ([LR]) /,'E$1 $2 · ')
 const moduleOf=id=>groups[parts[id][1]][0]
 const mobilePanel=matchMedia('(max-width:999px), (max-height:589px)')
 const decode=s=>{
   if(data.has(s.mm)){
    const q=data.get(s.mm);data.delete(s.mm);data.set(s.mm,q);return q
   }
   const packed=JSON.parse($('plane-'+String(s.mm).padStart(5,'0')).textContent)
   const dense=window.unpackSection(Uint8Array.from(atob(packed.packed),v=>v.charCodeAt(0)))
   const bytes=new Uint8Array(dense.length),n=s.segments
   if(bytes.length!==20*n)throw new Error('Invalid section length')
   for(let j=0;j<20;j++){
    const offset=j*n
    for(let i=0;i<n;++i)bytes[i*20+j]=dense[offset+i]
   }
   const raw=new Int32Array(bytes.buffer)
   for(let i=5;i<raw.length;i++)raw[i]+=raw[i-5]
   const sections=new Map(),byGroup=new Map(),total=[Infinity,Infinity,-Infinity,-Infinity]
   let last=null
   for(let k=0;k<raw.length;k+=5){
     const id=raw[k],a=raw[k+1]*metres,b=raw[k+2]*metres,c=raw[k+3]*metres,d=raw[k+4]*metres
     if(!last||last.id!==id){
      const group=parts[id][1]
      last={id,path:new Path2D(),x0:1e4,y0:1e4,x1:-1e4,y1:-1e4,first:k,end:k,color:palettes[groups[group][1]]}
      sections.set(id,last)
      if(!byGroup.has(group))byGroup.set(group,[])
      byGroup.get(group).push(id)
     }
     last.path.moveTo(a,b);last.path.lineTo(c,d)
     last.x0=Math.min(last.x0,a,c);last.y0=Math.min(last.y0,b,d)
     last.x1=Math.max(last.x1,a,c);last.y1=Math.max(last.y1,b,d)
     last.end=k+5
   }
   for(const q of sections.values()){
     total[0]=Math.min(total[0],q.x0);total[1]=Math.min(total[1],q.y0)
     total[2]=Math.max(total[2],q.x1);total[3]=Math.max(total[3],q.y1)
   }
   if(s.objects!==sections.size)throw new Error('Wrong part count')
   const record={mm:s.mm,sections,byGroup,total,raw,tiles:packed.tiles.map(t=>({t,im:null}))}
   data.set(s.mm,record)
   while(data.size>3){
    const first=data.keys().next().value
    for(const p of data.get(first).tiles)if(p.im){p.im.onload=p.im.onerror=null;p.im.removeAttribute('src')}
    data.delete(first)
   }
   return record
 }
 function prepare(){
   if(current?.mm===entry().mm)return current
   current=decode(entry())
   if(active>=0&&!current.sections.has(active))clear()
   pointed=-1
   needsList=true
   return current
 }
 const button=(label,title,action)=>{
   const b=document.createElement('button');b.type='button';b.textContent=label;b.title=title
   b.addEventListener('click',action);return b
 }
 function panel(open){
   $('parts').setAttribute('aria-expanded',String(open))
   root.classList.toggle('partsOpen',open)
   if(open&&plane==='Scan')indexParts()
 }
 function indexParts(){
   if(!needsList||!current||held||plane!=='Scan')return
   if(mobilePanel.matches&&!root.classList.contains('partsOpen'))return
   needsList=false
   const old=[...list.querySelectorAll('details[open]')].map(e=>Number(e.dataset.group))
   const frag=document.createDocumentFragment()
   const selected=active<0?null:parts[active][1]
   for(const [g,ids] of current.byGroup){
      const folder=document.createElement('details'),head=document.createElement('summary')
      folder.dataset.group=g
      folder.open=(old.includes(g)||selected===g)
      head.style.setProperty('--item',palettes[groups[g][1]])
      const title=document.createElement('span'),count=document.createElement('span')
      title.textContent=groups[g][0];count.textContent=String(ids.length)
      head.append(title,count);folder.append(head)
      for(const id of ids){
       const b=button(nameOf(id),nameOf(id),()=>pick(id,true))
       b.setAttribute('aria-pressed',String(id===active));b.dataset.part=id
       folder.append(b)
      }
      frag.append(folder)
   }
   const prev=list.scrollTop
   list.replaceChildren(frag)
   list.scrollTop=prev
 }
 function title(){
   const row=entry()
   const labels=row.seats?.map(k=>k.slice(0,-1))
   return row.frame?'Frame '+row.frame:labels?'Row '+[...new Set(labels)].join(' / '):'Section '+step()
 }
 function readout(){return 'Cut '+(index+1)+' of '+stops.length+'   ·   '+format(entry().mm*.001,3)}
 function hint(){
   if(active>=0)return 'Selected edge · '+moduleOf(active)
   if(inspecting)return ''
   return 'Looking aft · Select a cut edge'
 }
 function refreshPanel(){
   const row=entry()
   t.value=row.mm
   t.setAttribute('aria-valuetext',title()+', '+format(row.mm*.001,3))
   $('planeNeedle').style.left=(100*row.mm/72730)+'%'
   $('location').textContent=title()
   $('position').textContent=format(row.mm*.001,3)
   $('prior').disabled=index===0;$('following').disabled=index===stops.length-1
   $('partTotal').textContent=row.objects+(row.objects===1?' intersected part':' intersected parts')
   $('parts').textContent='Parts · '+row.objects
   setButton('layer',layer);setButton('bounds',active>=0?'custom':bounds)
   if(active>=0){
    $('partName').textContent=nameOf(active)
    $('partParent').textContent=moduleOf(active)
   }
   hide('partCard',active<0||inspecting)
   const p=geometry.Scan
   p.w=row.width;p.cx=0;p.cy=row.base+row.height/2;p.h=row.height
 }
 function enabled(use){
   root.classList.toggle('scanning',use)
   for(const id of ['navigator','scanLayers','framing','export'])hide(id,!use)
   if(use)refreshPanel()
   else{
     hide('partCard',true);panel(false);pointed=-1
   }
 }
 function centered(){
   const rec=entry(),w=rec.width,h=rec.height
   const q=prepare()
   if(rec.mm>=70150&&bounds==='body'){
     const [a,b,c,d]=q.total
     const z=b+(d-b)*.5
     return frame((c+a)*.5,z,Math.max(1,c-a+.28),Math.max(1,d-b+.28))
   }
   if(bounds==='span')return frame(0,rec.base+h/2,w,h)
   const z=rec.mm<1459?5.3:rec.mm<4700?4.7:rec.mm<52000?5.78:rec.mm<60000?6.6:8
   return frame(0,z,rec.mm<1459?5.5:rec.mm<4700?7.2:rec.mm>60200?5.5:10,
                rec.mm<1459?5.9:rec.mm<4700?9.8:rec.mm>60200?6:11.8)
 }
 function clear(){
   active=-1;pointed=-1;hide('partCard',true)
   list.querySelector('[aria-pressed=true]')?.setAttribute('aria-pressed','false')
   setButton('bounds',bounds)
 }
 function pick(id,magnify=false){
   const q=prepare().sections.get(id)
   if(!q)return
   clear();active=id;override='';measure=[]
   const hit=list.querySelector('button[data-part="'+id+'"]')
   if(hit){
    hit.setAttribute('aria-pressed','true')
    if(!mobilePanel.matches){
     hit.parentElement.open=true
     const clip=list.getBoundingClientRect(),at=hit.getBoundingClientRect()
     if(at.bottom>clip.bottom||at.top<clip.top)list.scrollTop+=at.top-clip.top-36
    }
   }
   if(magnify){
     const minimum=layer==='paths'?.74:2.55
     const w=Math.max(minimum,(q.x1-q.x0)*1.6),h=Math.max(minimum,(q.y1-q.y0)*1.68)
     ;[cx,cy,scale]=frame((q.x0+q.x1)/2,(q.y0+q.y1)/2,w,h)
     if(layer!=='paths')scale=Math.min(248,scale)
     panel(false)
   }
   refresh()
 }
 function show(i,id=null){
   index=clamp(i,0,stops.length-1)
   clear();override='';measure=[];cursor(null)
   $('goto').removeAttribute('aria-invalid')
   if(plane!=='Scan')choose('Scan')
   else{
     refresh()
     ;[cx,cy,scale]=centered()
     initial=scale
   }
   if(id){
    const found=[...prepare().sections.keys()].find(q=>parts[q][0].startsWith(id+' · '))
    if(found!=null)pick(found,true)
   }
   whenDrawn()
 }
 function closest(mm){
   let best=0
   for(let j=1;j<stops.length;j++)if(Math.abs(stops[j].mm-mm)<Math.abs(stops[best].mm-mm))best=j
   return best
 }
 function go(text){
   let key=String(text).trim().toUpperCase().replace(/\s+/g,'').replace(',','.')
   if(seatIndex.has(key)){show(seatIndex.get(key),key);return true}
   if(key.startsWith('FR')&&frames.has(key.slice(2))){show(frames.get(key.slice(2)));return true}
   if(/^\d*(?:\.\d+)?M?$/.test(key)&&/\d/.test(key)){
    const mm=parseFloat(key)*1000
    if(mm>=0&&mm<=72730){
     const i=closest(mm);show(i)
     if(Math.abs(entry().mm-mm)>.5){override='Nearest cut · '+format(entry().mm/1000,3);refresh()}
     return true
    }
   }
   return false
 }
 function nearest(x,y,r){
   const {sections,raw}=prepare()
   let best=-1,best2=r*r
   for(const q of sections.values()){
    if(x<q.x0-r||x>q.x1+r||y<q.y0-r||y>q.y1+r)continue
    for(let k=q.first;k<q.end;k+=5){
      const ax=raw[k+1]*metres,ay=raw[k+2]*metres,u=raw[k+3]*metres-ax,v=raw[k+4]*metres-ay
      const t=clamp(((x-ax)*u+(y-ay)*v)/(u*u+v*v),0,1)
      const dx=x-(ax+u*t),dy=y-(ay+v*t)
      const d=dx*dx+dy*dy
      if(d<best2){best2=d;best=q.id}
    }
   }
   return best
 }
 function indicate(p){
   if(inspecting||pointers.size||held)return
   const k=p?nearest(p[0],p[1],6/scale):-1
   if(k!==pointed){pointed=k;whenDrawn()}
 }
 function select([x,y]){
   const k=nearest(x,y,(narrow?13:8)/scale)
   if(k<0){clear();refresh();return}
   pick(k)
 }
 function images(row){
   if(!row.tiles.length)return false
   let ok=true
   for(const tile of row.tiles){
     const t=tile.t
     const [x,y]=toScreen([t.x,t.y])
     const w=t.w*scale,h=t.h*scale
     if(x+w<0||x>W||y+h<0||y>H)continue
     if(!tile.im){
       const im=tile.im=new Image()
       im.decoding='async'
       im.onload=whenDrawn
       im.onerror=()=>{override='This section could not be decoded.';refresh()}
       im.src='data:image/webp;base64,'+t.image
     }
     const im=tile.im
     if(!im.complete||!im.naturalWidth){ok=false;continue}
     const align=v=>Math.round(v*dpr)/dpr
     ctx.drawImage(im,2,2,im.width-4,im.height-4,align(x),align(y),align(x+w)-align(x),align(y+h)-align(y))
   }
   return ok
 }
 function draw(){
   const cur=prepare(),withPlate=layer!=='paths'&&!!cur.tiles.length&&!held
   const ready=!withPlate||images(cur)
   const full=withPlate&&ready
   ctx.save();ctx.translate(W*.5-cx*scale,H*.5+cy*scale);ctx.scale(scale,-scale)
   ctx.lineJoin='round';ctx.lineCap='round'
   if(!full||layer==='edges'){
    ctx.lineWidth=clamp(.64+Math.log2(scale/18)*.14,.55,1.42)/scale
    ctx.globalAlpha=full?.79:.96
    const l=toWorld([0,H]),r=toWorld([W,0])
    for(const p of cur.sections.values()){
       if(p.x1<l[0]||p.x0>r[0]||p.y1<l[1]||p.y0>r[1])continue
       ctx.strokeStyle=full?'#00ceff':p.color
       ctx.stroke(p.path)
    }
    ctx.globalAlpha=1
   }
   for(const id of [pointed,active]){
     if(id<0||!cur.sections.has(id)||inspecting)continue
     const q=cur.sections.get(id)
     ctx.lineWidth=(id===active?4.1:3.3)/scale;ctx.strokeStyle='#071421be';ctx.stroke(q.path)
     ctx.lineWidth=(id===active?2.45:1.55)/scale;ctx.strokeStyle=id===active?colors.accent:'#def9ff';ctx.stroke(q.path)
   }
   ctx.restore()
   indexParts()
   stage.dataset.station=entry().mm
   stage.dataset.section=step();stage.dataset.cutMode=layer
   stage.dataset.part=active<0?'':parts[active][0];stage.dataset.bounds=bounds
   stage.dataset.edges=entry().segments;stage.dataset.objectCount=entry().objects
   stage.dataset.raster=full?'true':'false'
   hide('wait',true)
   stage.style.cursor=inspecting?'crosshair':pointers.size?'grabbing':pointed>=0?'pointer':'grab'
   return ready
 }
 function setFrame(value){
   bounds=value;clear();panel(false);fit()
 }
 function key(e){
   if(plane!=='Scan')return false
   if(e.key==='e'||e.key==='E'){openExport();return true}
   if(e.key==='Escape'){
     if(root.classList.contains('partsOpen')){panel(false);return true}
     if(active>=0&&!inspecting){clear();refresh();return true}
   }
   if(e.key==='['||e.key===']'){
      show(index+(e.key==='['?-1:1));return true
   }
   return false
 }
 function openExport(){
   panel(false)
   saveSection({current:prepare(),row:entry(),index:index+1,active})
 }
 $('export').onclick=openExport
 $('profileThumb').src='data:image/webp;base64,'+book.scan.thumb
 $('prior').onclick=()=>show(index-1)
 $('following').onclick=()=>show(index+1)
 $('parts').onclick=()=>panel(!root.classList.contains('partsOpen'))
 $('dismiss').onclick=()=>panel(false)
 $('unpick').onclick=()=>{clear();refresh()}
 $('locator').onsubmit=e=>{
   e.preventDefault()
   if(go($('goto').value)){
    $('goto').value='';$('goto').blur();panel(false)
   }else{
    $('goto').setAttribute('aria-invalid','true')
    override='Try 71A, FR 42 or 24.064 m.';refresh()
   }
 }
 $('goto').oninput=()=>{$('goto').removeAttribute('aria-invalid');override='';refresh()}
 function finishSlide(){
   held=false
   if(updateFrame){cancelAnimationFrame(updateFrame);updateFrame=0;show(requested)}
   whenDrawn()
 }
 function moveTo(mm){
   requested=closest(mm)
   if(!updateFrame)updateFrame=requestAnimationFrame(()=>{updateFrame=0;show(requested)})
 }
 function pull(e){
   if(!held||!e.isPrimary)return
   const rect=$('mini').getBoundingClientRect()
   moveTo(clamp((e.clientX-rect.x)/rect.width,0,1)*72730)
 }
 t.addEventListener('pointerdown',e=>{
   if(!e.isPrimary||e.button!==0)return
   e.preventDefault();t.focus({preventScroll:true})
   held=true;t.setPointerCapture(e.pointerId);pull(e)
 })
 t.addEventListener('pointermove',pull)
 t.addEventListener('pointerup',e=>{pull(e);finishSlide()})
 t.addEventListener('pointercancel',finishSlide)
 t.addEventListener('lostpointercapture',()=>{if(held)finishSlide()})
 t.addEventListener('input',()=>{if(!held)moveTo(+t.value)})
 t.onkeydown=e=>{
    const v={ArrowUp:index+1,ArrowRight:index+1,ArrowLeft:index-1,ArrowDown:index-1,
              Home:0,End:stops.length-1,PageDown:index-10,PageUp:index+10}[e.key]
    if(v!=null){e.preventDefault();e.stopPropagation();show(v)}
 }
 options('layer').forEach(b=>b.onclick=()=>{layer=b.dataset.layer;panel(false);refresh()})
 options('bounds').forEach(b=>b.onclick=()=>setFrame(b.dataset.bounds))
 $('sliceSeat').onclick=()=>{if(seat)go(seat[0])}
 mobilePanel.addEventListener('change',()=>{needsList=true;panel(false);whenDrawn()})
 return {enabled,centered,draw,readout,hint,clear,select,indicate,go,key,
  inspect:(i)=>decode(stops[i]),position:()=>index}
}
