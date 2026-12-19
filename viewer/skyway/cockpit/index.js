import * as T from 'three'
import {initialState,guide,operate,adjust,advance,isStarting} from './systems.js'
import {controls,byID,controlValue} from './layout.js'
import {cameraRig} from './camera.js'
import {hardware} from './hardware.js'
import {glassware} from './glass.js'
import {panelLight} from './panel-light.js'
import {airfield} from './airfield.js'
import {createAudio} from './audio.js'
import {loadSounds} from './sounds.js'
import {interfaceFor} from './interface.js'

export function openCockpit(stage,items,back,previous,suspended=false){
  const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches
  const scene=stage.scene,instruments=new T.Group()
  const exposure=stage.finish?.u.exposure
  const original=exposure?.value??stage.renderer.toneMappingExposure
  let lighting=original
  const field=airfield(reduced)
  scene.add(field.group,instruments)
  const rig=cameraRig(stage,reduced)
  stage.eyeline?.approach?.cancel()
  const deck=hardware(stage,items,reduced)
  const glass=glassware(stage,items,instruments)
  const lamps=panelLight(stage)
  const audio=createAudio(loadSounds())
  const state=previous?.state||initialState()
  const session={state,guided:previous?.guided??true,muted:previous?.muted??false}
  let dirty=true,frame=0,last=0,painted=-1,previousStep='',disposed=false
  let step=guide(state),delay=0,route=null
  let hidden=document.hidden||suspended
  const HZ=1/16
  function move(name,detail,seconds){
    route=null
    rig.move(name,detail,seconds)
    dirty=true
  }
  function visit(name,detail=false){
    move(name,detail)
    ui.station(name)
  }
  function center(){visit(rig.view,rig.detail)}
  function follow(){
    if(!session.guided)return
    step=guide(state)
    if(previousStep===step.id)return
    const old=previousStep
    previousStep=step.id
    if(step.id==='running'){
      session.guided=false
      audio.effect('chime')
      visit('deck')
      ui.success()
      return
    }
    const first=!old&&step.index===0
    const test=step.id==='apu'&&old==='ext1'&&state.boot<1
    if(test&&!reduced)move('deck',false,.89)
    const hold=first?1.1:test?2.45:.27
    if(rig.view!==step.view||!old||rig.moving){
      route=step.view
      delay=reduced?0:hold
    }
    ui.step(step)
  }
  function guided(value){
    session.guided=value
    route=null
    ui.mode()
    previousStep=''
    if(value)follow()
    // The guide crops to a single switch. Reframe the same station so
    // the other controls are reachable, especially on narrow screens.
    else visit(rig.view)
    dirty=true
  }
  function restart(){
    Object.assign(state,initialState())
    ui.close()
    move('deck',false,.72)
    guided(true)
    painted=-1
    dirty=true
  }
  function mute(){
    session.muted=!session.muted
    audio.mute(session.muted)
    if(!session.muted)audio.enable()
    ui.sound()
  }
  function touch(){if(!session.muted)audio.enable()}
  function action(id,value){
    touch()
    id=id==='normal'?'mode':id
    const c=byID.get(id)
    if(c?.kind==='key'&&!reduced)deck.press(id)
    const thrust=id.startsWith('thrust')
    const prior=thrust?(id==='thrust'?state.engines[0].thrust:controlValue(state,id)):0
    let reason
    if(id.startsWith('idle'))adjust(state,'thrust'+id.slice(-1),0,true)
    else if(value!==undefined)adjust(state,id,value,true)
    else if(id.startsWith('thrust')){
      const next=controlValue(state,id)+.25
      adjust(state,id,next>1?0:next,true)
    }else reason=operate(state,id)
    if(reason){
      audio.effect('key')
      ui.blocked(reason)
      return
    }
    if(value===undefined){
      audio.effect(id.startsWith('ext')?'power':id==='mode'?'selector':c?.kind==='lever'||thrust?'lever':
        c?.kind==='dial'?'dial':c?.kind==='toggle'?'toggle':'key')
      if(id==='belts'&&state.power)audio.effect('chime')
    }else if(thrust&&prior!==value){
      const changed=[.01,.5,.75,1].some(v=>(prior<v)!==(value<v))
      if(changed)audio.effect('slide')
    }
    audio.update(state)
    dirty=true
    if(session.guided)follow()
    else ui.feedback(id)
  }
  function increment(id,count){
    touch()
    adjust(state,id,count)
    audio.effect(id.startsWith('thrust')?'slide':'dial')
    dirty=true
    if(!session.guided)ui.feedback(id)
  }
  const api={stage,rig,session,reduced,back,visit,center,guided,restart,mute,touch,action,increment,
    get ready(){return !rig.moving&&!route},get step(){return step}}
  const ui=interfaceFor(api)
  function tick(now){
    if(hidden||disposed)return
    const dt=last?Math.min(.16,(now-last)/1000):0
    last=now
    advance(state,dt)
    if(session.guided){
      follow()
      if(route&&(delay-=dt)<=0)move(route,true,1.04)
    }
    const camera=rig.animate(dt)
    const hardware=deck.animate(state,dt,painted<0)
    if(hardware)glass.keys()
    const target=state.mode==='IGN'?-1:0
    const rotating=target!==glass.knob.rotation.z
    if(rotating){
      const angle=T.MathUtils.lerp(glass.knob.rotation.z,target,reduced?1:1-Math.exp(-dt*20))
      glass.knob.rotation.z=Math.abs(angle-target)<.001?target:angle
    }
    // Let the eye adapt away from the windscreen. The legends on the
    // overhead would otherwise wash out under the observer exposure.
    const wide=rig.view==='captain'||rig.view==='deck'
    const wiping=deck.wipe(state,dt)
    const dimming=lamps.update(state,dt,reduced||painted<0,hardware)
    const light=wide?.646:.30
    const goal=original*light
    const adapting=Math.abs(lighting-goal)>.002
    lighting=T.MathUtils.lerp(lighting,goal,reduced||painted<0||!adapting?1:1-Math.exp(-dt*5.6))
    if(exposure)exposure.value=lighting
    else stage.renderer.toneMappingExposure=lighting
    const age=state.time-painted
    const changing=state.apu.start||state.engines.some(e=>isStarting(e)||e.phase==='stop'||e.phase==='run'&&Math.abs(e.n1-21-70*e.thrust)>.65)
    const animation=dirty||camera||rotating||hardware||adapting||dimming||wiping
    const redraw=dirty||age>=(changing||state.boot<1&&state.power?HZ:wide&&!reduced?1/18:state.power?.26:1)
    let full=animation||wide&&!reduced
    if(redraw){
      if(glass.update(state,dirty))full=true
      audio.update(state)
      painted=state.time
    }
    if(animation||redraw){
      ui.update(camera||hardware||dirty)
      if(full||!glass.refresh()){
        // Keep the entire apron, including the moving tug's shadow, frozen
        // throughout an LCD-only refresh and its first set of AA samples.
        field.update(state)
        glass.reset()
        stage.draw()
      }
      dirty=false
    }
    frame=requestAnimationFrame(tick)
  }
  function suspend(value){
    suspended=value
    hidden=suspended||document.hidden
    audio.suspend(hidden)
    if(hidden){
      cancelAnimationFrame(frame)
      frame=0;last=0
      stage.finish?.cancel()
      ui.idle()
    }else if(!frame){
      dirty=true
      frame=requestAnimationFrame(tick)
    }
  }
  const visibility=()=>suspend(suspended)
  document.addEventListener('visibilitychange',visibility)
  audio.mute(session.muted)
  ui.mode()
  if(session.guided)follow()
  else visit('deck')
  suspend(suspended)
  return {
    session,model:stage.model,suspend,
    ...(globalThis.__FLIGHT_DEBUG__?{api,controls,glass}:{}),
    dispose(){
      if(disposed)return
      disposed=true
      document.removeEventListener('visibilitychange',visibility)
      cancelAnimationFrame(frame)
      audio.dispose()
      ui.dispose()
      field.dispose()
      instruments.removeFromParent()
      glass.dispose()
      lamps.dispose()
      deck.dispose()
      rig.dispose()
      if(exposure)exposure.value=original
      else stage.renderer.toneMappingExposure=original
      stage.finish?.cancel()
    }
  }
}
