import style from './style.css'
import {t,stations,sections,targetId,controlName,valueText,stepText,waiting,waitingText} from './labels.js'
import {byID,controlValue} from './layout.js'
import {targets} from './targets.js'
import {dials,ranges} from './systems.js'

const icons={
  mute:'<path d="M11 4 5 9H2v6h3l6 5zM16 10l5 5m0-5-5 5"/>',
  sound:'<path d="M11 4 5 9H2v6h3l6 5zM15 8a6 6 0 0 1 0 8m2.8-11.2a10 10 0 0 1 0 14.4"/>',
  expand:'<path d="m6 9 6 6 6-6"/>',
  arrow:'<path d="M4 12h16m-7-7 7 7-7 7"/>',
  check:'<path d="m4 12 5 5L20 6"/>',
  replay:'<path d="M3 11a9 9 0 1 1 2.4 7.1M3 4v7h7"/>',
  aim:'<circle cx="12" cy="12" r="7.5"/><path d="M12 2v3m0 14v3M2 12h3m14 0h3"/><circle cx="12" cy="12" r="1"/>',
  compass:'<circle cx="12" cy="12" r="9"/><path d="m16 8-2 6-6 2 2-6Z"/>',
  minus:'<path d="M5 12h14"/>',
  plus:'<path d="M5 12h14M12 5v14"/>',
  close:'<path d="m6 6 12 12M18 6 6 18"/>'
}
const icon=name=>`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${icons[name]}</svg>`
const text=(el,v)=>{if(el.textContent!==String(v))el.textContent=v}
const name=(el,v)=>{el.title=v;el.setAttribute('aria-label',v)}
const free=t('Free play','Freies Spiel'),guided=t('Guided start','Geführter Start')
const retry=t('Restart','Neu starten'),panels=t('Panels','Instrumente')
const marks=t('Show controls','Schalter markieren'),recenter=t('Center view','Blick zentrieren')
// The existing arrow takes the visitor straight to the affected instrument.
const previews={
  glare:'fcu',consoleLevel:'radio',brightness:'pilots',flood:'deck',domeLevel:'interior',range:'pilots',
  ndMode:'pilots',qnh:'pilots',
  dome:'deck',storm:'deck',lampTest:'electric',landing:'captain',landingR:'captain',turn:'captain',taxi:'captain',nose:'captain',
  wiper:'captain'
}
const prev=t('Decrease','Verringern'),next=t('Increase','Erhöhen')
const hot=t('All four engines running','Alle vier Triebwerke laufen')
const clock=()=>performance.now()

export function interfaceFor(api){
  const host=document.createElement('div')
  host.id='flightDeck'
  host.dataset.noTranslate=''
  const root=host.attachShadow({mode:'open'})
  const {rig,session}=api
  const s=session.state
  const el=id=>root.getElementById(id)
  const life=new AbortController()
  const listen=(target,type,fn)=>target.addEventListener(type,fn,{signal:life.signal})
  let popup='',anchor,until=0,picked
  const actionText=id=>stepText(id)[0]
  const caption=id=>/^(radio|bag|map):/.test(id)?controlName(id):controlName(id)+' · '+valueText(s,id)
  root.innerHTML=`<style>${style}</style>
    <div id="canvas" aria-hidden="true"></div>
    <div id="layer" hidden></div>
    <button id="ring" hidden tabindex="-1"></button>
    <div id="tooltip" class="glass" hidden></div>
    <div id="head" class="glass">
      <button id="mode" aria-haspopup="true" aria-expanded="false"><span id="modeText"></span>${icon('expand')}</button>
      <span class="divider"></span><button id="audio"></button>
    </div>
    <button id="prompt" class="glass" hidden>
      <span id="meter">
        <svg viewBox="0 0 42 42" aria-hidden="true"><circle cx="21" cy="21" r="19"/><circle id="arc" cx="21" cy="21" r="19" pathLength="100"/></svg>
        <span id="ordinal"></span>
      </span>
      <span class="copy" aria-live="polite" aria-atomic="true"><span id="instruction"></span><span id="legend"></span></span>
      <span id="act">${icon('arrow')}</span>
    </button>
    <div id="free" hidden>
      <button id="notice" class="glass" hidden aria-live="polite"></button>
      <button id="rpm" class="glass" hidden aria-label="${stations.instruments}">
        <span>N1 <small>%</small></span>
        ${s.engines.map((_,i)=>`<span class="fan"><small>${i+1}</small><b id="n1-${i}"></b></span>`).join('')}
        ${icon('arrow')}
      </button>
      <div id="selection" class="glass" hidden>
        <button id="dec" aria-label="${prev}">${icon('minus')}</button>
        <div id="readout"><span id="parameter"></span><output id="value"></output></div>
        <input type="range" id="slider" aria-label="${controlName('thrust')}" min="0" max="1" step=".01">
        <button id="inc" aria-label="${next}">${icon('plus')}</button>
        <button id="link" hidden></button>
      </div>
      <div id="bottom">
        <nav class="glass" aria-label="${panels}">${sections.map(([title],i)=>`<button aria-controls="menu" aria-haspopup="true" aria-expanded="false" id="section${i}">${title}</button>`).join('')}</nav>
        <button class="glass" id="marks" aria-label="${marks}" title="${marks}" aria-pressed="true">${icon('aim')}</button>
      </div>
    </div>
    <div id="menu" class="glass" hidden></div>
    <span id="announce" class="sr" role="status"></span>`
  document.body.append(host)
  const prompt=el('prompt'),bar=el('free'),dialog=el('menu')
  const notice=el('notice'),selection=el('selection'),slider=el('slider')
  const rpm=el('rpm')
  rpm.onclick=()=>api.visit('instruments')
  const aim=targets(api,{layer:el('layer'),ring:el('ring'),canvas:el('canvas'),tooltip:el('tooltip'),
    caption,actionText,dismiss:()=>{if(popup)close()}})
  function close(focus=false){
    dialog.hidden=true
    host.removeAttribute('data-popup')
    anchor?.setAttribute('aria-expanded','false')
    if(focus)anchor?.focus({preventScroll:true})
    anchor=null
    popup=''
    aim.block(false)
  }
  function show(where,button,entries){
    if(popup===where)return close(true)
    close()
    aim.idle()
    popup=where
    anchor=button
    anchor.setAttribute('aria-expanded','true')
    aim.block(true)
    host.dataset.popup=where
    const list=entries.map(({word,select,icon:pic,chosen,id})=>{
      const b=document.createElement('button')
      b.innerHTML=`<span>${word}</span>${chosen?icon('check'):pic?icon(pic):''}`
      if(id)b.dataset.option=id
      if(chosen)b.setAttribute('aria-current','true')
      b.onclick=()=>{api.touch();close(true);select()}
      return b
    })
    dialog.replaceChildren(...list)
    dialog.hidden=false
    dialog.scrollTop=0
    if(button.matches(':focus-visible'))list[0]?.focus({preventScroll:true})
  }
  el('mode').onclick=()=>{
    const finished=s.engines.every(e=>e.phase==='run')&&s.mode==='NORM'&&s.power&&s.beacon
    const entries=session.guided||!finished?[{id:'change',word:session.guided?free:guided,icon:'compass',select:()=>api.guided(!session.guided)}]:[]
    if(!session.guided)entries.push({id:'center',word:recenter,icon:'aim',select:api.center})
    entries.push({id:'restart',word:retry,icon:'replay',select:()=>show('confirm',el('mode'),[
      {id:'yes',word:t('Reset to cold & dark','Alles ausschalten'),icon:'replay',select:api.restart},
      {id:'cancel',word:t('Cancel','Abbrechen'),select:()=>{}}
    ])})
    show('top',el('mode'),entries)
  }
  for(const [i,[,choices]] of sections.entries()){
    const b=el('section'+i)
    b.onclick=()=>show('section'+i,b,choices.map(id=>({id,word:stations[id],chosen:id===rig.view,select:()=>api.visit(id)})))
  }
  el('marks').onclick=()=>el('marks').setAttribute('aria-pressed',String(aim.toggle()))
  el('audio').onclick=api.mute
  prompt.onclick=()=>{if(!popup)aim.go();else close()}
  function sound(){
    const b=el('audio')
    b.innerHTML=icon(session.muted?'mute':'sound')
    name(b,session.muted?t('Turn sound on','Ton einschalten'):t('Mute','Stummschalten'))
    b.setAttribute('aria-pressed',String(!session.muted))
  }
  function mode(){
    close()
    sound()
    text(el('modeText'),session.guided?guided:free)
    bar.hidden=session.guided
    prompt.hidden=!session.guided
    el('layer').hidden=session.guided
    host.dataset.mode=session.guided?'guided':'free'
    notice.hidden=true
    selection.hidden=true
    picked=null
  }
  function step(info){
    const {id,index}=info
    const [copy,switchName]=stepText(id)
    host.dataset.step=id
    prompt.dataset.wait=String(waiting(id))
    text(el('ordinal'),String(Math.min(index+1,11)).padStart(2,'0'))
    text(el('instruction'),copy)
    text(el('legend'),waiting(id)?waitingText(s,id):switchName+'  ·  '+stations[info.view])
    el('legend').setAttribute('aria-hidden',String(waiting(id)))
    el('arc').style.strokeDashoffset=String(100-100*index/11)
    prompt.setAttribute('aria-label',copy+' · '+switchName)
    prompt.setAttribute('aria-disabled','true')
    aim.guide()
    if(!api.reduced)el('instruction').animate([{opacity:0,transform:'translateY(4px)'},{opacity:1,transform:'none'}],{duration:280})
  }
  let lit=false
  function update(projection){
    if(!rpm.hidden){
      for(const [i,e] of s.engines.entries()){
        const n=el('n1-'+i)
        const live=s.power&&s.boot===1
        text(n,live?e.n1.toFixed(1):'–')
        n.parentElement.dataset.phase=live?e.phase:'off'
        n.parentElement.style.setProperty('--reading',(live?e.n1:0).toFixed(1)+'%')
      }
    }
    const ready=s.power&&s.boot>=1
    if(projection||session.guided||ready!==lit)aim.update()
    lit=ready
    if(session.guided){
      const {id,progress}=api.step,wait=waiting(id)
      const disabled=!api.ready||wait
      if(prompt.getAttribute('aria-disabled')!==String(disabled))prompt.setAttribute('aria-disabled',String(disabled))
      if(wait){
        const pct=Math.max(0,Math.min(1,progress))
        el('arc').style.strokeDashoffset=String(100*(1-pct))
        text(el('ordinal'),Math.floor(pct*100)+'%')
        text(el('legend'),waitingText(s,id))
      }
    }else if(!notice.hidden&&until&&clock()>until)notice.hidden=true
  }
  function flash(label,go,ms=2300){
    // Replace the previous arrow too, even when a key repeats its message.
    notice.textContent=label
    notice.hidden=false
    notice.onclick=go?()=>{notice.hidden=true;go()}:()=>{notice.hidden=true}
    notice.dataset.action=String(!!go)
    if(go)notice.insertAdjacentHTML('beforeend',icon('arrow'))
    until=ms?clock()+ms:0
    if(!api.reduced)notice.animate([{opacity:0,transform:'translateY(4px)'},{opacity:1,transform:'none'}],{duration:180})
  }
  function successMessage(){
    flash(hot,()=>api.visit('thrust'),4600)
    notice.insertAdjacentHTML('afterbegin',icon('check'))
  }
  function station(id){
    delete host.dataset.step
    close()
    if(session.guided)return
    if(host.dataset.mode!=='free')mode()
    host.dataset.view=id
    rpm.hidden=id!=='thrust'&&id!=='engines'
    notice.hidden=true
    picked=null
    selection.hidden=true
    for(const [i,[,views]] of sections.entries()){
      const b=el('section'+i)
      b.setAttribute('aria-pressed',String(views.includes(id)))
    }
    aim.station()
    text(el('announce'),stations[id])
    if(!s.power&&(id==='ois'||sections[3][1].includes(id))){
      flash(stepText('ext1')[0],()=>api.visit('electric'),4400)
    }else if(id==='thrust')readout('thrust')
    else if(id==='radio')flash(t('Left swaps · Right selects · Enter six digits','Links tauschen · Rechts wählen · Sechs Ziffern'),null,5200)
    else if(id==='system')flash(t('Tap the display to change pages','Anzeige antippen zum Blättern'),null,3200)
  }
  function readout(id){
    picked=id
    const thrust=id.startsWith('thrust')
    text(el('parameter'),controlName(id))
    text(el('value'),valueText(s,id))
    const [a,b,step]=thrust?[0,1,.01]:dials[id]
    slider.min=String(a);slider.max=String(b);slider.step=String(step)
    slider.value=String(id==='thrust'?s.engines[0].thrust:id==='range'?ranges.indexOf(s.range):controlValue(s,id))
    slider.setAttribute('aria-label',controlName(id))
    slider.setAttribute('aria-valuetext',valueText(s,id))
    slider.style.setProperty('--pos',(Number(slider.value)-a)/(b-a)*100+'%')
    const link=el('link')
    link.hidden=!thrust&&!previews[id]
    if(thrust){
      link.textContent=id==='thrust'?t('Idle','Leerlauf'):t('All','Alle')
      name(link,link.textContent)
    }else if(!link.hidden){
      link.innerHTML=icon('arrow')
      name(link,id==='wiper'?t('Right windscreen','Rechte Frontscheibe'):stations[previews[id]])
    }
    selection.hidden=false
    notice.hidden=true
  }
  el('link').onclick=()=>{
    if(previews[picked]){
      const detail=picked==='wiper'?'right':picked==='qnh'?'PFD':picked==='ndMode'||picked==='range'?'ND':false
      api.visit(previews[picked],detail)
    }
    else if(picked==='thrust')api.action('thrust',0)
    else readout('thrust')
  }
  el('dec').onclick=()=>api.increment(picked,-1)
  el('inc').onclick=()=>api.increment(picked,1)
  slider.oninput=()=>api.action(picked,Number(slider.value))
  function feedback(id){
    if(id.startsWith('thrust')||Object.hasOwn(dials,id))return readout(id)
    selection.hidden=true
    picked=null
    if(id.startsWith('map:')||id.startsWith('bag:')){
      notice.hidden=true
      text(el('announce'),controlName(id))
      if(id==='map:EXIT')api.visit('deck')
      if(id==='bag:AIRPORT')flash(stations.airport,()=>api.visit('airport'))
    }else if(id.startsWith('nd:')){
      flash(caption(id),()=>api.visit('pilots',id==='nd:LS'?'PFD':'ND'))
    }else if(id==='washer'){
      flash(controlName(id),()=>api.visit('captain',true),3400)
    }else if(id.startsWith('radio:')){
      const {selected,input,standby}=s.radio
      flash('VHF '+(selected+1)+' · STBY  '+(input||standby[selected]),null,1200)
    }else if(id.startsWith('sd:')||id==='nextPage'){
      flash(s.page,rig.view==='system'?null:()=>api.visit('system'))
    }else{
      const where=previews[id]||(id.startsWith('eng')?'instruments':id==='apu'||id==='bleed'||id==='start'||id.startsWith('ext')?'system':null)
      flash(caption(id),where?()=>api.visit(where,id==='landingR'?'right':where==='captain'):null)
    }
  }
  function blocked(id){
    const item=byID.get(targetId(id))
    const label=id==='coast'?t('Wait for spool-down','Auslaufen abwarten'):actionText(id)
    flash(label,item?()=>api.visit(item.view):null,4100)
  }
  listen(window,'keydown',e=>{
    if(e.ctrlKey||e.altKey||e.metaKey||e.defaultPrevented)return
    const key=e.key,active=root.activeElement
    if(key==='Escape'){
      e.preventDefault()
      if(popup)close(true)
      else if(!session.guided&&rig.view!=='deck')api.visit('deck')
      else api.back()
    }else if(popup){
      const buttons=[...dialog.children],i=buttons.indexOf(active)
      if(['ArrowDown','ArrowUp','Tab'].includes(key)){
        e.preventDefault()
        const delta=key==='ArrowUp'||e.shiftKey?-1:1
        buttons[(i+buttons.length+delta)%buttons.length]?.focus()
      }
    }else if(!session.guided&&rig.view==='radio'&&api.ready&&/^(\d|Backspace|Delete)$/.test(key)){
      e.preventDefault()
      api.action('radio:'+(key==='Backspace'?'erase':key==='Delete'?'clear':key))
    }else if(!active||active===host){
      if(session.guided&&['Enter',' '].includes(key)&&!e.repeat){e.preventDefault();aim.go()}
      if(!session.guided&&key.toLowerCase()==='r')api.center()
      if(!session.guided&&['ArrowUp','ArrowDown','ArrowLeft','ArrowRight'].includes(key)){
        e.preventDefault()
        rig.turn(key==='ArrowLeft'?50:key==='ArrowRight'?-50:0,key==='ArrowUp'?50:key==='ArrowDown'?-50:0)
      }
    }
  })
  return {mode,step,update,station,sound,feedback,blocked,close,success:successMessage,
    idle(){aim.idle();close()},
    dispose(){life.abort();host.remove()}
  }
}
