import {de} from '../lang/core.js'
import {takes,link} from './language.js'
import {preference,parseTake,choiceKey,defaultTake,length} from '../flight/choices.js'
import {icon,setIcon} from '../symbols.js'
import {makeFilms} from './films.js'

const $=id=>document.getElementById(id)
$('home').href=link()
const query=new URLSearchParams(location.search)
const stage=$('stage'),sky=$('sky'),panes=$('panes'),seek=$('seek')
const reduced=matchMedia('(prefers-reduced-motion: reduce)')
const buttons=[],slots=[$('left'),$('right')],rates=[1,.5,.25]
const label=n=>String(n).padStart(2,'0')
const check='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.25" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m4 12 5 5L20 6"/></svg>'
const mark=(el,on)=>el.setAttribute('aria-pressed',String(on))
const last=takes.length-1
let saved=preference()
const current=parseTake(query.get('take'))??saved
const other=parseTake(query.get('with'))
let pair=other!==null&&current!==other,focus=pair&&query.get('focus')==='1'?1:0
let views=pair?[current,other]:[current]
let alternate=other??0
let moving=!reduced.matches,elapsed=moving?0:2.22,rate=0,frame=0,prev=0
let screen,notice,drag,held=false,ready=false,timeout,quality=1,slow=0,fast=0
const controller=new AbortController()
const active=()=>views[focus]
const stepping=(from,dir)=>((from|| (dir>0?0:1))-1+dir+last)%last+1
const rounding=n=>Math.round(1000*n)
seek.max=rounding(length)

function toast(text){
  clearTimeout(notice)
  $('toast').textContent=text
  $('toast').hidden=false
  notice=setTimeout(()=>$('toast').hidden=true,2200)
}
function address(){
  const url=new URL(location.href)
  url.searchParams.set('take',views[0])
  if(pair)url.searchParams.set('with',views[1]);else url.searchParams.delete('with')
  if(pair&&focus)url.searchParams.set('focus',1);else url.searchParams.delete('focus')
  return url.href
}
// WebKit limits history writes. Keep stepping and sharing synchronous, but
// coalesce changes to the address bar when an arrow key is held down.
let addressTimer,lastWrite=-Infinity
function updateAddress(immediate=false){
  clearTimeout(addressTimer)
  const href=address()
  if(href===location.href)return
  const now=performance.now(),due=lastWrite+375-now
  if(!immediate&&due>0){
    addressTimer=setTimeout(updateAddress,Math.ceil(due))
    return
  }
  try{
    history.replaceState(history.state,'',href)
    lastWrite=now
  }catch(error){
    if(error.name!=='SecurityError')throw error
  }
}
function captions(){
  const n=active(),[name,summary]=takes[n]
  $('name').innerHTML=(n?'<small>'+label(n)+'</small>':'')+name
  $('name').title=summary
  document.title=name+(de?' · A380 Startanimationen':' · A380 openings')
  $('watch').href=link(n,true)
  $('watch').setAttribute('aria-label','Watch the full intro with '+name)
  const use=$('use')
  use.innerHTML=n===saved?check+'In use':n?'Use '+label(n):'Use'
  use.classList.toggle('saved',n===saved)
  use.setAttribute('aria-label',n===saved?name+' is your opening':'Use '+name+' as your opening')
  use.title=n===saved?(n===defaultTake?'Default opening':'Saved in this browser'):'Save as this browser’s opening'
  mark($('original'),!n)
  mark($('compare'),pair)
  for(const [i,b] of buttons.entries()){
    mark(b,n===i+1)
    b.classList.toggle('other',pair&&views[1-focus]===i+1)
    b.classList.toggle('chosen',saved===i+1)
  }
  panes.hidden=!pair
  stage.classList.toggle('paired',pair)
  if(pair){
    for(const [i,n] of views.entries()){
      const slot=slots[i]
      slot.innerHTML='<span>'+(n?'<b>'+label(n)+'</b>':'')+takes[n][0]+'</span>'
      slot.setAttribute('aria-label','Select '+takes[n][0]+' for editing')
      mark(slot,i===focus)
    }
  }
  $('share').setAttribute('aria-label',pair?'Copy comparison link':'Copy take link')
  updateAddress()
  wake()
}
function choose(n){
  if(pair&&views[1-focus]===n)focus=1-focus
  else views[focus]=n
  captions()
}
function step(dir){
  let n=stepping(active(),dir)
  if(pair&&views[1-focus]===n)n=stepping(n,dir)
  choose(n)
}
function compare(){
  if(pair){
    alternate=views[1-focus]
    views=[active()]
    focus=0
  }else{
    if(alternate===active())alternate=stepping(active(),1)
    views=[active(),alternate]
    focus=1
  }
  pair=!pair
  captions()
}
function save(){
  const n=active(),name=takes[n][0]
  try{
    if(n===defaultTake)localStorage.removeItem(choiceKey)
    else localStorage.setItem(choiceKey,String(n))
    if(preference()!==n)throw Error()
    saved=n
    captions()
    toast(name+' will play when you explore on this browser.')
  }catch{
    $('home').href=link(n)
    toast('Storage is off. Open Full intro to use this take.')
  }
}
async function share(){
  const href=address()
  try{
    await navigator.clipboard.writeText(href)
    toast(pair?'Comparison link copied':'Take link copied')
  }catch{window.prompt(de?'Link kopieren':'Copy link',href)}
}
function playback(on){
  moving=on
  if(on&&elapsed>=length)elapsed=0
  prev=0
  const label=on?'Pause':'Play'
  setIcon($('play'),label.toLowerCase(),label)
  wake()
}
function replay(){elapsed=0;playback(true)}
function speed(){
  rate=(rate+1)%rates.length
  $('speed').textContent=['1×','½×','¼×'][rate]
  $('speed').setAttribute('aria-label','Playback speed '+rates[rate]+'×')
  prev=0
  wake()
}
function repaint(){
  const ms=rounding(elapsed),p=elapsed/length
  if(+seek.value!==ms)seek.value=ms
  seek.style.setProperty('--pct',(p*100).toFixed(3)+'%')
  const digits=elapsed.toFixed(1).replace('.',de?',':'.')+' s'
  if($('clock').textContent!==digits){
    $('clock').textContent=digits
    seek.setAttribute('aria-valuetext',digits+(de?' von '+String(length).replace('.',','):' of '+length)+' s')
  }
}
function wake(){
  if(!frame&&ready&&!document.hidden)frame=requestAnimationFrame(draw)
}
function draw(now){
  frame=0
  if(!ready||document.hidden)return
  const play=moving&&!held,gap=prev?now-prev:0
  if(play){
    elapsed=(elapsed+Math.min(gap,94)*.001*rates[rate])%length
    // Hysteresis prevents resizing the surface back and forth during the
    // heavier part of a turn. A paused frame always resolves at full size.
    if(gap>0&&gap<155){
      slow=gap>24?slow+1:Math.max(slow-1,0)
      fast=gap<18.5?fast+1:0
      if(slow>=7){quality=Math.max(.63,quality-.115);slow=0}
      if(fast>=90){quality=Math.min(1,quality+.055);fast=0}
    }
  }
  prev=play?now:0
  const stack=pair&&(innerWidth<=innerHeight||stage.clientWidth/stage.clientHeight<1.17)
  stage.classList.toggle('stacked',stack)
  screen.show(views,elapsed,stack,play?quality:1,play,rates[rate])
  const surface=screen.live?sky:$('films')
  const edge=Math.min(length-elapsed,elapsed)
  surface.style.opacity=play&&edge<.08?String(.42+.58*edge/.08):'1'
  repaint()
  if(play)wake()
}

for(const [i,[name,summary]] of takes.slice(1).entries()){
  const b=document.createElement('button'),n=i+1
  b.innerHTML='<b>'+label(n)+'</b><span>'+name+'</span>'
  b.title=name+' · '+summary
  b.setAttribute('aria-label',label(n)+' '+name)
  b.setAttribute('aria-keyshortcuts',n%10)
  b.onclick=()=>choose(n)
  $('list').append(b)
  buttons.push(b)
}
$('use').onclick=save
$('share').onclick=share
for(const id of ['watch','home'])$(id).addEventListener('click',()=>updateAddress(true))
$('original').onclick=()=>choose(0)
$('compare').onclick=compare
$('prev').onclick=()=>step(-1)
$('next').onclick=()=>step(1)
$('play').onclick=()=>playback(!moving)
$('restart').onclick=replay
$('speed').onclick=speed
for(const [i,b] of slots.entries())b.onclick=()=>{if(pair){focus=i;captions()}}
seek.oninput=()=>{elapsed=Number(seek.value)/1000;playback(false)}
stage.onpointerdown=e=>{
  if(!e.isPrimary||e.button!==0||!ready)return
  drag={id:e.pointerId,x:e.clientX,time:elapsed,target:e.target.closest('button')||stage}
  drag.target.setPointerCapture(e.pointerId)
}
stage.onpointermove=e=>{
  if(!drag||drag.id!==e.pointerId)return
  const dx=e.clientX-drag.x
  if(!held&&Math.abs(dx)<6)return
  held=true
  elapsed=Math.max(0,Math.min(length,drag.time+dx*length/drag.target.clientWidth))
  wake()
}
stage.onpointerup=stage.onpointercancel=e=>{
  if(!drag||drag.id!==e.pointerId)return
  if(held)playback(false)
  else if(!pair&&e.type==='pointerup')playback(!moving)
  drag=null;held=false
}
window.addEventListener('keydown',e=>{
  if(e.ctrlKey||e.altKey||e.metaKey||e.target===seek&&e.key.startsWith('Arrow'))return
  const key=e.key.toLowerCase()
  if(key===' '&&e.target.matches('button:focus-visible'))return
  if(key===' ')playback(!moving)
  else if(key==='r')replay()
  else if(key==='c'||key==='escape'&&pair)compare()
  else if(key==='arrowleft'||key==='arrowright')step(key==='arrowleft'?-1:1)
  else if(/^\d$/.test(key))choose(Number(key)||10)
  else return
  e.preventDefault()
})
document.addEventListener('visibilitychange',()=>{
  prev=0
  if(document.hidden){cancelAnimationFrame(frame);frame=0;for(const v of document.querySelectorAll('video'))v.pause()}
  else wake()
})
window.addEventListener('pageshow',()=>{prev=0;saved=preference();captions()})
window.addEventListener('storage',e=>{if(e.key===choiceKey||e.key===null){saved=preference();captions()}})
window.addEventListener('pagehide',e=>{
  clearTimeout(addressTimer)
  if(!e.persisted){controller.abort();screen?.dispose();clearTimeout(timeout)}
})
new ResizeObserver(()=>{prev=0;wake()}).observe(stage)
function loaded(){
  ready=true
  stage.dataset.mode=screen.live?'live':'film'
  stage.classList.add('ready')
  $('status').hidden=true
  prev=0
  wake()
}
function fallback(){
  if(controller.signal.aborted)return
  controller.abort()
  screen?.dispose()
  sky.hidden=true
  screen=makeFilms($('films'),()=>playback(false),()=>{
    ready=false
    $('error').hidden=false
  })
  loaded()
}
function lost(){
  ready=false
  $('status').hidden=false
  clearTimeout(timeout)
  timeout=setTimeout(fallback,4500)
}
function restored(){
  clearTimeout(timeout)
  if(screen?.live&&!controller.signal.aborted)loaded()
}
async function start(){
  captions()
  playback(moving)
  repaint()
  if(query.get('mode')==='film'||!window.WebGL2RenderingContext)return fallback()
  try{
    const {makeScreen}=await import('./screen.js')
    screen=await makeScreen(sky,controller.signal,lost,restored)
    loaded()
  }catch{fallback()}
}
start()
