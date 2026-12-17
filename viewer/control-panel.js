import {A} from './library.js'
import {doors,doorNames,gearNames,motionShots} from './motion.js'
import {icon} from './icons.js'
const $=id=>document.getElementById(id)
const node=(tag,text='')=>{const el=document.createElement(tag);el.textContent=text;return el}
const pad=x=>String(x).padStart(2,'0')
const fans=[1,2,3,4].map(n=>'Fan '+n)
const passenger=doors.filter(id=>!id.startsWith('C'))
const cargo=doors.filter(id=>id.startsWith('C'))
const inner=[1,2,3,4].map(n=>'E'+n+' fan doors')
const aft=[1,2,3,4].map(n=>'E'+n+' aft cowls')
const shortNames=['Aircraft','Main entry','Freight','Bulk hold','Steering','Thrust','Fan blades','Sidestick','Ailerons','Tail','Slats','Flaps','Spoilers','Wing','Fan cowls','Fan case','Reversers','Exhaust','Nacelles','On stand','Lockers','Economy','Shades','Premium','Lunch','Porcelain','First dining','First bed','Business bed','Radome','Weather array','Antenna drive','Nose bay','Wing doors','Body doors','Tail panels','Under the tail','APU intake','Full aircraft']
export function updatePanel(m,full,strip,edges,scrollMode) {
  const box=$('dials'),i=m.index
  const shot=motionShots[i]
  function selector(label,choices,value,fn){
    const row=node('label')
    row.className='selector'
    const select=node('select')
    select.setAttribute('aria-label',label)
    for(const [key,caption] of choices){
      const o=node('option',caption);o.value=key;o.selected=String(key)===String(value)
      select.append(o)
    }
    select.addEventListener('change',()=>fn(select.value))
    row.append(node('span',label),select);box.append(row)
  }
  function dial(label,keys,unit='%'){
    if(typeof keys==='string')keys=[keys]
    const row=node('label');row.className='dial'
    const slide=node('input')
    slide.type='range';slide.step='.001';slide.min=A.motion.keys[keys[0]][0]
    slide.max=A.motion.keys[keys[0]][1]
    if(unit==='°')slide.min=0
    slide.setAttribute('aria-label',label);slide.dataset.channel=keys[0]
    slide.addEventListener('input',()=>m.adjust(keys,+slide.value))
    const out=node('output')
    row.append(node('span',label),slide,out)
    row.redraw=()=>{
      const v=keys.reduce((s,k)=>s+m.values[k],0)/keys.length
      slide.value=String(v)
      const actual=m.airframe?keys.reduce((s,k)=>s+m.airframe.opening(k,m.values),0)/keys.length:v
      const clipped=actual<v-.001
      const display=Math.round(actual*(unit==='°'?360:100))+unit
      out.textContent=display
      row.title=clipped?'Reduce High lift to open the panels further.':''
      out.style.color=clipped?'#ffc069':''
      slide.setAttribute('aria-valuetext',display+(clipped?' limited by wing clearance':''))
    }
    box.append(row)
  }
  if(full){
    $('chapter').textContent='Moving parts'
    $('shot').textContent=[1,2,3].includes(i)?doorNames(m.door):shot.name
    $('ordinal').textContent=pad(i+1)+' / '+pad(motionShots.length)
    document.title=$('shot').textContent+' • A380'
    if(strip.dataset.kind!=='motion'){
      strip.replaceChildren()
      for(const [j,c] of motionShots.entries()){
        const btn=node('button');btn.className='card';btn.title=c.name
        btn.setAttribute('aria-label',c.name);btn.dataset.id=c.id
        const thumb=node('img');thumb.draggable=false;thumb.alt=''
        if(c.thumb)thumb.src=c.thumb
        const caption=node('span',shortNames[j]);caption.className='caption'
        btn.append(thumb,caption);strip.append(btn)
        btn.addEventListener('click',()=>m.move(j))
      }
      strip.dataset.kind='motion'
    }
    for(const [j,b] of [...strip.children].entries()){
      b.setAttribute('aria-current',String(i===j))
      if(i===j){
        const x=b.offsetLeft-strip.scrollLeft
        if(x<40||x+b.offsetWidth>strip.clientWidth-37)
          strip.scrollTo({left:b.offsetLeft-strip.clientWidth*.44,behavior:scrollMode()})
      }
    }
    edges()
    box.replaceChildren()
    if([1,2,3].includes(i)){
      selector('Door',doors.map(d=>[d,d+' · '+doorNames(d)]),m.door,v=>{
        m.door=v;m.move(v==='C3'?3:v.startsWith('C')?2:1,false,true)
      })
      dial('Opening',m.door)
      dial('All entries',passenger);dial('All freight',cargo)
    }else if([6,14,15,16,17,18].includes(i)){
      const n=m.engine
      selector('Engine',[1,2,3,4].map(x=>[x,'E'+x+' · '+gearNames(x)]),n,j=>{
        m.engine=+j
        m.move([16,17].includes(i)?[1,4].includes(+j)?17:16:i,false,true)
      })
      if(i===6&&m.airframe){
        dial('Fan angle','Fan '+n,'°')
        dial('IP angle','IP '+n,'°')
        dial('HP angle','HP '+n,'°')
      }else{
        dial('Fan angle','Fan '+n,'°')
        dial('Fan cowls','E'+n+' fan doors')
        dial([1,4].includes(n)?'Exhaust':'Reversers','E'+n+' aft cowls')
      }
    }else if(i>=29&&i<=31){
      dial('Radome','Radome');dial('Sweep','Weather antenna');dial('Tilt','Weather tilt')
    }else if(i>=32&&i<=34){
      dial('Nose gear','Nose gear doors');dial('Wing gear','Wing gear doors')
      dial('Body gear','Body gear doors')
    }else if(i>=35&&i<=37){
      dial('Tail doors','APU doors');dial('Air intake','APU intake')
    }else if(i===38){
      dial('All panels',A.workshop.channels.filter(k=>!k.startsWith('Weather')))
      dial('All entries',passenger);dial('All freight',cargo)
    }else if(i===4){
      dial('Steering','Steering');dial('Entry doors',passenger)
    }else if(i===5){
      dial('Thrust','Thrust');dial('Flap lever','High lift');dial('Speedbrake','Spoilers')
    }else if([7,9].includes(i)){
      dial('Pitch','Elevator');dial('Roll','Ailerons');dial('Rudder','Rudder')
    }else if(i===20){
      dial('Main deck','Main bins');dial('Upper deck','Upper bins')
    }else if(i===22){
      dial('Main deck','Main shades');dial('Upper deck','Upper shades')
    }else if(i===21||i===23){
      dial('Table',i===21?'Economy trays':'Premium trays')
      dial('Shades','Main shades');dial('Lockers','Main bins')
    }else if(i===24||i===25||i===26){
      dial('Service','Cabin service')
      if(i!==26)dial('Shades','Main shades')
    }else if(i===27||i===28){
      dial(i===27?'First':'Business',i===27?'First beds':'Business beds')
      dial('Shades','Upper shades');dial('Lockers','Upper bins')
    }else if(i===19){
      dial('Fans',fans,'°')
      if(m.airframe){dial('IP rate','IP speed');dial('HP rate','HP speed')}
      else{dial('Fan cowls',inner);dial('Aft cowls',aft)}
    }else{
      dial('High lift','High lift');dial('Spoilers','Spoilers')
      if(i===0)dial('All entries',passenger)
      else dial('Ailerons','Ailerons')
    }
    document.body.dataset.motionView=shot.id
    $('seekDemo').max=String(A.motion.frames)
  }
  for(const row of box.children)row.redraw?.()
  if($('playDemo').getAttribute('aria-pressed')!==String(m.running)){
    $('playDemo').setAttribute('aria-pressed',String(m.running))
    $('playDemo').replaceChildren(icon(m.running?'pause':'play'),document.createTextNode(m.running?'Pause':'Play tour'))
  }
  const elapsed=Math.floor((m.sample-1)/A.motion.fps)
  $('demoTime').textContent=Math.floor(elapsed/60)+':'+pad(elapsed%60)
  $('seekDemo').value=String(Math.round(m.sample))
}
