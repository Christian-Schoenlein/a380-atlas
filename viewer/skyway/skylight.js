import {icon,setIcon} from './symbols.js'
import {site} from './lang/site.js'
import {cruise} from './flight/climate.js'
import {stormAudio} from './flight/thunder.js'
import {airborne,validPane,wingSeat} from './flight/views.js'

const presets={sunrise:360,day:720,sunset:1080,night:1320}
const shorthand=new Map(Object.entries(presets).map(([name,value])=>[value,name]))
const pad=i=>String(i).padStart(2,'0')
const time=value=>pad(Math.floor(value/60))+':'+pad(Math.floor(value%60))
const defaults=()=>({active:false,minute:cruise,effect:'',cycle:false,now:false})
const night=minute=>minute<=320||minute>=1120
const localTime=()=>{
  const now=new Date()
  return now.getHours()*60+now.getMinutes()
}

function read(hash){
  const [,view,key,effect='',index]=/^#([a-z]+)(?:\/(sunrise|day|sunset|night|original|(?:[01]\d|2[0-3])[0-5]\d)(?:\/(storm|clouds|polar))?)?(?:\/w(\d{1,3}))?$/.exec(hash)||[]
  if(!airborne(view)||index!==undefined&&(view!=='window'||!validPane(+index)))return defaults()
  const pane=view==='window'?Number(index??wingSeat):undefined
  if(!key&&view==='window')return {...defaults(),active:true,minute:presets.sunset,pane}
  if(!key||key==='original')return {...defaults(),pane}
  const minute=presets[key]??Number(key.slice(0,2))*60+Number(key.slice(2))
  return {...defaults(),active:true,minute,effect,pane}
}

// Share one frame of a moving sky. No device time zone, clock preferences
// or other per-visitor data leave the page.
export function skyPanel({getPlayer,refresh,onOpen}){
  const $=id=>document.getElementById(id)
  const button=$('sky'),panel=$('skyPanel'),slider=$('skySlider'),effects=$('weather').children
  const play=$('skyPlay'),reset=$('skyReset'),now=$('skyNow'),retry=$('skyRetry')
  const sound=$('stormSound'),audio=stormAudio()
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
    return view+'/'+mark+(state.effect?'/'+state.effect:'')+pane
  }
  function display(){
    const minute=Math.floor(state.minute)
    const text=time(minute)
    if($('skyTime').textContent!==text){
      $('skyTime').textContent=text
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
    const running=state.cycle&&!getPlayer()?.paused
    const name=running?'Pause the day':'Play a day'
    if(name!==label){
      setIcon(play,running?'pause':'play',site(name))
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
        state.minute=localTime()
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
    if(state.effect==='polar'&&!night(minute))state.effect=''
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
    chooseTime(slider.valueAsNumber)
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
    state={...state,active:true,cycle:paused||!state.cycle,now:false}
    if(paused)player.pause(false)
    send(state.cycle?.8:0)
  }
  for(const choice of effects)choice.onclick=()=>{
    const effect=state.effect===choice.id?'':choice.id
    if(effect==='polar'&&!night(state.minute))chooseTime(presets.night)
    if(effect==='clouds'&&(!state.active||state.effect==='polar'))chooseTime(presets.sunset)
    state={...state,active:true,effect}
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
      if(value&&state.cycle)refresh()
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
      if(player?.act==='window'&&target.pane!==undefined&&target.pane!==state.pane)
        player.show('window',{pane:target.pane,replay:true,animate:false})
      state=target
      send(0,false)
    },
    attach(){
      if(state.now)state.minute=localTime()
      send(0,false)
      if(!panel.hidden)clock()?.prepare()
    },
    report({minute,loading,error,strike,pan}){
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
