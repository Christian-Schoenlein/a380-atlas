import {roster} from './link.js'
import {say,cabinLabel,deckLabel} from './ticket.js'
import {icon} from '../symbols.js'

// These are the seat columns and aisles of each cabin. Only actual seats
// become buttons, so e.g. 75B stays in the second column when 75A is absent.
const columns={
  First:'A DG K', Business:'AC DG HK',
  'Premium Economy':'AC DEFG HK', Economy:'ABC DEFG HJK'
}

export function seatPicker(dialog,choose){
  dialog.innerHTML=`
    <header>
      <h2 id="pickTitle">${say('Choose a seat','Sitz wählen')}</h2>
      <button class="round" id="closePicker" aria-label="${say('Close','Schließen')}">${icon('close')}</button>
    </header>
    <form class="find" autocomplete="off" novalidate>
      <label>${icon('search')}<input type="text" inputmode="text" enterkeyhint="go" autocomplete="off"
        spellcheck="false" autocapitalize="characters" autocorrect="off" maxlength="8"
        placeholder="${say('Seat number, e.g. 71A','Sitznummer, z. B. 71A')}"
        aria-label="${say('Seat number','Sitznummer')}" aria-describedby="seatError"></label>
      <button class="round" aria-label="${say('Use this seat','Diesen Sitz wählen')}">${icon('next')}</button>
    </form>
    <div id="seatError" role="alert"></div>
    <div class="decks" role="group" aria-label="Deck">
      ${['Main','Upper'].map(v=>'<button data-deck="'+v+'">'+deckLabel(v)+'</button>').join('')}
    </div>
    <div class="map"></div>`
  const $=s=>dialog.querySelector(s)
  const map=$('.map'),input=$('input'),error=$('#seatError')
  const seats=roster(),buttons=new Map()
  const decks=[...dialog.querySelectorAll('[data-deck]')]
  let deck,current,cursor

  function mark(btn){
    if(cursor){
      cursor.tabIndex=-1
      cursor.removeAttribute('data-point')
    }
    cursor=btn
    btn.tabIndex=0
    btn.toggleAttribute('data-point',!!input.value)
  }
  function show(next){
    if(deck===next)return
    deck=next
    for(const b of decks)b.setAttribute('aria-pressed',String(b.dataset.deck===deck))
    const fragment=document.createDocumentFragment()
    buttons.clear()
    let last,row,cabin,layout
    for(const seat of seats.values()){
      if(seat.deck!==deck)continue
      if(last?.cabin!==seat.cabin){
        cabin=document.createElement('section')
        const title=document.createElement('h3')
        title.textContent=cabinLabel(seat.cabin)
        cabin.append(title)
        fragment.append(cabin)
      }
      if(last?.number!==seat.number){
        row=document.createElement('div')
        row.className='seat-row'
        layout=seat.number===99?'AC DEG HK':deck==='Upper'&&seat.cabin==='Economy'?'AC DEFG HK':columns[seat.cabin]
        row.style.setProperty('--places',layout.length)
        for(let i=0;i<layout.length;i++)if(layout[i]===' '){
          const n=document.createElement('span')
          n.setAttribute('aria-hidden','true')
          n.style.gridColumn=i+1
          n.textContent=seat.number
          row.append(n)
        }
        cabin.append(row)
      }
      const b=document.createElement('button')
      b.dataset.seat=seat.id
      b.textContent=seat.letter
      b.style.gridColumn=layout.indexOf(seat.letter)+1
      b.setAttribute('aria-pressed',String(seat.id===current))
      b.setAttribute('aria-label',seat.id+' · '+cabinLabel(seat.cabin)+' · '+deckLabel(seat.deck))
      b.tabIndex=-1
      buttons.set(seat.id,b)
      row.append(b)
      last=seat
    }
    map.replaceChildren(fragment)
    map.scrollTop=0
    mark(buttons.get(current)||buttons.values().next().value)
  }
  function reveal(btn){
    mark(btn)
    const box=btn.getBoundingClientRect(),area=map.getBoundingClientRect()
    map.scrollTop+=box.top-area.top+(box.height-area.height)/2
  }
  function select(id){
    if(!seats.has(id))return
    dialog.close()
    choose(id)
  }
  function clear(){
    input.value=''
    input.removeAttribute('aria-invalid')
    error.textContent=''
    cursor?.removeAttribute('data-point')
  }
  function candidate(){
    return input.value.toUpperCase().replace(/\s+/g,'')
  }
  input.oninput=()=>{
    error.textContent=''
    input.removeAttribute('aria-invalid')
    cursor?.removeAttribute('data-point')
    const seat=seats.get(candidate())
    if(seat){
      show(seat.deck)
      reveal(buttons.get(seat.id))
    }
  }
  input.onkeydown=e=>{
    if(e.key==='ArrowDown'){e.preventDefault();cursor.focus()}
  }
  $('form').onsubmit=e=>{
    e.preventDefault()
    const value=candidate()
    if(seats.has(value))return select(value)
    input.setAttribute('aria-invalid','true')
    error.textContent=say('Enter a seat on the map, like 71A.','Wähle einen Sitz aus dem Plan, z. B. 71A.')
    input.focus()
  }
  for(const tab of decks)tab.onclick=()=>{
    clear()
    show(tab.dataset.deck)
    if(buttons.has(current))reveal(buttons.get(current))
  }
  map.onclick=e=>{
    const seat=e.target.closest('button[data-seat]')
    if(seat)select(seat.dataset.seat)
  }
  map.onkeydown=e=>{
    const b=e.target.closest('button[data-seat]')
    if(!b||!['ArrowRight','ArrowLeft','ArrowUp','ArrowDown','Home','End'].includes(e.key))return
    e.preventDefault()
    const all=[...buttons.values()]
    let next
    if(e.key==='Home'||e.key==='End')next=all.at(e.key==='Home'?0:-1)
    else if(e.key==='ArrowRight'||e.key==='ArrowLeft')next=all[all.indexOf(b)+(e.key==='ArrowRight'?1:-1)]
    else{
      const rows=[...map.querySelectorAll('.seat-row')]
      const row=rows[rows.indexOf(b.parentNode)+(e.key==='ArrowDown'?1:-1)]
      const distance=el=>Math.abs(el.offsetLeft+el.offsetWidth/2-b.offsetLeft-b.offsetWidth/2)
      if(row)next=[...row.querySelectorAll('button')].sort((a,b)=>distance(a)-distance(b))[0]
    }
    if(!next)return
    clear()
    mark(next)
    next.focus({preventScroll:true})
    next.scrollIntoView({block:'nearest'})
  }
  $('#closePicker').onclick=()=>dialog.close()
  dialog.onclick=e=>{
    if(e.target!==dialog)return
    const box=dialog.getBoundingClientRect()
    if(e.clientX<box.left||e.clientX>box.right||e.clientY<box.top||e.clientY>box.bottom)dialog.close()
  }
  return id=>{
    clear()
    current=id
    deck=null
    show(seats.get(id).deck)
    dialog.showModal()
    reveal(buttons.get(id))
  }
}
