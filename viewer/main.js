import { A, all, groups, shots, seats, seatOrder, partIDs, locationFor, normalize, tidy, panos, panoLabels } from './library.js'
import { Aircraft } from './plane.js'
import { Measure } from './measure.js'
import { studyPose } from './assembly.js'
import { Plate } from './plate.js'
import { Mechanisms, motionShots, hasMotion } from './motion.js'
import { Walker } from './walk.js'
import { updatePanel } from './control-panel.js'
import { Panorama, Gallery } from './immersive.js'
import { install, icon } from './icons.js'
install()
const $=id=>document.getElementById(id)
const on=(id,fn)=>$(id).addEventListener('click',fn)
const el=(tag,c,text)=>{
  const n=document.createElement(tag)
  if(c)n.className=c
  if(text!=null)n.textContent=text
  return n
}
const btn=(c,cb,name)=>{
  const b=el('button',c)
  if(name)b.setAttribute('aria-label',name)
  b.addEventListener('click',cb)
  return b
}
const set=(key,x)=>$(key).textContent=x
const setPressed=(p,v)=>p.setAttribute('aria-pressed',String(v))
const layer=$('panel'), inside=$('inside')
const body=document.body, strip=$('strip')
const modelMode=document.querySelector('button[data-mode="model"]')
const sphereMode=document.querySelector('button[data-mode="pano"]')
const reduceMotion=matchMedia('(prefers-reduced-motion: reduce)').matches
let current='02-01', mode='model', plane=null, sphere=null, photo=new Gallery($('image'),step)
let focus=null, clip=null, busy=false, change=0, flash=0, detail=0, fail=false
let previousStrip='', filter='all', resultIndex=0
let deck='Main',motion=null,walker=null
const walkMode=document.querySelector('[data-mode="walk"]')
walkMode.hidden=!A.walk
const pad=n=>String(n).padStart(2,'0')
const scrollMode=()=>reduceMotion?'instant':'smooth'
const seatPhotos=Object.values(A.eyes).some(p=>p.photo)
const fromSeat=f=>f&&A.items[f.id]?.props?.seat_id
const bedOrder=seatOrder.filter(code=>A.beds?.eyes[code])
const bedFor=f=>A.beds?.eyes[fromSeat(f)]
const atNight=(source=current)=>A.flight?.skies[shots[source]?.scene]==='night'
const seatPhoto=(f,source=current)=>f?.lying?bedFor(f)?.[atNight(source)?'night':'day']:A.eyes[fromSeat(f)]?.photo
function seatPosition(f){
  const list=f.lying?bedOrder:seatOrder
  return pad(list.indexOf(fromSeat(f))+1)+' / '+list.length
}
function bedView(code,source=current,target='model'){
  const id=seats.get(code)
  if(id==null||!A.beds?.eyes[code])return
  const scene=shots[source]?.scene
  const shot=scene==='47'?'27-01':A.flight?.skies[scene]?source:locationFor(id)
  deck='Upper'
  return go(shot,target,{id,context:true,seated:true,lying:true})
}
const regimes={airfield:'02-01',cruise:'24-01',twilight:'25-01',night:'27-01'}
function playPanels(playing){
  const b=$('accessPlay')
  setPressed(b,playing)
  b.setAttribute('aria-label',(playing?'Pause':'Play')+' selected mechanisms')
  b.replaceChildren(icon(playing?'pause':'play'))
}
function panelLabel(){
  const target=$('accessTarget')
  $('accessLabel').textContent=target.selectedOptions[0].textContent
  playPanels(false)
}
if(A.workshop){
  const select=$('accessTarget')
  for(const [code,group] of Object.entries(A.workshop.groups)){
    const row=document.createElement('optgroup')
    row.label=group.title
    if(group.props.length>1)row.append(new Option(group.title,'@'+code))
    for(const key of group.props)row.append(new Option(key,String(A.workshop.channels.indexOf(key))))
    select.append(row)
  }
  select.onchange=()=>{
    plane?.workshop?.change(select.value)
    panelLabel()
  }
  on('accessPlay',()=>{
    const study=plane?.workshop
    if(!study)return
    study.start(!study.running)
    playPanels(study.running)
  })
  $('accessRange').oninput=e=>{
    plane?.workshop?.start(false)
    plane?.workshop?.seek(+e.target.value/1000)
    playPanels(false)
  }
}
function playAssembly(playing){
  const b=$('splitPlay')
  setPressed(b,playing)
  b.setAttribute('aria-label',(playing?'Pause':'Play')+' assembly')
  b.replaceChildren(icon(playing?'pause':'play'))
}
function splitLabel(){
  const target=$('splitTarget')
  $('spread').hidden=!!target.value&&!target.value.startsWith('@')
  $('splitLabel').textContent=target.selectedOptions[0].textContent
  playAssembly(false)
}
if(A.assembly){
  const select=$('splitTarget')
  const groups=document.createElement('optgroup')
  groups.label='Systems';select.append(groups)
  A.assembly.families.forEach((name,j)=>{
    groups.append(new Option(name,'@'+j))
    const list=document.createElement('optgroup')
    list.label=name
    for(const g of A.assembly.groups.filter(g=>g.family===j))list.append(new Option(g.title,g.code))
    select.append(list)
  })
  select.onchange=()=>{
    if(!plane?.assembly)return
    endSection(false)
    splitLabel()
    const pose=studyPose(current,select.value,plane.assembly.p)
    plane.setShot(current,null,pose)
  }
  on('splitPlay',()=>{
    const r=plane?.assembly
    if(!r)return
    r.start(!r.running)
    playAssembly(r.running)
  })
  $('splitRange').oninput=e=>{
    plane?.assembly?.seek(+e.target.value/1000)
    playAssembly(false)
  }
}
function gearButton(running){
  const button=$('legPlay')
  setPressed(button,running)
  button.setAttribute('aria-label',(running?'Pause':'Play')+($('legs').dataset.flight==='true'?' departure':' gear movement'))
  button.replaceChildren(icon(running?'pause':'play'))
}
on('legPlay',()=>{
  const rig=plane?.departure||plane?.travel
  if(!rig)return
  rig.start(!rig.running)
  gearButton(rig.running)
})
$('legPosition').oninput=e=>{
  const rig=plane?.departure||plane?.travel
  rig?.seek(+e.target.value)
  gearButton(false)
}
function rotorButton(running){
  const button=$('rotate')
  setPressed(button,running)
  button.replaceChildren(icon(running?'pause':'play'),document.createTextNode(running?'Pause':'Spin shafts'))
}
on('rotate',()=>{
  const rig=plane?.rotor
  if(!rig)return
  rig.start(!rig.running)
  $('speeds').hidden=false
  rotorButton(rig.running)
})
for(const b of $('speeds').children)b.onclick=()=>{
  const rig=plane?.rotor
  if(rig)setPressed(b,rig.toggle(b.dataset.shaft))
}
function conditions(active){
  const key=A.flight?.skies[shots[current]?.scene]||'airfield', select=$('lighting')
  $('conditions').hidden=!active||!A.flight
  if(!active)return
  for(const opt of select.options)opt.disabled=!shots[regimes[opt.value]]
  select.value=key
  $('weatherIcon').replaceChildren(icon(key))
  set('weatherName',select.selectedOptions[0].textContent)
}
$('lighting').onchange=e=>{
  const id=regimes[e.target.value],below=e.target.value==='airfield'
  e.target.blur()
  if(!plane?.seated||!shots[id])return
  const chair=fromSeat(focus)
  current=!walker&&below&&chair?locationFor(focus.id):id
  plane.changeFlight(current)
  if(walker){
    walker.source=below?'':current
    walker.mark=-10000;walker.sync()
    conditions(true)
  }else if(chair){
    const hash=(focus.lying?'#bed/':'#sit/')+chair+(below?'':'/'+id)
    try{window.history.replaceState(null,'',hash)}catch{}
    ui()
  }
}

function progress(state,n=0){
  const done=state!=='loading'
  busy=!done
  $('loadtrack').hidden=done
  $('loadtrack').firstElementChild.style.width=(7+93*n)+'%'
  $('loadtrack').setAttribute('aria-valuenow',String(Math.round(n*100)))
  const status=$('status')
  if(done){
    status.hidden=true
    body.removeAttribute('aria-busy')
    clearTimeout(detail);detail=0
  }else{
    set('status',mode==='model'?'Loading model':mode==='pano'?'Loading panorama':'Loading image')
    body.setAttribute('aria-busy','true')
    if(!detail)detail=setTimeout(()=>{if(busy)status.hidden=false},480)
  }
}
function message(text){
  clearTimeout(flash)
  $('notice').hidden=false
  set('notice',text)
  flash=setTimeout(()=>{$('notice').hidden=true},4800)
}
function handleError(err){
  console.error(err)
  progress('error')
  if(mode==='model'||mode==='pano'){
    const model=mode==='model'
    if(model){modelMode.disabled=true;walkMode.disabled=true;fail=true}
    else sphereMode.disabled=true
    message((model?'3D':'Panorama')+' unavailable. Showing the rendered gallery.')
    go(current,'photo')
  }else message('Image unavailable. Keep the Gallery and Atlas folders beside this file.')
}
const ruler=new Measure(message)
function toggleMeasure(){
  if(ruler.plane)return ruler.close()
  if(mode!=='model'||!plane||focus?.seated||motion||walker)return
  if(plane.workshop?.running){plane.workshop.start(false);playPanels(false)}
  if(plane.assembly?.running){plane.assembly.start(false);playAssembly(false)}
  if(plane.travel?.running){plane.travel.start(false);gearButton(false)}
  if(plane.departure?.running){plane.departure.start(false);gearButton(false)}
  if(plane.rotor?.running)$('rotate').click()
  ruler.open(plane)
}
on('measure',toggleMeasure)
on('endMeasure',()=>ruler.close())
let plate=null
const atlasMode=document.querySelector('[data-mode="atlas"]')
atlasMode.hidden=!window.a380Plate
function openPlate(ref='',previous){
  ruler.close()
  if(!window.a380Plate)return
  if(walker)endWalk()
  if(motion)endMotion()
  if(layer.open)layer.close()
  if(plane?.workshop?.running){plane.workshop.start(false);playPanels(false)}
  if(plane?.assembly?.running){plane.assembly.start(false);playAssembly(false)}
  if(plane?.travel?.running){plane.travel.start(false);gearButton(false)}
  if(plane?.departure?.running){plane.departure.start(false);gearButton(false)}
  if(plane?.rotor?.running)$('rotate').click()
  if(!plate)plate=new Plate({
    available:()=>!fail,
    part:id=>go('41-01','model',{id,context:false,seated:false}),
    camera:id=>go(id,'model'),
    photo:id=>go(id,'photo')
  })
  plate.open(ref,previous)
}
function changeMode(target){
  if(target==='atlas')return openPlate()
  if(target==='walk'){if(!walker)startWalk();return}
  if(walker&&target===mode){endWalk();return}
  if(walker)endWalk(false)
  if(mode===target){if(motion)endMotion();return}
  let id=current
  if(target==='photo'&&seatPhoto(focus))return go(id,target,{...focus,context:true,seated:true})
  if(target==='model'&&fromSeat(focus))return go(id,target,focus)
  if(target==='pano'&&!panos.includes(id)){
    const c=shots[id]
    const byChapter=panos.filter(n=>shots[n].group===c.group)
    const candidates=byChapter.length?byChapter:panos
    const distance=k=>Math.hypot(...shots[k].world.slice(12,15).map((v,i)=>v-c.world[12+i]))
    id=byChapter.length?[...candidates].sort((a,b)=>distance(a)-distance(b))[0]:panos[0]
  }
  go(id,target)
}
function setThumbnail(b,item,label){
  const img=el('img')
  img.draggable=false
  img.alt=''
  img.decoding='async'
  if(item.thumb)img.src=item.thumb
  b.append(img,el('span','caption',label))
}
function frameTitle(id){const s=shots[id];return s.chapter.label+' · '+s.label}
function edges(){
  const x=strip.scrollLeft, more=x<strip.scrollWidth-strip.clientWidth-4
  strip.classList.toggle('starts',x>4);strip.classList.toggle('ends',more)
  $('pageBack').hidden=x<5;$('pageNext').hidden=!more
}
function film(){
  const type=mode==='pano'?'pano':'tour'
  if(previousStrip!==type){
    const cards=type==='pano'?panos.map(id=>[id,panoLabels[shots[id].name]||shots[id].label]):groups.map(g=>[g.cover,g.label])
    strip.replaceChildren()
    for(const [id,title] of cards){
      const cover=shots[id],b=btn('card',()=>go(id,mode),title)
      const short={'Premium Economy':'Premium','Tail compartment':'Tail bay','Cabin services':'Services'}
      setThumbnail(b,cover,short[title]||title);b.dataset.id=id;b.title=title
      strip.append(b)
    }
    strip.scrollLeft=0;previousStrip=type
  }
  const cover=type==='pano'?current:shots[current].chapter.cover
  for(const node of strip.children){
    const selected=node.dataset.id===cover
    node.setAttribute('aria-current',String(selected))
    if(selected){
      const pos=node.offsetLeft-strip.scrollLeft
      if(pos<45||pos+node.offsetWidth>strip.clientWidth-47){
        strip.scrollTo({left:node.offsetLeft-strip.clientWidth*.44,behavior:scrollMode()})
      }
    }
  }
  edges()
}
function ui(){
  body.dataset.mode=mode
  const shot=shots[current],model=mode==='model', pano=mode==='pano'
  const group=shot.chapter
  const room=shot.scene==='01'&&shot.frame>=15&&shot.frame<=63
  body.classList.toggle('inside',room)
  set('chapter',pano?'360° tour':group.label)
  set('shot',pano?(panoLabels[shot.name]||shot.label):shot.label)
  const index=pano?panos.indexOf(current):shot.seq,total=pano?panos.length:group.items.length
  set('ordinal',pad(index+1)+' / '+pad(total))
  $('back').setAttribute('aria-label','Previous view')
  $('next').setAttribute('aria-label','Next view')
  for(const node of document.querySelectorAll('#modes button'))setPressed(node,node.dataset.mode===mode)
  $('measure').hidden=$('clip').hidden=!model||!!focus?.seated
  $('animate').hidden=!model||!hasMotion||!!focus
  $('pin').hidden=true
  $('seat').hidden=fail&&!seatPhotos||pano
  $('compare').hidden=mode!=='photo'||!!focus||!shot.shell
  setPressed($('compare'),!$('compare').hidden&&photo.compare)
  $('open').hidden=model
  if(!model)$('open').href=pano?'Panoramas/'+shot.name+'.jpg':(shot.print||shot.file||'')
  $('open').download=pano?'A380 360 '+shot.name+'.jpg':(shot.print||shot.file||'').split('/').pop()
  $('open').title=pano?'Save panorama':shot.print?'Save 4K image':'Save image'
  if(!model&&seatPhoto(focus)){
    const o=A.items[focus.id],ident=fromSeat(focus)
    set('chapter',(focus.lying&&atNight()?'Night flight':'At the gate')+' · '+o.subtitle)
    set('shot',(focus.lying?'Bed ':'View from ')+ident)
    set('ordinal',seatPosition(focus))
    $('back').setAttribute('aria-label','Previous seat')
    $('next').setAttribute('aria-label','Next seat')
    $('open').href=seatPhoto(focus)
    $('open').download=focus.lying?'A380 bed '+ident+(atNight()?' night':' day')+'.jpg':'A380 seat '+ident+'.jpg'
    $('open').title='Save seat view'
  }
  $('open').setAttribute('aria-label',$('open').title)
  $('part').hidden=!focus||!model
  conditions(model&&!!focus?.seated)
  $('rest').hidden=!(model&&focus?.seated&&bedFor(focus))
  if(!$('rest').hidden){
    const text=focus.lying?'Sit up':'Lie down'
    $('rest').title=text
    $('rest').setAttribute('aria-label',text)
    setPressed($('rest'),!!focus.lying)
    $('rest').replaceChildren(icon(focus.lying?'seat':'bed'),el('span','',text))
  }
  $('workshop').hidden=!(model&&!focus&&A.workshop&&shot.scene==='48')
  if(!$('workshop').hidden){$('accessTarget').value='';panelLabel()}
  $('assembly').hidden=!(model&&!focus&&A.assembly&&shot.scene==='45')
  if(!$('assembly').hidden){$('splitTarget').value='';splitLabel()}
  const flying=!!(A.departure&&shot.scene==='50')
  $('legs').hidden=!(model&&!focus&&(A.travel?.scenes.includes(shot.scene)||flying))
  if(!$('legs').hidden){
    $('legs').dataset.flight=flying
    $('legs').setAttribute('aria-label',flying?'Aircraft departure':'Landing gear movement')
    $('legPlay').title=flying?'Play or pause departure':'Play or pause landing gear travel'
    $('legPosition').max=flying?A.departure.frames:A.travel.frames
    $('legPosition').setAttribute('aria-label',flying?'Departure time':'Landing gear position')
    $('legPosition').removeAttribute('title')
    gearButton(false)
  }
  $('shafts').hidden=!(model&&!focus&&A.rotor?.spinning.includes(shot.scene))
  if(!$('shafts').hidden){
    $('speeds').hidden=true
    for(const b of $('speeds').children)setPressed(b,true)
    rotorButton(false)
  }
  if(focus&&model){
    const o=A.items[focus.id]
    set('partName',o.title||tidy(o.name))
    set('partPath',o.subtitle||tidy(o.path[0]))
    const seat=!!o.props?.seat_id
    $('sit').hidden=!seat
    $('part').classList.toggle('seatFocus',seat)
    if(seat){
      $('sit').replaceChildren(icon(focus.seated?'show':'pano'),document.createTextNode(focus.seated?'Show row':'Sit here'))
      if(focus.seated){
        set('partName',focus.lying?'Bed '+fromSeat(focus)+' · '+A.items[bedFor(focus).index].props.length.toFixed(2)+' m':o.title+' · Seated view')
        set('chapter',o.subtitle)
        set('shot',(focus.lying?'Bed ':'View from ')+o.props.seat_id)
        set('ordinal',seatPosition(focus))
      }else{
        set('chapter',o.subtitle)
        set('shot',o.title)
        $('ordinal').textContent=''
      }
      $('back').setAttribute('aria-label','Previous seat')
      $('next').setAttribute('aria-label','Next seat')
    }
    $('context').replaceChildren(icon(focus.context?'cube':'section'),document.createTextNode(focus.context?'Isolate':seat?'Show row':'In place'))
    $('moreParts').replaceChildren(icon(seat?'seat':'search'),document.createTextNode(seat?'Seat map':'Find another'))
  }
  film()
  document.title=(focus?A.items[focus.id].title||A.items[focus.id].name:shot.label)+' • A380'
}
function compare(){
  if($('compare').hidden)return
  photo.compare=!photo.compare
  go(current,'photo',null,true,true)
}
on('compare',compare)
function go(id,target=mode,item=null,history=true,maintain=false){
  ruler.close()
  if(walker)endWalk(false)
  if(motion)endMotion(false)
  if(!shots[id])id='02-01'
  if(target==='pano'&&!panos.includes(id))target='photo'
  if((target==='model'&&fail)||(target==='pano'&&sphereMode.disabled))target='photo'
  if(target==='photo'&&!seatPhoto(item,id))item=null
  current=id;mode=target;focus=item
  const k=++change, s=shots[current]
  if(mode!=='photo'||focus||!s.shell)photo.compare=false
  endSection(false)
  if(layer.open)layer.close()
  if(mode!=='model')plane?.stop()
  if(mode!=='pano')sphere?.stop()
  if(mode!=='photo')photo.stop()
  $('aircraft').hidden=mode!=='model'
  $('image').hidden=mode!=='photo'
  $('sphere').hidden=mode!=='pano'
  if(history) {
    const chair=item&&A.items[item.id].props?.seat_id
    const planeSource=A.flight?.skies[s.scene]&&(mode==='model'||item?.lying)?'/'+id:''
    const kind=item?.lying?(mode==='photo'?'rest':'bed'):mode==='photo'?'view':item?.seated?'sit':item?.context?'row':'seat'
    const hash=chair?kind+'/'+chair+planeSource:mode==='model'?id:(photo.compare?'compare':mode)+'/'+id
    if(location.hash!=='#'+hash)try{window.history.replaceState(null,'','#'+hash)}catch{}
  }
  ui()
  progress('loading')
  try{
    if(mode==='model'){
      if(!plane)plane=new Aircraft($('aircraft'),progress,handleError)
      plane.setShot(id,focus)
    }else{
      if(mode==='pano'&&!sphere)sphere=new Panorama($('sphere'))
      const src=seatPhoto(focus)
      const job=mode==='pano'?sphere.show(id):photo.show(src||s.file||s.thumb||'',src?'View from '+fromSeat(focus):frameTitle(id),photo.compare?s.shell:null,maintain)
      job.then(v=>{if(v&&k===change)progress('ready')}).catch(e=>{if(k===change)handleError(e)})
    }
  }catch(e){handleError(e)}
}
function step(n){
  if(motion){motion.move(motion.index+n);return}
  const seat=focus&&A.items[focus.id].props?.seat_id
  if(seat){
    if(focus.lying)return bedView(bedOrder[(bedOrder.indexOf(seat)+n+bedOrder.length)%bedOrder.length],current,mode)
    const j=(seatOrder.indexOf(seat)+n+seatOrder.length)%seatOrder.length
    if(mode==='photo'&&A.eyes[seatOrder[j]]?.photo)return showSeat(seats.get(seatOrder[j]),true)
    return isolate(seats.get(seatOrder[j]),focus.context,focus.seated)
  }
  const list=mode==='pano'?panos:all
  go(list[(list.indexOf(current)+n+list.length)%list.length])
}
function toggleSection(){
  if(mode!=='model'||motion)return
  if(clip)return endSection()
  if(focus)$('part').hidden=true
  clip={axis:1,value:0,reverse:true}
  $('section').hidden=false
  setPressed($('clip'),true)
  setAxis(1)
}
function endSection(refresh=true){
  if(!clip)return
  clip=null
  $('section').hidden=true
  setPressed($('clip'),false)
  if(refresh) {
    plane.setSlice(null)
    $('part').hidden=!focus
  }
}
function setAxis(x){
  const bbox=plane.sectionBox()
  clip.axis=x;clip.lo=bbox.min.getComponent(x);clip.hi=bbox.max.getComponent(x)
  const span=clip.hi-clip.lo
  const centre=plane.orbit.target.getComponent(x)
  const eye=plane.live.position.getComponent(x)
  const detail=plane.frameWidth<.63*span||!!focus?.context
  const within=detail&&centre>clip.lo+.005*span&&centre<clip.hi-.005*span
  clip.reverse=within&&Math.abs(eye-centre)>.01?eye<centre:x!==2
  for(const b of $('axes').children)setPressed(b,+b.dataset.axis===x)
  $('plane').value=within?Math.round(1000*(centre-clip.lo)/span):500
  slice()
}
function slice(){
  const p=Number($('plane').value)/1000
  clip.value=clip.lo+(clip.hi-clip.lo)*p
  set('offset',clip.value.toFixed(2)+' m')
  plane.setSlice(clip)
}
function showSeat(id,photoMode=mode==='photo'){
  if(photoMode&&seatPhoto({id})){
    deck=A.eyes[fromSeat({id})].deck
    return go(locationFor(id),'photo',{id,context:true,seated:true})
  }
  isolate(id,true)
}
function isolate(id,context=false,seated=false,source=current){
  const item=A.items[id]
  if(item.props?.seat_id){
    deck=item.path[0].includes('Upper')?'Upper':'Main'
  }
  const keep=item.props?.seat_id&&A.flight?.skies[shots[source]?.scene]||item.props?.shaft&&A.scenes[shots[source]?.scene]?.items.includes(id)
  const shot=keep?(item.props?.seat_id&&shots[source]?.scene==='47'?'27-01':source):locationFor(id)
  go(shot,'model',{id,context,seated})
}
function reset(){
  if(walker)return walker.reset()
  if(motion)return motion.move(motion.index,false,true)
  if(mode==='model')go(current,'model',focus)
  else if(mode==='pano')sphere.reset()
  else photo.reset()
}
function zoom(f){(mode==='model'?plane:mode==='pano'?sphere:photo)?.magnify(f)}
function hideUI(){
  if(clip)endSection()
  const clean=body.classList.toggle('clean')
  $('show').hidden=!clean
  if(!clean)film()
}
async function full(){
  try{
    if(document.fullscreenElement)await document.exitFullscreen()
    else if(document.fullscreenEnabled)await document.documentElement.requestFullscreen()
    else hideUI()
  }catch{hideUI()}
}
function fromURL(){
  const [a,b,base]=location.hash.slice(1).split('/')
  if(a==='atlas'&&window.a380Plate){
    if(!plate?.dialog.open&&!plane)go('02-01','model',null,false)
    openPlate(b,'#02-01')
    return
  }
  if(plate?.dialog.open)plate.close(false)
  const aircraft=A.flight?.skies[shots[base]?.scene]?base:'02-01'
  if(a==='walk'&&A.walk&&!fail){
    current=aircraft
    const m=/^([um])([0-9.]+),(-?[0-9.]+),(-?[0-9.]+)$/.exec(b||'')
    if(m&&m.slice(2).every(t=>Number.isFinite(Number(t))))return startWalk([Number(m[2]),Number(m[3]),m[1]==='u'?9.446:6.696,Number(m[4]),-.13])
    return startWalk(null,Number(b)||0)
  }
  if(a==='motion'&&hasMotion){go('02-01','model',null,false);if(!fail)startMotion(Math.max(0,Number(b||1)-1)||0);return}
  if((a==='bed'||a==='rest')&&A.beds?.eyes[b])return bedView(b,aircraft,a==='rest'?'photo':'model')
  if(a==='compare'&&shots[b]?.shell){photo.compare=true;return go(b,'photo',null,false)}
  photo.compare=false
  if(a==='view'&&seats.has(b))return showSeat(seats.get(b),true)
  if(['sit','row','seat'].includes(a)&&seats.has(b))return isolate(seats.get(b),a!=='seat',a==='sit',aircraft)
  go(b||a||'02-01',b&&['photo','model','pano'].includes(a)?a:'model',null,false)
}
document.addEventListener('fullscreenchange',()=>{
  const active=!!document.fullscreenElement
  $('full').replaceChildren(icon(active?'shrink':'full'))
  $('full').setAttribute('aria-label',active?'Exit full screen':'Full screen')
})
window.addEventListener('hashchange',fromURL)
window.addEventListener('resize',()=>{
  if(mode==='model')plane?.resize()
  else if(mode==='pano')sphere?.resize()
  else photo.resize()
  edges()
})
strip.addEventListener('scroll',edges,{passive:true})
strip.addEventListener('wheel',e=>{
  if(Math.abs(e.deltaY)>Math.abs(e.deltaX)){
    e.preventDefault();strip.scrollLeft+=e.deltaY
  }
},{passive:false})
function roll(d){strip.scrollBy({left:d*(strip.clientWidth*.77),behavior:scrollMode()})}
on('pageNext',()=>roll(1));on('pageBack',()=>roll(-1))
for(const b of $('modes').children)b.addEventListener('click',()=>changeMode(b.dataset.mode))
on('home',()=>go('02-01','model'))
on('back',()=>step(-1));on('next',()=>step(1))
function startWalk(point,frame=0){
  ruler.close()
  if(!A.walk||fail)return
  if(walker)endWalk(false)
  if(motion)endMotion(false)
  if(point===undefined){
    const pos=A.eyes[fromSeat(focus)]?.eye
    if(pos)point=[...pos,Math.PI,-.13]
    else{
      const shot=shots[current],eye=shot.world.slice(12,15)
      const [x,y,z]=eye
      if(x>5.6&&x<56.8&&Math.abs(y)<3.54&&z>5.45&&z<10.15){
        const dir=shot.focus.map((v,i)=>v-eye[i])
        point=[x,y,z,Math.atan2(dir[1],dir[0]),-.14]
      }
    }
  }
  if(layer.open)layer.close()
  photo.stop();sphere?.stop()
  endSection(false)
  ++change
  mode='model'
  body.dataset.mode='model'
  body.classList.add('walking')
  conditions(true)
  for(const node of $('modes').children)setPressed(node,node===walkMode)
  $('part').hidden=true
  $('pin').hidden=true
  $('image').hidden=true
  $('sphere').hidden=true
  $('aircraft').hidden=false
  progress('loading')
  try{
    if(!plane)plane=new Aircraft($('aircraft'),progress,handleError)
    walker=new Walker(plane,{point,frame,source:current,end:()=>endWalk(),seat:()=>openPanel('map')})
    document.title='Cabin walk • A380'
  }catch(e){body.classList.remove('walking');handleError(e)}
}
function endWalk(reload=true){
  if(!walker)return
  walker.dispose();walker=null
  body.classList.remove('walking')
  if(reload)go(current,'model',focus)
}
function startMotion(initial=14){
  ruler.close()
  if(!hasMotion||mode!=='model'||focus||!plane)return
  endSection(false)
  motion=new Mechanisms(plane,full=>{
    updatePanel(motion,full,strip,edges,scrollMode)
    if(full&&!motion.running){
      try{window.history.replaceState(null,'','#motion/'+(motion.index+1))}catch{}
    }
  })
  plane.motion=motion
  body.classList.add('moving')
  previousStrip='motion'
  $('motion').hidden=false
  setPressed($('animate'),true)
  motion.move(initial)
}
function endMotion(reload=true){
  if(!motion)return
  motion.stop()
  motion=null
  plane.motion=null
  delete strip.dataset.kind
  delete body.dataset.motionView
  body.classList.remove('moving')
  $('motion').hidden=true
  setPressed($('animate'),false)
  previousStrip=''
  if(reload)go(current,'model')
}
function toggleMotion(){
  if(motion)endMotion()
  else startMotion()
}
on('animate',toggleMotion)
on('endMotion',()=>endMotion())
on('resetPose',()=>{
  if(!motion)return
  motion.stop();motion.zero();motion.sample=1
  motion.onChange(false)
})
on('playDemo',()=>motion?.play())
$('seekDemo').addEventListener('input',e=>{
  if(!motion)return
  motion.stop()
  motion.sampleAt(+e.target.value)
})
on('clip',toggleSection);on('endSlice',()=>endSection())
on('reverse',()=>{clip.reverse=!clip.reverse;slice()})
for(const b of $('axes').children)b.addEventListener('click',()=>setAxis(+b.dataset.axis))
$('plane').addEventListener('input',slice)
on('clearPart',()=>go(current))
on('context',()=>isolate(focus.id,!focus.context))
on('sit',()=>isolate(focus.id,true,!focus.seated))
on('rest',()=>focus.lying?isolate(focus.id,true,true):bedView(fromSeat(focus)))
on('moreParts',()=>openPanel(A.items[focus.id].props?.seat_id?'map':'find'))
on('hide',hideUI);on('show',hideUI);on('full',full)
on('in',()=>zoom(1.38));on('out',()=>zoom(1/1.38));on('reset',reset)
on('find',()=>openPanel('find'));on('seat',()=>openPanel('map'));on('help',()=>openPanel('help'));on('grid',()=>openPanel('views'))
$('aircraft').addEventListener('dblclick',e=>{
  if(ruler.plane)return
  const hit=plane?.pick(e.clientX,e.clientY)
  if(!hit||focus?.seated&&!walker)return
  if(walker){
    if(A.items[hit.id].props?.seat_id)isolate(hit.id,true,true)
    return
  }
  if(e.shiftKey||motion)plane.focus(hit.point)
  else isolate(hit.id)
})

function openPanel(type){
  if(walker){
    deck=walker.model.deck?'Upper':'Main'
    walker.idle()
  }
  motion?.stop()
  layer.dataset.panel=type
  set('heading',({find:'Find',map:'Seat map',views:mode==='pano'?'360° tour':'All views',help:'Explore the A380'})[type])
  $('mapNav').hidden=type!=='map'
  $('searchBox').hidden=type!=='find'
  inside.replaceChildren()
  if(!layer.open)layer.showModal()
  inside.scrollTop=0
  if(type==='find'){
    $('query').value=''
    filter='all';results()
    $('query').focus({preventScroll:true})
  }else if(type==='views')grid()
  else if(type==='map')map()
  else help()
}
on('dismiss',()=>layer.close())
layer.addEventListener('click',e=>{
  if(e.target!==layer)return
  const p=layer.getBoundingClientRect()
  if(e.clientX<p.left||e.clientX>p.right||e.clientY<p.top||e.clientY>p.bottom)layer.close()
})
function grid(){
  const pano=mode==='pano'
  const list=pano?[{label:'',items:panos}]:groups
  let active=null
  for(const g of list){
    if(g.label)inside.append(el('h3','',g.label))
    const row=el('div','thumbGrid')
    for(const id of g.items){
      const shot=shots[id]
      const b=btn('',()=>go(id,mode))
      const label=pano?(panoLabels[shot.name]||shot.label):shot.label
      setThumbnail(b,shot,label);b.dataset.id=id
      b.setAttribute('aria-current',String(id===current))
      if(id===current)active=b
      row.append(b)
    }
    inside.append(row)
  }
  if(active)requestAnimationFrame(()=>active.scrollIntoView({block:'center',behavior:'instant'}))
}
function map(){
  inside.replaceChildren()
  for(const b of document.querySelectorAll('[data-deck]'))setPressed(b,b.dataset.deck===deck)
  const cabins=new Map()
  for(const seat of seatOrder){
    const o=A.items[seats.get(seat)]
    if(!o.path[0].includes(deck))continue
    const name=o.props.travel_class
    if(!cabins.has(name))cabins.set(name,new Map())
    const rows=cabins.get(name)
    const row=parseInt(seat)
    if(!rows.has(row))rows.set(row,[])
    rows.get(row).push(o)
  }
  let active
  for(const [name,rows] of cabins){
    const head=el('h3','cabin',name==='First'?'First Class':name)
    head.append(el('small','',[...rows.values()].flat().length+' seats'))
    inside.append(head)
    const section=el('div','mapGroup')
    for(const [n,list] of rows){
      const row=el('div','maprow')
      row.append(el('span','rowno',n))
      for(const o of list){
        const id=o.props.seat_id
        const b=btn('mapseat '+name.toLowerCase().split(' ')[0],()=>showSeat(o.id),'Seat '+id)
        b.title=id+' · '+name;b.textContent=id.slice(-1);b.dataset.seat=id
        b.style.left=(50+o.matrix[13]*(deck==='Upper'?17.2:15.7))+'%'
        if(focus?.id===o.id){active=b;b.classList.add('active')}
        row.append(b)
      }
      section.append(row)
    }
    inside.append(section)
  }
  inside.scrollTo({top:0,behavior:'instant'})
  if(active)requestAnimationFrame(()=>active.scrollIntoView({block:'center',behavior:'instant'}))
}
for(const b of document.querySelectorAll('[data-deck]'))b.onclick=()=>{deck=b.dataset.deck;map()}
on('goSeat',()=>{openPanel('find');filter='seats';results()})

function result(title,caption,handler,picture,mark){
  const b=btn('result',handler)
  if(picture){
    const img=el('img');img.src=picture;img.alt='';b.append(img)
  }else {
    const ic=el('i','result-icon');ic.append(icon(mark||'cube'));b.append(ic)
  }
  const lines=el('span')
  lines.append(el('strong','',title),el('small','',caption))
  b.append(lines,icon('next'))
  return b
}
function match(text,q){
  if(text===q)return 0
  if(text.startsWith(q))return 1
  if(text.includes(' '+q))return 2
  if(text.includes(q))return 3
  return q.split(' ').every(k=>text.includes(k))?4:100
}
function results(){
  inside.replaceChildren()
  inside.scrollTop=0
  const q=normalize($('query').value),compact=q.replace(/^seat\s*/,'').replaceAll(' ','').toUpperCase()
  $('clearQuery').hidden=q.length===0
  for(const b of $('filter').children)setPressed(b,b.dataset.filter===filter)
  function addView(id){
    const s=shots[id]
    inside.append(result(s.label,s.chapter.label+' · View '+(s.seq+1),()=>go(id,mode==='pano'&&!panos.includes(id)?'photo':mode),s.thumb,'picture'))
  }
  function addSeat(id){
    const i=seats.get(id),item=A.items[i]
    inside.append(result('Seat '+id,item.subtitle,()=>showSeat(i),null,'seat'))
  }
  function addPart(i){
    const o=A.items[i]
    inside.append(result(o.title,o.subtitle,()=>isolate(i)))
  }
  function header(text,n,count){
    if(!n)return
    inside.append(el('h3','label',text+' · '+n))
  }
  function more(type,n){
    const b=btn('result seeall',()=>{filter=type;results()})
    b.append(el('strong','','All '+n+' '+type),icon('next'))
    inside.append(b)
  }
  const fallback=q.replace(/\bcockpit\b/g,'flight deck').replace(/\btoilet(s)?\b/g,'lavatory')
  const single=filter!=='all'
  const use=(type)=>!single||filter===type
  const exact=seats.has(compact)
  if(!q&&!single){
    if(!fail||seatPhotos)inside.append(result('Seat map','All 509 seats across two passenger decks',()=>openPanel('map'),null,'seat'))
    inside.append(result('All views',all.length+' cameras in '+groups.length+' groups',()=>openPanel('views'),null,'grid'))
    inside.append(el('h3','label','Suggested views'))
    for(const id of ['03-01','01-48','01-21','04-01','10-01','01-59'])addView(id)
  }else{
    if(use('seats')&&(!fail||seatPhotos)){
      const list=seatOrder.filter(id=>!q||id.startsWith(compact)||normalize(A.items[seats.get(id)].subtitle).includes(q))
      if(exact)list.sort((a,b)=>(a===compact?-1:b===compact?1:0))
      if(list.length){
        header('Seats',list.length)
        list.slice(0,single?509:4).forEach(addSeat)
        if(!single&&list.length>4)more('seats',list.length)
      }
    }
    if(use('views')){
      const list=all.map(id=>{
        const s=shots[id], d=normalize(s.label+' '+s.name)
        return [id,Math.min(match(d,q),match(s.search,q)+2,match(s.search,fallback)+2)]
      }).filter(([,n])=>n<100).sort((a,b)=>a[1]-b[1]).map(a=>a[0])
      if(list.length){
        header('Views',list.length)
        list.slice(0,single?all.length:7).forEach(addView)
        if(!single&&list.length>7)more('views',list.length)
      }
    }
    if(use('parts')&&!fail){
      const list=partIDs.filter(i=>!A.items[i].props?.seat_id)
        .map(i=>[i,Math.min(match(normalize(A.items[i].name),q),match(A.items[i].search,q)+2,match(A.items[i].search,fallback)+2)])
        .filter(([,n])=>n<100).sort((a,b)=>a[1]-b[1]).map(a=>a[0])
      if(list.length){
        header('Parts',list.length)
        let at=0
        const append=()=>{
          const end=Math.min(list.length,at+(single?90:8))
          for(;at<end;at++)addPart(list[at])
          if(at<list.length){
            if(!single)more('parts',list.length)
            else{
              const b=btn('result',()=>{b.remove();append()})
              b.append(el('span','','Show more parts'),icon('next'));inside.append(b)
            }
          }
        }
        append()
      }
    }
    if(!inside.children.length)inside.append(el('p','copy','No matches. Try a seat number, cabin name or aircraft part.'))
  }
  pickResult(0,false)
}
function pickResult(n,scroll=true){
  const rows=inside.querySelectorAll('.result')
  if(!rows.length)return
  resultIndex=(n+rows.length)%rows.length
  for(const [i,row] of rows.entries())row.classList.toggle('current',i===resultIndex)
  if(scroll)rows[resultIndex].scrollIntoView({block:'nearest',behavior:'instant'})
}
$('query').addEventListener('input',results)
$('query').addEventListener('keydown',e=>{
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){
    e.preventDefault()
    pickResult(resultIndex+(e.key==='ArrowUp'?-1:1))
  }else if(e.key==='Enter'){e.preventDefault();inside.querySelector('.current')?.click()}
})
on('clearQuery',()=>{$('query').value='';$('query').focus();results()})
for(const b of $('filter').children)b.addEventListener('click',()=>{filter=b.dataset.filter;results();$('query').focus()})
function help(){
  const tips=el('dl','tips')
  inside.append(el('p','copy','Choose a seat and select Sit here to look around. In First and Business, choose Lie down for a bed. Gallery shows the rendered view from your seat or pillow. Use the arrow keys to move from seat to seat.'))
  for(const [verb,how] of [
    ['Orbit the model','Drag'],['Pan','Right-drag or two fingers'],['Zoom','Scroll or pinch'],
    ['Isolate a part','Double-click'],['Move the orbit centre','Shift + double-click'],
    ['Change view',['←','→']],['All views',['G']],['Search views, seats and parts',['/']],
    ['Walk through the cabins',['W']],['Move in Walk mode',['W','A','S','D']],['Use the stairs',['E']],['Play the walking tour',['Space']],['Seat map',['S']],['Moving parts',['M']],['Section',['C']],['Measure between two surfaces',['D']],['Reset camera',['R']],['Full screen',['F']],['Hide controls',['H']]
  ]){
    const row=el('div'),action=el('dd')
    if(Array.isArray(how))for(const k of how)action.append(el('kbd','',k))
    else action.textContent=how
    row.append(el('dt','',verb),action);tips.append(row)
  }
  inside.append(tips,el('h3','','Airbus A380-841 · D-AIMK'),
    el('p','copy','This model uses Lufthansa’s 509-seat layout. The exterior follows Airbus three-view drawings. Equipment, internal structures and hidden routes are visual reconstructions.'),
    el('p','copy','In Gallery, open Nose to tail and choose Compare. Drag the divider to look under the skin. The gallery shows Cycles renders of the Blender model. The live view uses the same placements and loads detailed meshes as you approach them. The 360° tour uses spherical renders of the same model.'))
}
window.addEventListener('keydown',e=>{
  if(e.metaKey||e.ctrlKey||e.altKey||layer.open||plate?.dialog.open||e.target.closest?.('#atlasPlate')||e.target instanceof HTMLSelectElement)return
  if(walker&&walker.handle(e)){e.preventDefault();return}
  if(e.target instanceof HTMLInputElement && (e.target.type!=='range'||e.key.startsWith('Arrow')) && e.key!=='Escape')return
  const k=e.key.toLowerCase()
  const map={
    arrowleft:()=>step(-1),arrowright:()=>step(1),r:reset,g:()=>openPanel('views'),
    '+':()=>zoom(1.33),'=':()=>zoom(1.33),'-':()=>zoom(.75),'0':reset,
    '/':()=>openPanel('find'),'?':()=>openPanel('help'),s:()=>{if(!fail||seatPhotos)openPanel('map')},
    a:()=>{if(!e.repeat)openPlate()},w:()=>{if(!e.repeat)startWalk()},f:full,h:hideUI,m:toggleMotion,c:toggleSection,d:toggleMeasure,escape:()=>{
      if(body.classList.contains('clean'))hideUI()
      else if(motion)endMotion()
      else if(ruler.plane)ruler.close()
      else if(photo.compare)compare()
      else if(clip)endSection()
      else if(focus)go(current)
      else reset()
    }
  }
  if(map[k]){e.preventDefault();map[k]()}
})
if(!panos.length)sphereMode.hidden=true
fromURL()
