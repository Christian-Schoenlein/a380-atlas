import {icon} from '../symbols.js'
import {defaultSeat,editor,nameLimit,passengerName,passLink,roster,styleOf} from './link.js'
import {printTicket,say,deckLabel,cabinLabel} from './ticket.js'
import {seatPicker} from './picker.js'
import css from './style.css'

export function mountPass(host,{view,draft,onView,onBoard,signal}){
  const root=host.attachShadow({mode:'open'})
  const copyText=say('Copy link','Link kopieren')
  const shareText=say('Share link','Link teilen')
  const canShare=typeof navigator.share==='function'
  root.innerHTML=`<style>${css}</style>
    <div class="workspace">
      <div class="compose">
        <h1>${say('Boarding pass','Bordkarte')}</h1>
        <div class="fields">
          <div class="alert" role="alert" id="invalid" hidden>${say('This pass is incomplete. Make a new one below.','Diese Bordkarte ist unvollständig. Erstelle hier eine neue.')}</div>
          <label for="passenger">${say('Passenger name','Name des Fluggasts')}</label>
          <input id="passenger" type="text" dir="auto" translate="no" autocomplete="off" spellcheck="false"
            autocorrect="off" autocapitalize="words" maxlength="${nameLimit}" enterkeyhint="done" required
            placeholder="${say('Name or nickname','Name oder Spitzname')}" aria-describedby="nameError privacy">
          <div id="nameError" role="alert"></div>
          <label for="seat">${say('Seat','Sitzplatz')}</label>
          <button id="seat" aria-haspopup="dialog">
            <strong></strong><span></span>${icon('down')}
          </button>
        </div>
        <div class="preview">
          <div class="paper"></div>
          <div class="looks" role="group" aria-label="${say('Pass design','Design der Bordkarte')}">
            <button data-look="sunset"><i></i>${say('Sunset','Abendrot')}</button>
            <button data-look="blueprint"><i></i>${say('Blueprint','Blaupause')}</button>
          </div>
        </div>
        <div class="actions">
          <div class="buttons">
            <button id="sharePass">${icon(canShare?'share':'copy')}<span>${canShare?shareText:copyText}</span></button>
            ${canShare?'<button id="copy" aria-label="'+copyText+'" title="'+copyText+'">'+icon('copy')+'</button>':''}
            <button id="board">${say('View seat','Zum Sitz')}${icon('next')}</button>
          </div>
          <p id="privacy">${say('Anyone with the link can see the name.','Wer den Link hat, sieht den Namen.')}</p>
          <p role="status" id="result"></p>
        </div>
      </div>
    </div>
    <dialog id="picker" aria-labelledby="pickTitle"></dialog>
    <dialog id="scan" aria-labelledby="scanTitle">
      <header><h2 id="scanTitle"></h2><button class="round" aria-label="${say('Close','Schließen')}">${icon('close')}</button></header>
      <canvas role="img" aria-label="${say('QR code for the seat link','QR-Code zum Sitzplatz')}"></canvas>
    </dialog>
    <dialog id="manual" aria-labelledby="manualTitle">
      <header><h2 id="manualTitle">${copyText}</h2><button class="round" aria-label="${say('Close','Schließen')}">${icon('close')}</button></header>
      <input type="text" readonly translate="no" aria-label="${say('Pass link','Link zur Bordkarte')}">
      <p>${say('Select and copy the link above.','Markiere und kopiere den Link oben.')}</p>
    </dialog>`
  const $=s=>root.querySelector(s)
  const name=$('#passenger'),error=$('#nameError'),result=$('#result'),privacy=$('#privacy')
  // Reuse the localized notice, including the public URL on builds without an operator file.
  const policy=document.querySelector('body > .legal a:last-child').cloneNode(true)
  policy.hash='boarding-passes'
  privacy.append(' ',policy)
  const manual=$('#manual'),picker=$('#picker'),looks=[...root.querySelectorAll('[data-look]')]
  const scan=$('#scan')
  const print=printTicket($('.paper'),true)
  let seat,style,select,feedback,version=0
  const data=()=>({seat,style,name:passengerName(name.value)})
  function reset(){
    version++
    clearTimeout(feedback)
    result.textContent=''
    privacy.hidden=false
  }
  function refresh(sync){
    reset()
    if(sync)$('#invalid').hidden=true
    const info=roster().get(seat)
    $('#seat strong').textContent=seat
    $('#seat span').textContent=cabinLabel(info.cabin)+' · '+deckLabel(info.deck)
    for(const b of looks)b.setAttribute('aria-pressed',String(style===b.dataset.look))
    $('.workspace').dataset.theme=style
    print(data())
    if(sync)onView(editor({seat,style}))
  }
  function setView(next,previous){
    const [,id,chosen]=next.split('/')
    const target=id?.toUpperCase()
    const valid=roster().has(target)
    seat=valid?target:defaultSeat
    const saved=previous?.seat===seat?previous:null
    style=styleOf(chosen??saved?.style)
    $('#invalid').hidden=!(previous?.invalid||id&&!valid)
    name.value=saved?.name||''
    error.textContent=''
    name.removeAttribute('aria-invalid')
    if(picker.open)picker.close()
    if(scan.open)scan.close()
    if(manual.open)manual.close()
    refresh(false)
  }
  name.oninput=()=>{
    $('#invalid').hidden=true
    error.textContent=''
    name.removeAttribute('aria-invalid')
    reset()
    print(data())
  }
  name.onkeydown=e=>{
    if(e.key==='Enter'&&!e.isComposing){e.preventDefault();name.blur()}
  }
  $('#seat').onclick=()=>{
    select??=seatPicker(picker,id=>{seat=id;refresh(true)})
    select(seat)
  }
  $('.symbol').onclick=()=>{
    const source=$('.symbol canvas'),canvas=$('#scan canvas')
    $('#scanTitle').textContent=say('Seat ','Sitz ')+seat
    canvas.width=canvas.height=source.width
    canvas.getContext('2d').drawImage(source,0,0)
    scan.showModal()
  }
  scan.onclick=e=>{if(e.target===scan||e.target.closest('button,canvas'))scan.close()}
  scan.onclose=()=>{$('#scan canvas').width=0}
  for(const b of looks)b.onclick=()=>{
    style=b.dataset.look
    refresh(true)
  }
  function copied(){
    privacy.hidden=true
    result.textContent=say('Link copied','Link kopiert')
    feedback=setTimeout(reset,2450)
  }
  async function share(native){
    reset()
    const pass=data()
    if(!pass.name){
      name.setAttribute('aria-invalid','true')
      error.textContent=say('Enter a name or nickname.','Gib einen Namen oder Spitznamen ein.')
      name.focus()
      return
    }
    const url=passLink(pass)
    const attempt=version
    const current=()=>!signal.aborted&&attempt===version
    if(native){
      try{
        await navigator.share({title:say('A380 boarding pass','A380-Bordkarte')+' · '+seat,url})
        return
      }catch(e){if(!current()||e.name==='AbortError')return}
    }
    try{
      await navigator.clipboard.writeText(url)
      if(current())copied()
    }catch{
      if(!current())return
      const input=$('#manual input')
      input.value=url
      manual.showModal()
      input.focus()
      input.select()
    }
  }
  $('#sharePass').onclick=()=>share(canShare)
  if(canShare)$('#copy').onclick=()=>share(false)
  $('#manual button').onclick=()=>manual.close()
  manual.onclose=()=>{$('#manual input').value=''}
  $('#manual input').onclick=e=>e.target.select()
  $('#board').onclick=()=>{
    const pass=data()
    onView(editor(pass))
    onBoard(pass)
  }
  setView(view,draft)
  return {setView,dispose(){clearTimeout(feedback)}}
}
