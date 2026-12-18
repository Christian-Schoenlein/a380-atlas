import {de,lang} from './lang/core.js'
import {german,loadCatalogue,switchLanguage} from './lang/site.js'
import {directory,labels} from './destinations.js'
import {icon,setIcon} from './symbols.js'

const thumb=k=>k?(/^\d\d-\d\d$/.test(k)?'cinema/thumb/':k==='build'||k==='trailer'?'story/':'covers/')+k+'.webp':null
const destination=view=>view==='build'?'behind-the-build.html?lang='+lang:'#'+view
const normal=t=>t.toLowerCase().replaceAll('ß','ss').normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^a-z0-9]+/g,' ').trim()
const aliases = {
  'Full model':'Flugzeug Flugplatz Flughafen Modell', 'Cutaway':'Schnittbild Innenansicht',
  Assembly:'Explosionszeichnung zerlegen', 'Flight deck':'Pilot Kapitän Flugdeck',
  'Cabin walk':'Kabine Rundgang', 'Open engine':'Motor Turbine', 'Cross sections':'Schnittbilder Scanner',
  'Seat map':'Sitzplatz Sitzplätze Plätze', 'Forward stairs':'Treppe vorne', 'Rear stairs':'Wendeltreppe hinten',
  Washroom:'WC Toilette Bad', Galley:'Küche Kaffee', 'Crew rest':'Schlafraum Besatzung Bett',
  'Cargo hold':'Gepäck Koffer Fracht', 'Landing gear':'Räder Reifen', Wing:'Flügel Tragflügel',
  Cooling:'Klimaanlage', Drawings:'Bauplan Seitenansicht', About:'Quellen Informationen Downloads'
}
function prepared(rows,translate){
  return rows.map(([view,name,tag,card,hints])=>{
    const title=translate(name),subtitle=translate(tag)
    const words=[name,tag,hints,view,title,subtitle,aliases[name]].join(' ')
    const full=normal(/[äöü]/i.test(words)?words+' '+words.replace(/([äöü])/gi,'$1e'):words)
    return {view,name:de?title:name,tag:de?subtitle:tag,card,full,keys:[normal(name),normal(title)]}
  })
}
const destinations=prepared(Object.values(directory).flat().map(([name,view,card,hints])=>[view,name,'',card,hints]),german)
const button=(id,key,name)=>'<button type="button" class="round glass" id="'+id+'" aria-label="'+name+'" title="'+name+'">'+icon(key)+'</button>'
let data
async function index(){
  if(!data)data=(async()=>{
    const [r,translate]=await Promise.all([fetch('find.bin'),loadCatalogue()])
    if(!r.ok)throw Error('Missing index')
    const result=r.body&&typeof DecompressionStream==='function'
      ?await new Response(r.body.pipeThrough(new DecompressionStream('deflate'))).text()
      :new TextDecoder().decode((await import('fflate')).unzlibSync(new Uint8Array(await r.arrayBuffer())))
    return prepared(JSON.parse(result),translate)
  })().catch(e=>{data=null;throw e})
  return data
}

export function mountDirectory(dlg,{navigate,exit,share,fullscreen}){
  dlg.innerHTML=`<div class="dir-head">
    <div class="left controls">`+button('tohome','home','Home')+`
      <div class="language glass" role="group" aria-label="${de?'Sprache':'Language'}" data-no-translate>
        <button type="button" lang="en" aria-label="English" title="English" aria-pressed="${lang==='en'}">EN</button>
        <button type="button" lang="de" aria-label="Deutsch" title="Deutsch" aria-pressed="${lang==='de'}">DE</button>
      </div>
      <button id="createPass" class="glass pill" title="Boarding pass" aria-label="Boarding pass">${icon('ticket')}<span>Boarding pass</span></button>
    </div>
    <div class="right controls">`+button('share','share','Share view')+button('full','full','Full screen')+
    button('find','search','Search')+button('cancel','close','Close')+`</div>
    <div id="tabs" role="group" aria-label="Browse views"></div>
    <form id="lookup" role="search" hidden>`+icon('search')+`
      <input type="search" enterkeyhint="go" autocomplete="off" autocapitalize="off" spellcheck="false"
        placeholder="Find a view, seat or part" aria-label="Find a view, seat or part">
    </form>
  </div>
  <div id="shelves" tabindex="-1">
    <div id="cards"></div>
    <div id="matches" hidden></div>
  </div>`
  dlg.append(document.querySelector('body > .legal').cloneNode(true))
  const get=id=>dlg.querySelector('#'+id)
  const tabs=get('tabs'),cards=get('cards'),shelves=get('shelves'),matches=get('matches')
  const lookup=get('lookup'),field=lookup.querySelector('input'),find=get('find')
  const buttons=[]
  let section='highlights',catalog=[],retry=false,quick=false,revision=0
  const switchTab=key=>{
    section=key
    for(const b of tabs.children)b.setAttribute('aria-pressed',String(b.value===key))
    cards.replaceChildren()
    const seen=new Set()
    for(const [name,view,k] of directory[key]){
      if(seen.has(view))continue
      const tile=document.createElement('a')
      tile.className='card'
      tile.href=destination(view)
      tile.dataset.view=view
      const img=new Image()
      img.alt=''
      img.draggable=false
      img.decoding='async'
      img.loading=seen.size<8?'eager':'lazy'
      const title=document.createElement('strong')
      tile.append(img,title)
      if(key==='cabin'&&view==='cockpit'){
        tile.classList.add('cockpit-feature')
        img.src=thumb('cockpit')
        title.textContent='Interactive cockpit'
        const action=document.createElement('span')
        action.textContent=name
        action.insertAdjacentHTML('beforeend',icon('next'))
        tile.append(action)
      }else{
        img.src=thumb(k)
        title.textContent=name
      }
      cards.append(tile)
      seen.add(view)
    }
    shelves.scrollTop=0
  }
  for(const [key,name] of Object.entries(labels)){
    const b=document.createElement('button')
    b.type='button'
    b.value=key
    b.textContent=name
    b.onclick=()=>switchTab(key)
    tabs.append(b)
    buttons.push(b)
  }
  function search(through=0){
    const value=normal(field.value).replace(/^sitzplatz\b/,'sitz').replace(/^(\d+) ([a-z])$/,'$1$2')
    const terms=value.split(' ')
    matches.replaceChildren()
    const found=new Set()
    const rank=[]
    for(const row of (value?destinations.concat(catalog):destinations)){
      if(!terms.every(q=>row.full.includes(q))||found.has(row.view))continue
      const score=row.keys.includes(value)||row.view==='sit/'+value.toUpperCase()?0:
        row.keys.some(k=>k.startsWith(value))?1:row.keys.some(k=>k.includes(value))?2:row.full.includes(value)?3:4
      rank.push([score,row])
      found.add(row.view)
    }
    const rows=rank.sort((a,b)=>a[0]-b[0]).map(b=>b[1])
    let from=0
    function more(){
      const dom=document.createDocumentFragment()
      for(const row of rows.slice(from,from+56)){
        const link=document.createElement('a')
        link.dataset.view=row.view
        link.href=destination(row.view)
        if(row.card){
          const image=new Image()
          image.alt=''
          image.loading='lazy'
          image.src=thumb(row.card)
          link.append(image)
        }else link.innerHTML='<i>'+icon('cube')+'</i>'
        const word=document.createElement('span')
        word.dataset.noTranslate=''
        word.textContent=row.name
        if(row.tag){
          const note=document.createElement('small')
          note.textContent=row.tag
          word.append(note)
        }
        link.append(word)
        link.insertAdjacentHTML('beforeend',icon('right'))
        dom.append(link)
      }
      from+=56
      if(from<rows.length){
        const moreButton=document.createElement('button')
        moreButton.className='glass pill'
        moreButton.textContent='Show more'
        moreButton.onclick=()=>{moreButton.remove();more()}
        dom.append(moreButton)
      }
      matches.append(dom)
    }
    do{
      matches.querySelector('button')?.remove()
      more()
    }while(from<through&&from<rows.length)
    if(!rows.length){
      const empty=document.createElement('p')
      empty.textContent=retry?'Search is unavailable. Try again.':catalog.length?'No matching seats, views or parts.':'Searching…'
      matches.append(empty)
    }
    shelves.scrollTop=0
  }
  function restore(shelf){
    if(!shelf)return
    if(shelf.fromPass)get('createPass').focus({preventScroll:true})
    const list=quick?matches:cards
    const result=Array.from(list.querySelectorAll('a')).find(a=>a.dataset.view===shelf.selected)
    if(result)result.focus({preventScroll:true})
    shelves.scrollTop=shelf.scroll
    if(result&&(shelf.width!==shelves.clientWidth||shelf.height!==shelves.clientHeight)){
      // Respect the saved position unless a rotation changed the grid.
      const box=result.getBoundingClientRect(),area=shelves.getBoundingClientRect()
      if(box.top<area.top-1||box.bottom>area.bottom+1)result.scrollIntoView({block:'nearest'})
    }
  }
  const toggleSearch=(state,shelf)=>{
    const request=++revision
    quick=state
    dlg.classList.toggle('searching',state)
    tabs.hidden=cards.hidden=state
    lookup.hidden=matches.hidden=!state
    get('share').hidden=state
    get('createPass').hidden=state
    get('full').hidden=state||!document.fullscreenEnabled
    setIcon(find,state?'back':'search',state?'Browse':'Search')
    if(state){
      field.value=shelf?.query||''
      if(!shelf)field.focus({preventScroll:true})
      retry=false
      search(shelf?.count)
      if(catalog.length)return restore(shelf)
      const fill=()=>{
        if(request!==revision||!dlg.open)return
        const saved=field.value===shelf?.query?shelf:null
        search(saved?.count)
        restore(saved)
      }
      index().then(list=>{catalog=list;fill()}).catch(()=>{retry=true;fill()})
    }else{
      shelves.scrollTop=0
      if(document.activeElement===field)buttons[0].focus()
    }
  }
  const home=get('tohome')
  home.onclick=()=>navigate('home')
  get('createPass').onclick=()=>navigate('pass',{...shelf(),fromPass:true})
  get('cancel').onclick=exit
  get('share').onclick=share
  get('full').onclick=async()=>{
    await fullscreen()
    const active=!!document.fullscreenElement
    setIcon(get('full'),active?'contract':'full',active?'Exit full screen':'Full screen')
  }
  find.onclick=()=>toggleSearch(!quick)
  dlg.oncancel=e=>{e.preventDefault();quick?toggleSearch(false):exit()}
  dlg.onkeydown=e=>{
    if(e.key==='/'&&!quick){e.preventDefault();toggleSearch(true)}
    if(e.key==='Escape'){e.preventDefault();quick?toggleSearch(false):exit()}
    if(e.key==='ArrowDown'&&e.target===field){e.preventDefault();matches.querySelector('a')?.focus()}
    if(e.key==='ArrowUp'&&e.target===matches.firstElementChild){e.preventDefault();field.focus()}
    if(buttons.includes(e.target)&&['ArrowLeft','ArrowRight'].includes(e.key)){
      e.preventDefault()
      const next=buttons[(buttons.indexOf(e.target)+(e.key==='ArrowLeft'?3:1))%4]
      next.focus()
      next.click()
    }
  }
  field.oninput=()=>search()
  lookup.onsubmit=e=>{e.preventDefault();matches.querySelector('a')?.click()}
  const shelf=()=>({section,scroll:shelves.scrollTop,
    width:shelves.clientWidth,height:shelves.clientHeight,
    query:quick?field.value:null,count:quick?matches.querySelectorAll('a').length:0})
  for(const button of dlg.querySelectorAll('.language button'))
    button.onclick=()=>switchLanguage(button.lang,shelf())
  shelves.onclick=e=>{
    const a=e.target.closest('a[data-view]')
    if(!a||e.defaultPrevented||e.metaKey||e.ctrlKey||e.altKey||e.shiftKey)return
    const saved={...shelf(),selected:a.dataset.view}
    if(a.dataset.view==='build'){
      // The article is a real document. Back must also work if the browser
      // unloads the viewer before returning to these search results.
      history.replaceState({...history.state,shelf:saved},'')
      return
    }
    e.preventDefault()
    navigate(a.dataset.view,saved)
  }
  return function open(sectionName,here,shelf){
    if(!sectionName){
      revision++
      dlg.close()
      return
    }
    dlg.classList.toggle('returning',!!shelf)
    switchTab(shelf?.section in directory?shelf.section:sectionName in directory?sectionName:'highlights')
    home.disabled=here==='home'
    setIcon(get('full'),document.fullscreenElement?'contract':'full',document.fullscreenElement?'Exit full screen':'Full screen')
    if(!dlg.open)dlg.showModal()
    toggleSearch(shelf?shelf.query!==null:sectionName==='search',shelf)
    for(const a of cards.children)if(a.dataset.view===here)a.setAttribute('aria-current','page')
    if(!quick){
      buttons.find(b=>b.value===section).focus({preventScroll:true})
      restore(shelf)
    }
  }
}
