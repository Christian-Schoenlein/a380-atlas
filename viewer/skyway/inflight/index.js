import {lang} from '../lang/core.js'
import skin from './skin.css'
import {languages,phrases,crane,icon,movies,music,clock,remaining,timecode} from './panel.js'
import {approach,poster,stations,preview} from './glass.js'
import {media} from './media.js'
import {flightData,mountMap} from './map/index.js'

const started=performance.now()
const waitingForArt=new WeakSet()
const elapsed=()=>(performance.now()-started)/1000
const now=()=>flightData(elapsed())
const image=(url,c='')=>'<img alt="" draggable="false" class="'+c+'" src="'+url+'">'
const route='<svg viewBox="0 0 96 24" fill="currentColor" aria-hidden="true"><path d="M1 12h29M66 12h29" stroke="currentColor"/><path d="M36 8l2-1 4 3h4L42 1h3l7 9h6q6 2 0 4h-6l-7 9h-3l4-9h-4l-4 3-2-1 2-4z"/></svg>'

export function seatback(panel,saved,{signal,leave,paint,done}){
  waitingForArt.delete(saved)
  const host=document.createElement('div')
  host.id='seatback'
  const root=host.attachShadow({mode:'open'})
  root.innerHTML='<style>'+skin+'</style><dialog aria-label="Lufthansa · LH 425">'+
    '<div class="shade"></div><button class="leave" data-act="leave" autofocus></button>'+
    '<div class="case"><section class="display"><header></header>'+
    '<main><div class="page"></div><video playsinline></video></main>'+
    '<footer></footer><aside hidden></aside></section></div></dialog>'
  document.body.append(host)
  const $=s=>root.querySelector(s)
  const dlg=$('dialog'),box=$('.case'),back=$('.leave'),lcd=$('.display')
  const header=$('header'),page=$('.page'),footer=$('footer'),aside=$('aside'),video=$('video')
  let state={lang,volume:65,brightness:panel.night?86:100,camera:'tail',times:{},
    page:'home',filter:'all',sort:'featured',mapCamera:{},...saved}
  let t=phrases(state.lang),view,screen,live,closing=false,off=false,stamp=0,taps=0,popup,interval
  let expanded=false
  const life=new AbortController()
  const art=new Map()
  function load(file){
    if(art.has(file))return
    const a=new Image()
    a.src=file
    art.set(file,a)
  }
  load('entertainment/alps.webp')
  for(const src of Object.values(poster))load(src)
  function action(key,body,label=key,extra=''){
    return '<button data-act="'+key+'" aria-label="'+t(label)+'" '+extra+'>'+body+'</button>'
  }
  function tool(key,mark=key,label=key){
    return action(key,icon(mark),label,'title="'+t(label)+'"')
  }
  const time=()=>remaining(now().remaining,t('mins'))
  const mediaPlayer=media(video,state,{
    signal:life.signal,
    update:refresh,
    change:track=>{
      load(track.poster)
      if(!view)return
      if(track.video||!['camera','map','duck'].includes(view))show('player')
    }
  })
  function chrome(){
    dlg.lang=state.lang
    header.innerHTML=action('crane',crane+'<b>Lufthansa</b>','Lufthansa')+
      ['home','info','language','off'].map(k=>action(k,icon(k)+'<span>'+t(k)+'</span>')).join('')
    back.innerHTML=icon('back')+'<span>'+t('seat')+'</span>'
    back.setAttribute('aria-label',t('seat'))
    footer.innerHTML='<div class="deck">'+tool('prev')+tool('play')+tool('next')+tool('list')+'</div>'+
      '<div class="media">'+action('music',icon('music')+'<span>'+t('myMusic')+'</span>','myMusic')+
      action('movies',icon('movies')+'<span>'+t('myVideos')+'</span>','myVideos')+'</div>'+
      '<div class="system">'+tool('clock')+tool('brightness')+tool('volume')+'</div>'
    lcd.style.opacity=state.brightness/100
  }
  function setIcon(button,key,mark=key){
    if(!button||button.dataset.mark===mark)return
    button.dataset.mark=mark
    button.setAttribute('aria-label',t(key))
    button.title=t(key)
    button.innerHTML=icon(mark)
  }
  function tick(){
    if(!view||closing)return
    const f=now(),u=f.utc
    const times={time:time(),bos:clock(u-4*3600),muc:clock(u+7200),utc:clock(u),eta:clock(u+7200+f.remaining)}
    for(const n of root.querySelectorAll('[data-time]'))n.textContent=times[n.dataset.time]
  }
  function refresh(){
    if(!view||closing)return
    const playing=mediaPlayer.playing,command=playing?'pause':'play'
    for(const button of root.querySelectorAll('[data-act="play"]'))setIcon(button,command)
    setIcon($('[data-act="volume"]'),'volume',state.volume?'volume':'mute')
    setIcon($('[data-act="full"]'),expanded?'exit':'full')
    if(view==='player'){
      const position=mediaPlayer.position,seconds=mediaPlayer.seconds
      const seek=$('[data-seek]')
      if(seek){
        seek.max=seconds
        if(!seek.matches(':active'))seek.value=position
        seek.style.setProperty('--pos',(position/seconds*100)+'%')
        seek.setAttribute('aria-valuetext',timecode(position)+' / '+timecode(Math.round(seconds)))
        $('.played').textContent=timecode(position)
        $('.duration').textContent=timecode(Math.round(seconds))
      }
      const error=mediaPlayer.error
      const spinner=$('.spinner'),retry=$('[data-act="retry"]')
      if(retry)retry.hidden=!error
      if(spinner)spinner.hidden=!mediaPlayer.busy||error
      lcd.classList.toggle('watching',playing)
      lcd.classList.toggle('failed',!!error)
      if(!playing)wake()
    }
    for(const item of root.querySelectorAll('[data-item]')){
      const on=item.dataset.item===mediaPlayer.current?.id&&playing
      item.classList.toggle('listening',on)
      const mark=item.querySelector('i')
      if(mark&&mark.dataset.playing!==String(on)){
        mark.dataset.playing=String(on)
        mark.innerHTML=icon(on?'pause':'play')
      }
    }
  }
  const home=()=>'<div class="mountains">'+image('entertainment/alps.webp','sky')+
    '<div class="journey"><div class="cities"><span>Boston</span>'+route+'<span>'+t('city')+'</span></div>'+
    '<div class="timing">LH 425<i></i>'+t('remaining')+' <span data-time="time">'+time()+'</span></div></div>'+
    '<div class="stations">'+stations.map(k=>action(k,'<div class="poster">'+image(poster[k])+
      '</div><strong>'+t(k)+icon('arrow')+'</strong>')).join('')+'</div></div>'

  function selector(key,choices){
    return '<label class="picker"><span>'+t(key==='sort'?'order':'genre')+'</span><select data-select="'+key+
      '" aria-label="'+t(key==='sort'?'order':'genre')+'">'+choices.map(v=>'<option value="'+v+'" '+
        (v===state[key]?'selected':'')+'>'+t(v)+'</option>').join('')+'</select>'+icon('down')+'</label>'
  }
  function selection(){
    const choices=movies.filter(v=>state.filter==='all'||v.category===state.filter)
    if(state.sort==='title')choices.sort((a,b)=>t(a.id).localeCompare(t(b.id),state.lang))
    if(state.sort==='length')choices.sort((a,b)=>a.duration-b.duration)
    return choices
  }
  function programs(){
    const list=view==='movies'?selection():music
    return '<section class="library '+view+'"><div class="heading"><h2>'+t(view)+'</h2>'+action('home',icon('close')+t('close'),'close')+'</div>'+
    (view==='movies'?'<div class="filter">'+selector('filter',['all','outside','inside','machines'])+
      selector('sort',['featured','title','length'])+'</div>':'')+
    '<div class="rows">'+list.map(item=>action('program',image(item.poster)+'<span><b>'+t(item.id)+
      '</b><small>'+(item.video?t(item.category):'A380  /  '+item.track)+'<em></em>'+
      timecode(Math.round(item.duration))+'</small></span><i></i>',item.id,'data-item="'+item.id+'"')).join('')+'</div></section>'
  }
  function player(){
    const item=mediaPlayer.current
    const layout=item.video?'movie':'audio'
    const title='<b>'+t(item.id)+'</b>'
    return '<div class="show '+layout+'">'+
      (item.video?action('surface','','play'):'<div class="cover">'+image(item.poster)+
       '<div><small>A380 &nbsp; / &nbsp; '+item.track+'</small>'+title+
       '<div class="quick">'+tool('prev')+tool('play')+tool('next')+'</div></div></div>')+
      '<div class="showTop">'+action('catalog',icon('back')+(item.video?title:t('music')),'back')+
      (item.video?tool('full'):'')+'</div>'+
      '<div class="transport">'+tool('play')+'<span class="played"></span>'+
      '<input aria-label="'+t('seek')+'" type="range" min="0" max="1" value="0" data-seek step="0.05">'+
      '<span class="duration"></span></div>'+waiting()+
      action('retry',t('retry'),'retry','hidden')+'</div>'
  }
  const waiting=()=>'<i class="spinner" role="status" aria-label="'+t('loading')+'"></i>'
  const views=['tail','forward','down']
  const camera=()=>'<div class="cameras"><div class="feed"><canvas aria-label="'+t(state.camera)+'"></canvas>'+waiting()+'</div>'+
    '<div class="lenses">'+views.map(k=>action(k,image('entertainment/'+k+'.webp')+'<span>'+t(k)+'</span>')).join('')+'</div>'+tool('full')+'</div>'
  function fail(){
    page.innerHTML='<div class="error">'+t('error')+action('reload',t('retry'),'retry')+'</div>'
  }
  async function exhibit(key,signal){
    const duck=key==='duck'
    try{
      const build=duck?(await import('./duck/index.js')).createDuck:(await import('./feeds/index.js')).createFeed
      if(signal.aborted)return
      const canvas=page.querySelector('canvas')
      live=build(canvas,{signal,
        onReady:()=>{if(!signal.aborted)page.querySelector('.spinner')?.remove()},
        onError:()=>{if(!signal.aborted)fail()}
      })
      if(!duck)cameraSelect(state.camera)
    }catch{if(!signal.aborted)fail()}
  }
  function cameraSelect(key){
    state.camera=key
    load('entertainment/'+key+'.webp')
    live?.select?.(key)
    for(const k of views)$('[data-act="'+k+'"]')?.setAttribute('aria-pressed',String(key===k))
    page.querySelector('canvas')?.setAttribute('aria-label',t(key))
  }
  let hideTimer
  function wake(){
    clearTimeout(hideTimer)
    lcd.classList.remove('idle')
    if(view==='player'&&mediaPlayer.current?.video&&mediaPlayer.playing||view==='camera'&&expanded)
      hideTimer=setTimeout(()=>{
        if(!lcd.matches(':has(:focus-visible)')&&!popup)lcd.classList.add('idle')
      },2250)
  }
  function focusMode(on){
    expanded=on
    lcd.classList.toggle('expanded',expanded)
    setIcon($('[data-act="full"]'),expanded?'exit':'full')
    wake()
  }
  function show(key){
    pop()
    screen?.abort()
    screen=new AbortController()
    live=null
    if(key!=='player'&&mediaPlayer.current?.video)video.pause()
    if(key!=='player'||view!=='player')focusMode(false)
    view=key
    state.page=key==='duck'?'home':key
    lcd.dataset.page=key
    page.className='page '+key
    video.hidden=key!=='player'||!mediaPlayer.current?.video
    for(const k of ['home','info'])header.querySelector('[data-act="'+k+'"]').setAttribute('aria-pressed',String((k==='info'?'map':'home')===key))
    if(key==='home')page.innerHTML=home()
    if(key==='music'||key==='movies')page.innerHTML=programs()
    if(key==='player')page.innerHTML=player()
    if(key==='map'){
      page.innerHTML=''
      mountMap(page,{signal:screen.signal,language:state.lang,elapsed:elapsed(),position:state.mapCamera})
    }
    if(key==='camera'){
      page.innerHTML=camera()
      cameraSelect(state.camera)
      exhibit(key,screen.signal)
    }
    if(key==='duck'){
      page.innerHTML='<div class="pearl"><canvas aria-label="'+t('duckView')+'"></canvas>'+waiting()+'<p>'+t('duck')+'</p></div>'
      exhibit(key,screen.signal)
    }
    tick()
    refresh()
    wake()
  }

  function pop(name){
    if(aside.hidden&&!name)return
    if(popup===name)name=null
    popup=name
    aside.hidden=!name
    for(const n of [header,$('main'),footer])n.inert=!!name
    aside.innerHTML=''
    for(const item of ['language','clock','brightness','volume'])
      $('[data-act="'+item+'"]')?.setAttribute('aria-expanded',String(name===item))
    if(!name)return
    let content=''
    if(name==='language'){
      content='<div class="languages">'+Object.entries(languages).map(([k,v])=>action('lang',v+
        (k===state.lang?icon('check'):''),v,'lang="'+k+'" data-lang="'+k+'" aria-pressed="'+(k===state.lang)+'"')).join('')+'</div>'
    }else if(name==='clock'){
      content=[['Boston','bos'],['UTC','utc'],[t('city'),'muc'],[t('arrival')+' · MUC','eta']].map(([label,key])=>
        '<p><span>'+label+'</span><b data-time="'+key+'"></b></p>').join('')
    }else{
      content='<div class="bar"><input aria-label="'+t(name)+'" data-slider="'+name+'" type="range" min="'+(name==='volume'?0:20)+
        '" max="100" step="1" value="'+state[name]+'"><output>'+state[name]+'%</output></div>'
    }
    aside.innerHTML='<div role="dialog" aria-label="'+t(name)+'" class="box '+name+'"><div class="heading"><h2>'+t(name)+'</h2>'+
      tool('close')+'</div>'+content+'</div>'
    tick()
    const first=aside.querySelector('input,[aria-pressed="true"]')||aside.querySelector('button')
    if(first)first.focus({preventScroll:true})
  }
  function programList(){
    return view==='music'?music:view==='movies'?selection():undefined
  }
  const commands={
    leave,off:()=>{off=true;leave()},
    crane:()=>{
      const next=performance.now()
      taps=next-stamp<660?taps+1:1
      stamp=next
      if(taps>=3){taps=0;show('duck')}
      else if(view!=='home')show('home')
    },
    info:()=>show('map'),
    close:()=>{
      const key=popup
      pop()
      if(key)$('[data-act="'+key+'"]')?.focus({preventScroll:true})
    },
    lang:b=>{
      state.lang=b.dataset.lang
      t=phrases(state.lang)
      chrome()
      show(view)
      $('[data-act="language"]').focus({preventScroll:true})
    },
    list:()=>show(mediaPlayer.current?'player':view==='movies'?'movies':'music'),
    catalog:()=>show(mediaPlayer.current?.video?'movies':'music'),
    program:b=>{
      const item=programList().find(i=>i.id===b.dataset.item)
      if(item===mediaPlayer.current&&mediaPlayer.playing)mediaPlayer.toggle()
      else mediaPlayer.start(item)
    },
    play:()=>{
      const list=programList()
      if(list&&!list.includes(mediaPlayer.current))mediaPlayer.start(list[0])
      else mediaPlayer.toggle(list?.[0])
    },
    next:()=>mediaPlayer.skip(1,programList()),
    prev:()=>mediaPlayer.skip(-1,programList()),
    surface:()=>{if(!lcd.classList.contains('idle'))mediaPlayer.toggle();wake()},
    retry:()=>mediaPlayer.start(mediaPlayer.current),
    reload:()=>show(view),
    full:()=>focusMode(!expanded)
  }
  dlg.addEventListener('click',e=>{
    if(closing)return
    if(e.target===aside){pop();return}
    const button=e.target.closest('button[data-act]')
    if(!button){
      if(e.target.matches('dialog,.shade'))leave()
      else wake()
      return
    }
    const key=button.dataset.act
    if(['language','clock','volume','brightness'].includes(key))pop(key)
    else if(views.includes(key))cameraSelect(key)
    else if(commands[key])commands[key](button)
    else if([...stations,'home'].includes(key))show(key)
    wake()
  })
  dlg.addEventListener('change',e=>{
    const pick=e.target.dataset.select
    if(pick){
      state[pick]=e.target.value
      show('movies')
      $('[data-select="'+pick+'"]')?.focus({preventScroll:true})
    }
  })
  dlg.addEventListener('input',e=>{
    const input=e.target,key=input.dataset.slider
    if(input.hasAttribute('data-seek'))mediaPlayer.seek(+input.value)
    if(key){
      const value=+input.value
      state[key]=value
      $('output').textContent=value+'%'
      if(key==='brightness')lcd.style.opacity=value/100
      else mediaPlayer.volume(true)
      refresh()
    }
    wake()
  })
  dlg.addEventListener('pointermove',wake,{passive:true})
  function escape(){
    if(popup)commands.close()
    else if(expanded)focusMode(false)
    else if(!closing)leave()
  }
  dlg.addEventListener('cancel',e=>{e.preventDefault();escape()})
  dlg.addEventListener('keydown',e=>{
    e.stopPropagation()
    if(e.key==='Escape'){e.preventDefault();escape();return}
    if(popup&&e.key==='Tab'){
      const buttons=[...aside.querySelectorAll('button,input')]
      const first=buttons[0],last=buttons.at(-1)
      if(e.shiftKey&&e.target===first){e.preventDefault();last.focus()}
      if(!e.shiftKey&&e.target===last){e.preventDefault();first.focus()}
      return
    }
    if(e.altKey||e.ctrlKey||e.metaKey||e.target.matches('select,input'))return
    if(e.key===' '&&!e.target.closest('button')){e.preventDefault();commands.play()}
    if(view==='player'&&['ArrowLeft','ArrowRight'].includes(e.key)){
      e.preventDefault()
      mediaPlayer.seek(mediaPlayer.position+(e.key==='ArrowRight'?5:-5));wake()
    }
  })
  function shutdown(){
    clearTimeout(hideTimer);clearInterval(interval)
    screen?.abort()
    life.abort()
    dlg.close()
    host.remove()
  }
  signal.addEventListener('abort',shutdown,{once:true,signal:life.signal})
  function rememberList(){
    const list=$('.rows')
    if(!list)return
    // Store only the scroll fraction with the seat. The images belong to
    // this panel and are needed only while it folds back onto the glass.
    state.scroll=Math.max(0,Math.min(1,list.scrollTop/Math.max(1,list.scrollHeight-list.clientHeight)))
    return Array.from(list.children,row=>{
      const meta=row.querySelector('small')
      return {image:row.querySelector('img'),title:row.querySelector('b').textContent,
        info:meta.firstChild.textContent,duration:meta.lastChild.textContent,playing:row.classList.contains('listening')}
    })
  }
  async function close(){
    if(closing||life.signal.aborted)return
    closing=true
    box.inert=true
    if(expanded)focusMode(false)
    // Returning to the cabin folds the whole display away. Only an
    // explicit dismissal (or power-off) closes a passenger's settings.
    state.popup=popup
    const boxContent=aside.firstElementChild
    state.popupScroll=boxContent?boxContent.scrollTop/Math.max(1,boxContent.scrollHeight-boxContent.clientHeight):0
    const rows=!off&&rememberList()
    video.pause()
    mediaPlayer.remember()
    const memory=off?{lang:state.lang,volume:state.volume,brightness:state.brightness}:state
    function snapshot(){
      let capture
      try{
        capture=preview({view,video,program:mediaPlayer.current,state,t,art,clockwork:now(),frame:live?.frame,rows})
      }catch{capture=art.get('entertainment/alps.webp').src}
      paint({image:capture,memory})
    }
    if(off||panel.key.startsWith('console/'))paint({memory})
    else{
      snapshot()
      // Poster downloads can outlast the return animation. Finish just this
      // still unless its seat has reopened or the visitor left the model.
      const pending=rows?.filter(r=>!r.image.complete)
      if(pending?.length){
        waitingForArt.add(memory)
        Promise.allSettled(pending.map(r=>r.image.decode())).then(()=>{
          if(waitingForArt.delete(memory)&&!signal.aborted)snapshot()
        })
      }
    }
    if(off){
      lcd.style.opacity='0'
      await new Promise(resolve=>setTimeout(resolve,148))
    }
    if(life.signal.aborted)return
    await approach(dlg,box,panel.corners,true,off)
    shutdown()
    done()
  }

  chrome()
  dlg.classList.add('pointing')
  dlg.addEventListener('keydown',()=>dlg.classList.remove('pointing'),{once:true})
  dlg.showModal()
  mediaPlayer.restore()
  show(state.page==='player'&&!mediaPlayer.current?'home':state.page)
  const list=$('.rows')
  if(list&&state.scroll)list.scrollTop=state.scroll*(list.scrollHeight-list.clientHeight)
  if(state.popup){
    pop(state.popup)
    const content=aside.firstElementChild
    content.scrollTop=state.popupScroll*(content.scrollHeight-content.clientHeight)
  }
  interval=setInterval(tick,1000)
  approach(dlg,box,panel.corners,false,panel.asleep)
  return {close}
}
