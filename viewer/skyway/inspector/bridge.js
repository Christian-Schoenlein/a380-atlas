// Appended to the inspector entry, in the same scope as its model controls.
// Preserve all original bindings and put the rare commands in a single sheet.
import {localizeInspector, inspectorText, indexInspector} from './skyway/lang/inspector.js'
import {seatScreens} from './skyway/inflight/hardware.js'
import {openCockpit} from './skyway/cockpit/index.js'
import {de as germanDeck} from './skyway/lang/core.js'
const send=(action,value)=>parent.postMessage({app:'A380',action,value},location.origin)
if(parent===window)location.replace('./'+location.hash)
let walkEntry=location.hash.startsWith('#walk')
body.classList.toggle('walkEntry',walkEntry)
const toolsDialog=$('palette'),choice=$('optionGrid')
const operateTitle=germanDeck?'Triebwerke starten':'Start engines'
const flyDeck=btn('flyDeck',()=>send('go','cockpit'),operateTitle)
flyDeck.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" aria-hidden="true"><path d="M12 2.8v8.4M6.7 5.65a8.6 8.6 0 1 0 10.6 0"/></svg>'
flyDeck.append(document.createTextNode(operateTitle))
flyDeck.hidden=true
body.append(flyDeck)
const walkHold=btn('walkHold',()=>startWalk(),'Walk here')
walkHold.append(icon('walk'),el('span'))
walkHold.hidden=true
body.append(walkHold)
let operating,deckPaused=false
function closeCockpit(){
  operating?.dispose()
  operating=null
  body.classList.remove('operating')
}
function syncCockpit(){
  if(location.hash!=='#cockpit'||mode!=='model'||current!=='25-15'||!plane||plane.canvas.dataset.stream!=='complete')return
  if(operating?.model===plane.model)return
  const previous=operating?.session
  closeCockpit()
  body.classList.add('operating')
  try{
    operating=openCockpit(plane,A.items,()=>send('back'),previous,deckPaused)
  }catch(error){
    closeCockpit()
    send('error',error.message)
  }
}
const seatDisplay=seatScreens($('aircraft'),
  ()=>mode==='model'&&!motion&&!ruler.plane&&!plane?.clip?plane:null,
  panel=>{silence();send('display',panel)})
let nearbyDisplay
const displayCommand=btn('displayCommand',()=>{
  if(nearbyDisplay){silence();send('display',nearbyDisplay)}
},'Seat screen')
displayCommand.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><rect x="2" y="4" width="20" height="14" rx="2"/><path d="M8 21h8M10 8l5 3-5 3z"/></svg><span>Seat screen</span>'
const bar=$('navigation').querySelector('.line')
const viewStrip=$('film')
const frameBar=el('div','clock')
const wheel=btn('wheel',()=>toggleStrip(viewStrip.hidden),'Show locations')
wheel.setAttribute('aria-controls','film')
wheel.setAttribute('aria-expanded','false')
wheel.append($('caption'),icon('show'))
frameBar.append($('back'),wheel,$('next'))
const commands=btn('commands',()=>{
  if(toolsDialog.open){toolsDialog.close();return}
  toggleStrip(false)
  nearbyDisplay=seatDisplay.forSeat()
  displayCommand.hidden=!nearbyDisplay
  const eye=mode==='model'&&!plane?.clip&&plane?.eyeline
  vantage.hidden=!eye
  if(eye){
    const look=eye.active&&!eye.pending
    motionLook.setAttribute('aria-pressed',String(look))
    motionFree.setAttribute('aria-pressed',String(!look))
  }
  toolsDialog.showModal()
  toolsDialog.scrollTop=0
},'Tools')
commands.append(icon('controls'),el('span','','Tools'))
commands.setAttribute('aria-haspopup','dialog')
commands.title='Tools'
const gallery=$('grid')
gallery.title='All views'
const trim=$('tools')
$('full').hidden=!document.fullscreenEnabled
bar.replaceChildren(frameBar,gallery,commands)
$('navigation').prepend(viewStrip)
const oldHead=document.querySelector('header')
oldHead.hidden=true
const label=(button,text)=>{
  const mark=button.querySelector('svg')
  button.replaceChildren()
  if(mark)button.append(mark)
  button.append(el('span','',text))
  button.setAttribute('aria-label',text)
}
const commandsByName={
  find:'Find',seat:'Seat map',animate:'Motion',measure:'Measure',clip:'Slice',compare:'Compare',
  reset:'Reset',out:'Zoom out',in:'Zoom in',open:'Save',hide:'Hide controls',help:'Help',full:'Full screen'}
const pickButton=key=>[...$('modes').children].find(b=>b.dataset.mode===key)
for(const [key,text] of [['model','3D model'],['walk','Walk'],['pano','360°'],['photo','Render'],['atlas','Cutaway']]){
  const b=pickButton(key)
  label(b,text)
}
choice.append($('modes'))
choice.append(displayCommand)
for(const [key,text] of Object.entries(commandsByName)){
  const b=key==='help'||key==='find'||key==='full'?$(key):trim.querySelector('#'+key)
  label(b,text)
  choice.append(b)
}
const toolHeader=el('div','toolHeader')
const toolClose=btn('icon',()=>toolsDialog.close(),'Close tools')
toolClose.append(icon('close'))
const vantage=el('div','vantage')
vantage.setAttribute('role','group')
vantage.setAttribute('aria-label','Camera movement')
function cameraButton(name,locked){
  const button=btn('cameraButton',()=>{
    toolsDialog.close()
    if(!locked&&plane.eyeline?.release(()=>plane.request()))return
    plane.eyeline?.set(locked)
    plane.request()
    plane.afterMove(0)
  },name)
  button.textContent=name
  return button
}
const motionLook=cameraButton('Look around',true)
const motionFree=cameraButton('Orbit',false)
vantage.append(motionLook,motionFree)
toolHeader.append(el('h2','','Tools'),vantage,toolClose)
toolsDialog.prepend(toolHeader)
toolsDialog.addEventListener('click',event=>{
  if(event.target!==toolsDialog)return
  const p=toolsDialog.getBoundingClientRect()
  if(event.clientX<p.left||event.clientX>p.right||event.clientY<p.top||event.clientY>p.bottom)toolsDialog.close()
})
choice.addEventListener('click',event=>{
  const button=event.target.closest('button,a')
  if(!button)return
  toolsDialog.close()
},true)
function toggleStrip(show){
  if(!show&&motion)show=true
  viewStrip.hidden=!show
  wheel.setAttribute('aria-expanded',String(show))
  wheel.setAttribute('aria-label',(show?'Hide':'Show')+' locations')
  if(show)requestAnimationFrame(()=>{
    if(!motion)film()
    edges()
  })
}
function updateControls(){
  const title=inspectorText($('shot').dataset.full||$('shot').textContent)
  const cockpit=location.hash==='#cockpit'&&mode==='model'
  const bay=holdFor(current)
  walkHold.hidden=!bay||mode!=='model'||!!walker||!!motion||!!focus
  // Inside and Cutaway retire the control that opened this frame. Give
  // the canvas the first W without requiring a preliminary click or drag.
  if(!walkHold.hidden&&!document.hasFocus()&&window.frameElement&&
      parent.document.activeElement===parent.document.body)$('aircraft').focus({preventScroll:true})
  if(bay){
    const text=inspectorText(bay.id==='01-63'?'Unload & walk':'Walk here')
    walkHold.lastElementChild.textContent=text
    walkHold.setAttribute('aria-label',text)
    walkHold.title=text+' (W)'
  }
  flyDeck.hidden=cockpit||mode!=='model'||!!walker||!!motion||!!focus||!['25-15','25-16'].includes(current)
  if(!walker&&!motion&&title)send('title',{view:outside(location.hash),title:cockpit?operateTitle:title})
  const cls=$('chapter').textContent
  const count=$('ordinal').textContent
  wheel.title=[cls,title,count].filter(Boolean).join(' · ')
  wheel.setAttribute('aria-label',wheel.title+'. '+(viewStrip.hidden?'Show':'Hide')+' locations')
  const compact=!!focus&&mode==='model'&&!fromSeat(focus)
  body.classList.toggle('hasFocus',!!focus&&mode==='model')
  body.classList.toggle('picking',compact)
  label(gallery,mode==='pano'?'360° views':'All views')
  $('grid').hidden=!!motion
  const compare=$('compare')
  if(!compare.hidden){
    compare.title=photo.compare?'Stop comparing':'Compare with exterior'
    label(compare,photo.compare?'Compare off':'Compare')
  }
}
function silence(){
  walker?.idle()
  motion?.stop()
  if(plane?.workshop?.running)$('accessPlay').click()
  if(plane?.assembly?.running)$('splitPlay').click()
  if(plane?.travel?.running||plane?.departure?.running)$('legPlay').click()
  if(plane?.rotor?.running)$('rotate').click()
}
document.addEventListener('visibilitychange',()=>{if(document.hidden)silence()})
const reflectModal=()=>send('clean',toolsDialog.open||layer.open||body.classList.contains('clean'))
const openObserver=new MutationObserver(reflectModal)
for(const dialog of [toolsDialog,layer])openObserver.observe(dialog,{attributes:true,attributeFilter:['open']})
const isPointer=e=>body.classList.toggle('pointer',e.type==='pointerdown')
document.addEventListener('keydown',isPointer,true)
document.addEventListener('pointerdown',isPointer,true)
document.addEventListener('pointerdown',e=>{
  if(!viewStrip.hidden&&!e.target.closest('#navigation'))toggleStrip(false)
})
const original=window.history.replaceState.bind(window.history)
function outside(value){
  value=value.replace(/^#/,'')
  if(value.startsWith('seat/'))return 'isolated/'+value.slice(5)
  if(/^\d\d-\d\d$/.test(value))return 'model/'+value
  return value
}
window.history.replaceState=(state,title,url)=>{
  original(state,title,url)
  send('view',outside(location.hash))
}
function gotoModel(path){
  closeCockpit()
  walkEntry=path.startsWith('walk')
  body.classList.toggle('walkEntry',walkEntry)
  if(toolsDialog.open)toolsDialog.close()
  if(layer.open)layer.close()
  if(body.classList.contains('clean'))hideUI()
  if(walker)endWalk(false)
  if(motion)endMotion(false)
  toggleStrip(false)
  original(null,'','#'+path)
  fromURL()
}
window.addEventListener('message',e=>{
  if(e.origin!==location.origin||e.source!==parent||e.data?.app!=='A380')return
  const {action,value}=e.data
  if(action==='show'){
    try{gotoModel(value.path);send('shown',value.id)}
    catch(error){send('error',error.message)}
  }
  if(action==='suspend'){
    deckPaused=!!value
    operating?.suspend(deckPaused)
  }
  if(action==='suspend'&&value){
    if(plane?.eyeline){
      plane.eyeline.queued=null
      plane.eyeline.approach?.cancel()
    }
    silence()
  }
  if(action==='reading')body.classList.toggle('reading',!!value)
  if(action==='monitor')seatDisplay.apply(value)
})
window.addEventListener('error',e=>{
  if(body.classList.contains('waiting'))send('error',String(e.message))
})
if(globalThis.__FLIGHT_DEBUG__)window.shotQA=shot=>showTitle(shot.label)
if(globalThis.__FLIGHT_DEBUG__)window.modelQA={A,shots,all,partIDs,seatDisplay,get cockpit(){return operating},
  get plane(){return plane},get current(){return current},get focus(){return focus},get mode(){return mode},
  get walker(){return walker},get motion(){return motion},get panel(){return layer},get photo(){return photo}}
localizeInspector(document)
window.addEventListener('pagehide',e=>{if(!e.persisted)closeCockpit()})
fromURL()
send('ready')
