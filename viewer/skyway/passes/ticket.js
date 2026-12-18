import {encode} from 'uqr'
import {de} from '../lang/core.js'
import {icon} from '../symbols.js'
import {passLink,roster,seated} from './link.js'
import css from './ticket.css'

export const say=(en,ger)=>de?ger:en
export const cabinLabel=cabin=>cabin==='First'?'First Class':cabin
export const deckLabel=deck=>deck==='Main'?say('Main deck','Hauptdeck'):say('Upper deck','Oberdeck')

// Draw the entire symbol locally, including a four-module quiet zone.
function drawCode(canvas,url){
  const {size,data}=encode(url,{ecc:'M',border:4})
  const scale=6
  canvas.width=canvas.height=size*scale
  // Keep the module edges on whole pixels at normal zoom.
  canvas.style.width=size*2+'px'
  const ctx=canvas.getContext('2d')
  ctx.fillStyle='#fff'
  ctx.fillRect(0,0,canvas.width,canvas.height)
  ctx.fillStyle='#051320'
  for(let y=0;y<size;y++)for(let x=0;x<size;x++){
    if(data[y][x])ctx.fillRect(x*scale,y*scale,scale,scale)
  }
}

export function printTicket(host,zoom=false){
  const symbol='<canvas role="img" aria-label="'+say('QR code for the seat link','QR-Code zum Sitzplatz')+'"></canvas>'
  const label=say('Enlarge QR code','QR-Code vergrößern')
  host.innerHTML=`<style>${css}</style>
    <article class="ticket" aria-label="${say('Boarding pass','Bordkarte')}">
      <header class="art">
        <img src="share.jpg" alt="" draggable="false">
        <img src="story/xray.webp" alt="" draggable="false">
        <div><span class="brand">A380 <span>Atlas</span></span>${say('Boarding pass','Bordkarte')}</div>
      </header>
      <dl>
        <div><dt>${say('Passenger','Fluggast')}</dt><dd class="holder"><bdi dir="auto" translate="no"></bdi></dd></div>
        <div><dt>${say('Seat','Sitz')}</dt><dd class="number"></dd></div>
        <div><dt>${say('Cabin','Klasse')}</dt><dd class="cabin"></dd></div>
        <div><dt>Deck</dt><dd class="level"></dd></div>
      </dl>
      <footer>
        <div><span class="registration">${icon('plane')}D-AIMK</span>
          <strong>${say('Virtual flight','Virtueller Flug')}</strong>
          <small>${say('Scan to take your seat','Scannen und Platz nehmen')}</small>
        </div>
        ${zoom?'<button class="symbol" title="'+label+'" aria-label="'+label+'" aria-haspopup="dialog">'+symbol+'</button>':'<div class="symbol">'+symbol+'</div>'}
      </footer>
    </article>`
  const get=selector=>host.querySelector(selector)
  const ticket=get('.ticket'),code=get('canvas'),name=get('bdi')
  let printed
  return pass=>{
    const seat=roster().get(pass.seat)
    ticket.dataset.style=pass.style
    ticket.classList.toggle('blank',!pass.name)
    name.textContent=pass.name||say('Your name','Dein Name')
    name.classList.toggle('long',name.textContent.length>19)
    get('.number').textContent=seat.id
    get('.cabin').textContent=cabinLabel(seat.cabin)
    get('.level').textContent=de?deckLabel(seat.deck):seat.deck
    const url=pass.name?passLink(pass):location.origin+location.pathname+'#'+seated(seat.id)
    if(printed!==url){
      drawCode(code,url)
      printed=url
    }
    return url
  }
}

// The seat loads behind the ticket. No extra tap, page or video.
export function welcome(pass,controller){
  const {signal}=controller
  const el=document.createElement('div')
  el.id='boardingWelcome'
  const root=el.attachShadow({mode:'open'})
  root.innerHTML=`<div class="welcome">
    <h1>${say('Welcome aboard','Willkommen an Bord')}</h1>
    <div role="status"></div>
    <button type="button">${say('Go to seat','Zum Sitz')} ${pass.seat}${icon('next')}</button>
  </div>`
  printTicket(root.querySelector('[role=status]'))(pass)
  document.body.append(el)
  const start=performance.now()
  let ending=false,timeout
  function leave(){
    if(ending)return
    ending=true
    el.classList.add('away')
    clearTimeout(timeout)
    timeout=setTimeout(()=>controller.abort(),360)
  }
  el.addEventListener('click',leave,{signal})
  document.addEventListener('keydown',e=>{
    if(e.key==='Escape'){
      e.preventDefault()
      leave()
    }else if(e.key==='Tab')controller.abort()
  },{signal})
  timeout=setTimeout(leave,5000)
  signal.addEventListener('abort',()=>{clearTimeout(timeout);el.remove()},{once:true})
  return function landed(){
    if(ending)return
    clearTimeout(timeout)
    timeout=setTimeout(leave,1900-(performance.now()-start))
  }
}
