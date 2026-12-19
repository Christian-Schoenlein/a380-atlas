import {icon,setIcon} from './symbols.js'
import {site} from './lang/site.js'
import {cruise} from './flight/climate.js'
import {specialTimes,daylight} from './flight/sky-scenes.js'
import {stormAudio} from './flight/thunder.js'
import {airborne,validPane,wingSeat,still} from './flight/views.js'

const presets={sunrise:360,day:720,sunset:1080,night:1320}
const shorthand=new Map(Object.entries(presets).map(([name,value])=>[value,name]))
const pad=i=>String(i).padStart(2,'0')
const time=value=>pad(Math.floor(value/60))+':'+pad(Math.floor(value%60))
const defaults=()=>({active:false,minute:cruise,effect:'',cycle:false,now:false})
const night=minute=>minute<=320||minute>=1120
const eclipse=paused=>({effect:'eclipse',minute:specialTimes.eclipse,
  progress:paused?.3:0,animate:true,now:false,cycle:false})
const localTime=()=>{
  const now=new Date()
  return now.getHours()*60+now.getMinutes()
}

function read(hash){
  const parts=hash.slice(1).split('/')
  const view=parts.shift()
  if(!airborne(view))return defaults()
  const state=defaults()
  if(view==='window'){
    state.pane=/^w\d{1,3}$/.test(parts.at(-1))?Number(parts.pop().slice(1)):wingSeat
    if(!validPane(state.pane))return defaults()
    if(!parts.length)parts.push('sunset')
  }
  if(!parts.length||parts.length===1&&parts[0]==='original')return state
  const [key,option]=parts
  if(parts.length>2)return defaults()
  if(Object.hasOwn(specialTimes,key)){
    const value={...state,active:true,minute:specialTimes[key],effect:key}
    if(option!==undefined){
      if(key!=='eclipse'||!/^p\d{1,4}$/.test(option))return defaults()
      const progress=Number(option.slice(1))/1000
      return progress<=1?{...value,progress,animate:false}:defaults()
    }
    if(key==='eclipse')return {...value,...eclipse(matchMedia('(prefers-reduced-motion: reduce)').matches)}
    return value
  }
  if(!Object.hasOwn(presets,key)&&!/^(?:[01]\d|2[0-3])[0-5]\d$/.test(key))return defaults()
  if(option!==undefined&&!['storm','clouds','polar','alpenglow','sunshower'].includes(option))return defaults()
  const minute=presets[key]??Number(key.slice(0,2))*60+Number(key.slice(2))
  return {...state,active:true,minute,effect:option||''}
}

// Share one frame of a moving sky. No device time zone, clock preferences
// or other per-visitor data leave the page.
export function skyPanel({getPlayer,refresh,onOpen}){
  const $=id=>document.getElementById(id)
  const button=$('sky'),panel=$('skyPanel'),slider=$('skySlider'),effects=$('weather').children
  const play=$('skyPlay'),reset=$('skyReset'),now=$('skyNow'),retry=$('skyRetry')
  const sound=$('stormSound'),audio=stormAudio()
  const phase=$('eclipsePhase'),clockText=$('skyTime')
  let state=read(location.hash),symbol='sun',label='',timer,audible=false
  const clock=()=>getPlayer()?.stage.clock
  function volume(on){
    audible=audio.toggle(on)
    setIcon(sound,audible?'sound':'muted',site(audible?'Mute storm':'Turn on storm sound'))
    sound.setAttribute('aria-pressed',String(audible))
  }
  function url(view){
    if(!airborne(view)||!state.active&&view!=='window')return view
    const minute=Math.floor(state.minute)
    const mark=state.active?shorthand.get(minute)||time(minute).replace(':',''):'original'
    const pane=view==='window'&&validPane(state.pane)&&state.pane!==wingSeat?'/w'+state.pane:''
    if(state.effect==='eclipse'){
      const at=Math.round(state.progress*1000)
      const held=!state.animate||getPlayer()?.paused
      return view+'/eclipse'+(held?'/p'+at:'')+pane
    }
    if(specialTimes[state.effect]===minute)return view+'/'+state.effect+pane
    return view+'/'+mark+(state.effect?'/'+state.effect:'')+pane
  }
  function showPhase(){
    const n=Math.round(1000*state.progress)
    if(slider.valueAsNumber!==n)slider.value=n
    slider.setAttribute('aria-valuetext',Math.round(n/10)+'%')
    const t=state.progress*2-1
    phase.style.setProperty('--offset',(t*t*t*74).toFixed(2)+'%')
  }
  function display(){
    const minute=Math.floor(state.minute)
    const text=time(minute)
    const event=state.effect==='eclipse'
    panel.classList.toggle('eclipsing',event)
    phase.hidden=!event
    clockText.hidden=event
    slider.max=event?1000:1439
    slider.setAttribute('aria-label',site(event?'Eclipse phase':'Time of day'))
    if(event)showPhase()
    else{
      clockText.textContent=text
      slider.value=minute
      slider.setAttribute('aria-valuetext',text)
    }
    const storm=state.effect==='storm'
    const glyph=storm?'storm':!state.active?'sun':night(minute)?'moon':
      minute<420?'sunrise':minute>1020?'sunset':'sun'
    if(symbol!==glyph){
      button.querySelector('svg').outerHTML=icon(glyph)
      symbol=glyph
    }
    for(const choice of effects)choice.setAttribute('aria-checked',String(state.effect===choice.id))
    sound.hidden=!storm
    if(!storm&&audible)volume(false)
    now.setAttribute('aria-pressed',String(state.now))
    reset.hidden=!state.active
    const running=(event?state.animate:state.cycle)&&!getPlayer()?.paused
    const replay=event&&state.progress===1
    const name=event?(replay?'Replay eclipse':running?'Pause eclipse':'Play eclipse'):
      running?'Pause the day':'Play a day'
    if(name!==label){
      setIcon(play,replay?'replay':running?'pause':'play',site(name))
      label=name
    }
    for(const preset of $('skies').children){
      preset.setAttribute('aria-pressed',String(state.active&&!state.cycle&&presets[preset.dataset.sky]===minute))
    }
  }
  function send(seconds=0,save=true){
    clearTimeout(timer)
    display()
    clock()?.change(state,seconds)
    if(save)refresh()
    if(state.now&&!button.hidden){
      timer=setTimeout(()=>{
        chooseTime(localTime(),true)
        send(.5)
      },60050-Date.now()%60000)
    }
  }
  function close(focus=false){
    if(panel.hidden)return
    panel.hidden=true
    button.setAttribute('aria-expanded','false')
    if(focus)button.focus({preventScroll:true})
  }
  function open(){
    onOpen()
    panel.hidden=false
    button.setAttribute('aria-expanded','true')
    display()
  }
  button.onclick=()=>{
    if(!panel.hidden){close();return}
    open()
    clock()?.prepare()
  }
  document.addEventListener('pointerdown',e=>{
    if(!panel.hidden&&!e.target.closest?.('#sky,#skyPanel,#wind,#modes,#slider,#reset'))close()
  },true)
  function chooseTime(minute,live=false){
    state={...state,active:true,cycle:false,now:live,minute}
    if(state.effect==='eclipse'||state.effect==='polar'&&!night(minute)||
      state.effect==='sunshower'&&!daylight(minute))state.effect=''
  }
  for(const preset of $('skies').children)preset.onclick=()=>{
    chooseTime(presets[preset.dataset.sky])
    send(1.65)
  }
  now.onclick=()=>{
    chooseTime(localTime(),!state.now)
    send(1.3)
  }
  slider.oninput=()=>{
    if(state.effect==='eclipse'){
      state.progress=slider.valueAsNumber/1000
      state.animate=false
    }else chooseTime(slider.valueAsNumber)
    send(0,false)
  }
  slider.onchange=refresh
  reset.onclick=()=>{
    state={...defaults(),pane:state.pane}
    send(1.2)
    if(document.activeElement===reset)slider.focus({preventScroll:true})
  }
  play.onclick=()=>{
    const player=getPlayer()
    const paused=player?.paused
    if(state.effect==='eclipse'){
      if(state.progress===1)state.progress=0
      state.animate=paused||!state.animate
      if(paused)player.pause(false)
      send()
      return
    }
    state={...state,active:true,cycle:paused||!state.cycle,now:false}
    if(paused)player.pause(false)
    send(state.cycle?.8:0)
  }
  for(const choice of effects)choice.onclick=()=>{
    const effect=state.effect===choice.id?'':choice.id
    if(effect==='polar'&&!night(state.minute))chooseTime(presets.night)
    if(effect==='clouds'&&(!state.active||state.effect==='polar'))chooseTime(presets.sunset)
    if(effect==='alpenglow')chooseTime(specialTimes.alpenglow)
    if(effect==='sunshower'&&(!state.active||state.minute<410||state.minute>1020))chooseTime(specialTimes.sunshower)
    state={...state,active:true,effect}
    if(effect==='eclipse')Object.assign(state,eclipse(getPlayer()?.paused))
    send(1.42)
  }
  sound.onclick=()=>{
    if(!audible&&getPlayer()?.paused)getPlayer().pause(false)
    volume(!audible)
  }
  retry.onclick=()=>{
    clock()?.prepare()
    send()
    slider.focus({preventScroll:true})
  }
  return {close,url,display,
    suspend(value){
      audio.pause(value)
      if((value&&state.cycle)||state.effect==='eclipse')refresh()
    },
    get open(){return !panel.hidden},
    get pane(){return state.pane??wingSeat},
    board(pane){
      state.pane=pane??state.pane??wingSeat
      if(!state.active){
        chooseTime(presets.sunset)
        send(.85,false)
      }
    },
    mode(view){
      button.hidden=!airborne(view)
      if(button.hidden){
        close()
        clearTimeout(timer)
        if(audible)volume(false)
        if(view==='home')state=defaults()
      }
    },
    restore(hash){
      const target=read(hash)
      const player=getPlayer()
      // show() can pause synchronously for reduced motion. A pause writes
      // the share link, so install the incoming phase and pane first.
      const move=player?.act==='window'&&target.pane!==undefined&&target.pane!==state.pane
      const live=!!player?.isReady&&airborne(player.act)&&!still()
      const shift=target.active!==state.active||target.effect!==state.effect||target.minute!==state.minute
      const clockChanged=shift||state.now||state.cycle||target.animate!==state.animate||target.progress!==state.progress
      state=target
      if(move)player.show('window',{pane:target.pane,replay:true,animate:live})
      // A non-canonical fragment can deliver popstate AND hashchange.
      // Keep the first transition alive when the second event repeats it.
      if(clockChanged)send(live&&shift?1.18:0,false)
    },
    attach(){
      if(state.now)state.minute=localTime()
      send(0,false)
      if(!panel.hidden)clock()?.prepare()
    },
    report({minute,loading,error,strike,pan,progress}){
      if(progress!==undefined&&state.effect==='eclipse'){
        state.progress=progress
        if(progress===1){
          state.animate=false
          display()
          refresh()
        }else if(!panel.hidden)showPhase()
      }
      if(strike!==undefined)audio.strike(strike,pan)
      if(loading!==undefined){
        $('skyLoading').hidden=!loading
        retry.hidden=!error
        panel.setAttribute('aria-busy',String(loading))
        if(error&&state.active&&!button.hidden&&panel.hidden&&!document.querySelector('dialog[open]'))open()
      }
      if(minute!==undefined&&state.cycle){
        const changed=Math.floor(minute)!==Math.floor(state.minute)
        state.minute=minute
        if(changed)display()
      }
    }}
}
