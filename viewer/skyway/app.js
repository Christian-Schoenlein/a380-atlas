import {de} from './lang/core.js'
import {mountLanguage,site,loadCatalogue} from './lang/site.js'
import {book,group,normalize} from './navigation.js'
import {icon,setIcon} from './symbols.js'
import {mountDirectory} from './directory.js'
import {selectedArea} from './destinations.js'
import {play,duration} from './flight/player.js'
import {airborne,validPane,panesPerSide} from './flight/views.js'
import {skyPanel} from './skylight.js'
import {boarding} from './passes/boarding.js'
import {seated} from './passes/link.js'

const $=id=>document.getElementById(id)
const opening=$('hero'),landing=$('landing'),intro=$('transport'),desk=$('desk')
const nav=$('controls'),world=$('world'),panels=$('panels'),dlg=$('directory')
let canvas=$('flight'),player,starting,life,active,unit,mount,panelLife,epoch=0
let sliderAnimation=0,retract=0,picked=null,shareTime=0,soundHint=0
function modality(event){
  document.body.classList.toggle('pointer',event.type==='pointerdown')
}
addEventListener('pointerdown',modality,true)
addEventListener('keydown',modality,true)
const reduced=matchMedia('(prefers-reduced-motion: reduce)')
const base=path=>new URL('./'+path+'/',location.href).href
const delay=fn=>requestAnimationFrame(()=>requestAnimationFrame(fn))
const flight=()=>group(bookmark.view)==='flight'
const flying=()=>airborne(bookmark.view)
const naming={home:'In flight',tour:'Introduction',cutaway:'Cutaway',flight:'In flight',window:'Window seat',
  assembly:'Assembly',scan:'Cross sections',decks:'Deck plans',seat:'Seat map',profile:'Side elevation',
  plan:'Plan view',stations:'Stations',front:'Front elevation',plate:'Annotated cutaway',gallery:'Gallery',
  films:'Films',about:'About',pass:'Boarding pass',walk:'Cabin walk',motion:'Moving parts',pano:'360° views',cockpit:'Start engines'}
function pageTitle(view,title){
  const [chapter,id]=view.split('/')
  const seat=(chapter==='scan'||chapter==='seat')&&/^\d{1,2}[A-Z]$/.test(id||'')
  const fallback=site(naming[chapter]||'Aircraft')+(seat?' · '+id:'')
  const next='A380 · '+(title?site(title):fallback)
  if(document.title!==next)document.title=next
}
mountLanguage()
const skies=skyPanel({getPlayer:()=>player,refresh:()=>bookmark.refresh(),onOpen:()=>select(null)})
const passes=boarding($('ticket'),v=>bookmark.to(v))
const menu=mountDirectory(dlg,{navigate(v,shelf){
  if(v==='pass'){
    if(group(bookmark.view)==='pass')return bookmark.dismiss()
    if(!$('ticket').hidden)v+='/'+$('ticket').dataset.seat
  }
  bookmark.to(v,{replay:v==='tour',shelf})
},exit:()=>bookmark.dismiss(),share,fullscreen})
const bookmark=book({update:route,skies,directory(section,shelf){
  if(section){stopCycle();skies.close();passes.dismiss()}
  menu(section,bookmark.view,shelf)
  player?.freeze(!!section||!flight())
  skies.suspend(!!section||!!player?.paused)
  active?.suspend?.(!!section)
  if(section)panels.querySelector('div')?.shadowRoot?.querySelector('video')?.pause()
}})
function showResult(text){
  clearTimeout(shareTime)
  const out=$('snack')
  out.textContent=text
  out.hidden=false
  shareTime=setTimeout(()=>out.hidden=true,2250)
}
async function share(){
  if(navigator.share&&matchMedia('(pointer:coarse)').matches){
    try{await navigator.share({title:document.title,url:bookmark.link});return}
    catch(e){if(e.name==='AbortError')return}
  }
  try{
    await navigator.clipboard.writeText(bookmark.link)
    if(dlg.open)bookmark.dismiss()
    showResult('Link copied')
  }catch{window.prompt(site('Copy link'),bookmark.link)}
}
async function fullscreen(){
  try{
    if(document.fullscreenElement)await document.exitFullscreen()
    else if(document.fullscreenEnabled)await document.documentElement.requestFullscreen()
  }catch{showResult('Full screen unavailable')}
}
function buffer(shown){
  $('buffer').hidden=!shown
}
function loaded(){
  document.body.removeAttribute('data-boot')
  document.body.removeAttribute('aria-busy')
  buffer(false)
}
let reload=false
function failure(err){
  if(err?.name==='AbortError')return
  passes.dismiss()
  const gl=/webgl|context|gpu/i.test(err?.message||err)
  // Browser module failures can remain cached until the next document.
  reload=/module script|dynamically imported|module load|importing a module/i.test(err?.message||err)
  console.warn('Flight:',err)
  loaded()
  player?.freeze(true)
  $('failure').textContent=gl?'3D is unavailable':'This view didn’t load'
  $('reason').textContent=gl?'Try a browser with WebGL 2, or visit the gallery.':
    location.protocol==='file:'?'Open this web edition from an HTTP or HTTPS address.':'Check your connection or choose another view.'
  $('notice').hidden=false
  $('noGpu').textContent=bookmark.view==='gallery'?'Back to flight':'Open gallery'
  $('retry').focus({preventScroll:true})
}
function pauseButtons(paused){
  skies.suspend(paused||bookmark.modal)
  skies.display()
  for(const name of ['wind','cruise','play']){
    setIcon($(name),paused?'play':'pause',(paused?'Resume':'Pause')+(name==='play'?' intro':' flight'))
  }
}
function select(part,px=0,py=0){
  const el=$('pick')
  if(bookmark.view==='flight'&&validPane(part?.pane)){
    el.hidden=true
    skies.board(part.pane)
    bookmark.to('window',{replace:true})
    return
  }
  el.hidden=!part
  if(!part)return
  const [name,route]=selectedArea(part)
  picked=route
  $('pickGo').innerHTML=site(name)+icon('open')
  const sy=$('dock').getBoundingClientRect().top-54
  el.style.top=Math.max(72,Math.min(sy,py<135?py+14:py-59))+'px'
  el.style.left=Math.max(10,Math.min(innerWidth-el.offsetWidth-10,px-el.offsetWidth*.5))+'px'
}
function slider(id,v){
  const el=$(id)
  el.value=String(v)
  el.style.setProperty('--scale',(100*v/el.max).toFixed(3)+'%')
}
function position(t){
  if(bookmark.view!=='tour')return
  slider('time',t)
  const printed='0:'+('0'+Math.floor(t)).slice(-2)
  if($('elapsed').value!==printed)$('elapsed').value=printed
}
function hint(delay=2100){
  if(bookmark.view!=='tour')return
  clearTimeout(retract)
  intro.classList.add('visible')
  if(!player?.paused)retract=setTimeout(()=>{if(!player?.scrubbing)intro.classList.remove('visible')},delay)
}
function finish(){
  if(bookmark.view!=='tour')return
  if(history.state?.parent==='flight')return bookmark.back()
  bookmark.to('flight',{replace:true,animate:false,end:true})
}
function level(value){
  const q=Math.min(1,Math.max(0,value))
  player?.amount(q)
  slider('separate',Math.round(1000*q))
  const label=Math.round(q*100)+'%'
  if($('percent').value!==label)$('percent').value=label
}
function stopCycle(){
  cancelAnimationFrame(sliderAnimation)
  sliderAnimation=0
  setIcon($('cycle'),'play','Play')
}
function cycle(){
  if(!player)return
  if(sliderAnimation)return stopCycle()
  select(null)
  const a=player.level
  const speed=a>.99?-1:1
  const target=speed>0?1:0
  const start=performance.now()
  const seconds=(bookmark.view==='assembly'?3.45:3.72)*Math.max(.35,Math.abs(target-a))
  const playStep=now=>{
    const f=Math.min(1,(now-start)/(seconds*1000))
    level(a+(target-a)*f*f*(3-2*f))
    if(f<1)sliderAnimation=requestAnimationFrame(playStep)
    else stopCycle()
  }
  setIcon($('cycle'),'pause','Pause')
  sliderAnimation=requestAnimationFrame(playStep)
}
function disposeFlight(){
  if(!life)return
  life.abort()
  const fresh=canvas.cloneNode()
  canvas.replaceWith(fresh)
  canvas=fresh
  starting=player=life=null
}
// Only after Explore, once the last shot is safely resident. The viewer can
// reuse these two compressed indexes even if a tap arrives mid-download.
// No model data, shaders or second WebGL context run in the background.
function anticipate(){
  if(window.flightPackets||document.hidden||life?.signal.aborted)return
  const files=window.flightPackets={}
  for(const key of ['catalogue','radiance']){
    files[key]=fetch('Atlas/stream/'+key+'.bin?pack=3',{priority:'low'})
      .then(reply=>reply.ok?reply.arrayBuffer():null).catch(()=>null)
  }
}
function flightController(){
  if(!starting){
    life=new AbortController()
    const {signal}=life
    starting=play(canvas,{
      signal,onTime:position,onEnd:finish,onPause:pauseButtons,onBuffer:buffer,onResident:anticipate,onSky:skies.report,
      audio:$('score'),onSound:on=>setIcon($('sound'),on?'sound':'muted',site(on?'Mute intro':'Turn on sound')),
      onError:err=>{if(!signal.aborted&&flight())failure(err)},
      onZoom:isActive=>$('reset').hidden=!isActive||!flying(),
      onSelect:select,
      ready(act){
        if(!signal.aborted&&act===bookmark.view){
          document.body.dataset.ready=act
          delay(()=>{if(!signal.aborted&&act===bookmark.view)loaded()})
        }
      }
    }).then(p=>{
      if(signal.aborted)return
      player=p
      player.freeze(!flight()||bookmark.modal)
      pauseButtons(p.paused)
      return player
    }).catch(error=>{
      if(!signal.aborted)disposeFlight()
      throw error
    })
  }
  return starting
}
function setMode(mode){
  document.body.dataset.view=mode
  const home=mode==='home',film=mode==='tour',glide=flying()
  opening.inert=landing.inert=!home
  world.hidden=!flight()
  nav.hidden=home||film
  intro.hidden=!film
  desk.hidden=!glide
  panels.hidden=flight()
  $('wind').hidden=!glide
  skies.mode(mode)
  $('reset').hidden=true
  $('slider').hidden=mode!=='assembly'&&mode!=='cutaway'
  $('separate').setAttribute('aria-label',mode==='cutaway'?'Reveal the cabin':'Separate the aircraft')
  $('flight').tabIndex=glide?0:-1
  $('flight').classList.toggle('interactive',glide)
  $('flight').setAttribute('aria-label',site(mode==='window'?'Drag to look around. Zoom with two fingers or scroll to lean closer.':
    glide?'Drag to orbit. Zoom with two fingers or scroll. Select a part to look closer.':'Airbus A380 in flight'))
  for(const b of $('modes').children)b.setAttribute('aria-pressed',String(b.dataset.go===mode))
  select(null)
  if(film){
    intro.classList.remove('visible')
    clearTimeout(soundHint)
    intro.classList.add('cue')
    soundHint=setTimeout(()=>intro.classList.remove('cue'),2300)
    $('time').max=duration
    position(0)
  }
  if(glide){
    slider('separate',1000)
    $('percent').value='100%'
  }
}
function disposePanel(){
  panelLife?.abort()
  panelLife=null
  active?.dispose()
  active=unit=null
  mount?.remove()
  mount=null
}
let tracing=false
function routesFor(type){
  return {
    onPainted:state=>passes.painted(state),
    onTracing(){
      if(type!==unit)return
      tracing=true
      document.body.removeAttribute('data-boot')
      buffer(false)
    },
    onTitle({view,title}){
      if(type===unit&&view===bookmark.view&&title)pageTitle(view,title)
    },
    onView(view,wall){
      if(type!==unit||bookmark.modal)return
      const value=type==='plate'?'plate'+(view?'/'+view:''):normalize(view)
      if(!value||value===bookmark.view)return
      if(group(value)===type){
        bookmark.sync(value,wall)
        passes.sync(value)
        document.body.dataset.view=value
        pageTitle(value)
      }else bookmark.to(value)
    },
    onOpen3D:v=>bookmark.to(normalize(v)),
    onScan:v=>bookmark.to(v),
    onClose:()=>bookmark.back(),
    onMenu:()=>bookmark.openMenu(),
    onGallery:v=>bookmark.to('gallery/'+v),
    onError:e=>{if(type===unit)failure(e)},
    onHome:()=>bookmark.to('home'),
    onFull:fullscreen,
    onNavigate:v=>bookmark.to(v),
    onClean:clean=>{if(unit===type){nav.hidden=clean;if(clean)passes.dismiss()}}
  }
}
async function showPanel(type,view,token){
  const part=type==='plate'?view.split('/').slice(1).join('/'):view
  if(unit===type&&active){
    if(type==='pass')active.setView(part,passes.draft)
    else await active.setView(part)
    return
  }
  disposePanel()
  unit=type
  const root=mount=document.createElement('div')
  root.className='viewer'
  panels.append(root)
  panelLife=new AbortController()
  const {signal}=panelLife
  const opts={signal,view:part}
  if(type==='pass'){
    opts.draft=passes.draft
    opts.onBoard=pass=>bookmark.to(seated(pass.seat),{pass})
  }
  if(type==='media')opts.wallState=history.state?.wall
  for(const [key,handle] of Object.entries(routesFor(type))){
    opts[key]=(...args)=>{if(!signal.aborted)return handle(...args)}
  }
  const [create]=await Promise.all([({
    media:()=>import('./cinema/index.js').then(m=>m.mountCinema),
    drawing:()=>import('./sections/index.js').then(m=>m.mountSections),
    plate:()=>import('./plate/index.js').then(m=>m.mountPlate),
    info:()=>import('./about.js').then(m=>m.mountAbout),
    pass:()=>import('./passes/index.js').then(m=>m.mountPass),
    inspect:()=>import('./inspector.js').then(m=>m.mountInspector)
  })[type](),de && type!=='pass' && loadCatalogue()])
  if(token!==epoch)return
  const instance=await create(root,{...opts,base:base(({media:'cinema',drawing:'sections',plate:'plate',inspect:'Atlas/stream',info:'.',pass:'.'})[type])})
  if(token!==epoch){instance.dispose();return}
  active=instance
  if(bookmark.modal)active.suspend?.(true)
}
async function route(view,previous,options={}){
  const token=++epoch
  tracing=false
  const type=group(view)
  $('notice').hidden=true
  pageTitle(view)
  delete document.body.dataset.ready
  document.body.setAttribute('aria-busy','true')
  clearTimeout(retract)
  stopCycle()
  if(options.retry){disposePanel();disposeFlight()}
  setMode(view)
  passes.enter(view,options.pass)
  if(dlg.open&&!bookmark.modal)dlg.close()
  const wait=setTimeout(()=>{if(token===epoch&&!tracing&&document.body.hasAttribute('aria-busy'))buffer(true)},200)
  try{
    if(type==='flight'){
      disposePanel()
      const p=await flightController()
      if(token!==epoch||!p)return
      p.freeze(bookmark.modal)
      p.show(view,{pane:skies.pane,replay:options.replay||previous===view,gesture:!options.initial&&!options.history,
        animate:options.animate!==false&&group(previous||'home')==='flight'})
      if(flying()&&(options.retry||!airborne(previous)))skies.attach()
      if(p.isReady){
        document.body.dataset.ready=view
        if(flying())level(p.level)
        loaded()
      }
      if(!options.initial&&!bookmark.modal&&!document.activeElement?.closest?.('#dock')){
        const el=view==='home'&&!document.body.classList.contains('pointer')?$('explore'):canvas
        el.focus({preventScroll:true})
      }
    }else{
      player?.freeze(true)
      if(type==='inspect'||(type==='media'&&matchMedia('(pointer:coarse)').matches))disposeFlight()
      await showPanel(type,view,token)
      if(token===epoch){
        document.body.dataset.ready=view
        loaded()
      }
    }
  }catch(error){if(token===epoch)failure(error)}
  finally{clearTimeout(wait)}
}

$('explore').onclick=()=>bookmark.to(reduced.matches?'flight':'tour')
$('stop').onclick=()=>bookmark.back()
$('skip').onclick=finish
$('back').onclick=()=>bookmark.back()
$('menu').onclick=$('browse').onclick=()=>bookmark.openMenu()
$('inside').onclick=()=>bookmark.openMenu('cabin')
$('cruise').onclick=$('wind').onclick=()=>player?.pause()
$('cycle').onclick=cycle
$('reset').onclick=()=>{stopCycle();player?.reset()}
$('pickGo').onclick=()=>{if(picked)bookmark.to(picked)}
$('retry').onclick=()=>reload?location.reload():bookmark.to(bookmark.view,{replace:true,retry:true})
$('noGpu').onclick=()=>bookmark.to(bookmark.view==='gallery'?'home':'gallery',{replace:true})
$('play').onclick=()=>{player?.pause();hint()}
$('sound').onclick=()=>{player?.sound();hint()}
$('time').oninput=e=>{player?.seek(+e.target.value);hint()}
$('time').onpointerdown=()=>{if(player)player.scrubbing=true}
for(const ev of ['pointerup','pointercancel','lostpointercapture'])$('time').addEventListener(ev,()=>{
  if(player)player.scrubbing=false
  hint()
})
$('separate').oninput=e=>{stopCycle();select(null);level(+e.target.value/1000)}
for(const b of $('modes').children)b.onclick=()=>{
  stopCycle()
  if(b.dataset.go===bookmark.view)player?.reset()
  else{
    if(b.dataset.go==='window')skies.board(skies.pane%panesPerSide+(player?.stage.camera.position.y>0?panesPerSide:0))
    bookmark.to(b.dataset.go,{replace:true})
  }
}
world.addEventListener('pointermove',e=>{if(e.pointerType==='mouse'&&(e.movementX||e.movementY))hint()})
world.addEventListener('pointerdown',e=>{if(e.target===canvas)hint()})
addEventListener('keydown',e=>{
  if(e.defaultPrevented||bookmark.modal||e.altKey||e.ctrlKey||e.metaKey||!$('notice').hidden)return
  if(e.key==='Escape'&&skies.open){skies.close(true);e.preventDefault();return}
  const source=e.composedPath()[0]
  if(source.closest?.('input,textarea,select,[contenteditable=true],dialog'))return
  if(e.key==='Escape'){
    if(unit==='drawing'&&!mount.firstElementChild?.shadowRoot?.querySelector('dialog[open]'))bookmark.back()
    else if(unit==='info'||unit==='pass')bookmark.back()
    else if(!flight())return
    else if(!$('pick').hidden)select(null)
    else if(bookmark.view==='tour')finish()
    else if(flying())bookmark.back()
  }else if(e.key==='/')bookmark.openMenu('search')
  else if(e.key.toLowerCase()==='m'&&flight())bookmark.openMenu()
  else if(e.key.toLowerCase()==='f'&&flight())fullscreen()
  else if(!flight()||source.closest?.('button,a'))return
  else if(e.key===' '){player?.pause();hint()}
  else if(e.key==='Enter'&&bookmark.view==='home')$('explore').click()
  else if(bookmark.view==='tour'&&/^Arrow(Left|Right)$/.test(e.key)){
    player?.seek(player.playhead+(e.key==='ArrowRight'?2:-2))
    hint()
  }else if(flying()){
    if(e.key==='0'||e.key.toLowerCase()==='r')player?.reset()
    else if(['+','=','-','_'].includes(e.key))player?.manipulate(0,0,'+='.includes(e.key)?1.16:.862)
    else if(e.key.startsWith('Arrow')){
      const direction=bookmark.view==='window'?-1:1
      player?.manipulate((({ArrowLeft:-.031,ArrowRight:.031})[e.key]||0)*direction,({ArrowUp:.03,ArrowDown:-.03})[e.key]||0)
    }
    else return
  }else return
  e.preventDefault()
})
if(globalThis.__FLIGHT_DEBUG__)globalThis.flightQA={bookmark,get player(){return player},get panel(){return active}}
bookmark.begin()
