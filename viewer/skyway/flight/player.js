import {MathUtils} from 'three'
import {overview,besideSky} from './framing.js'
import {defaultTake,opening} from './choices.js'
import {makeStage} from './stage.js'
import {interpolate,flying} from './director.js'
import {addGestures} from './gestures.js'
import {pace} from './pacing.js'
import {launch,flyout,sequence,duration,playable as inTime} from './launch.js'
import {soundtrack} from './score.js'

export {duration}
export const acts=['home','tour','flight','cutaway','assembly']
const tick=()=>new Promise(r=>requestAnimationFrame(r))
const {lerp:mix,smootherstep:ease,smoothstep:step,clamp}=MathUtils
const anchors=sequence.slice(0,4)
const orbitals=['bank','far']
const canSpend=()=>!navigator.connection?.saveData&&!/2g/.test(navigator.connection?.effectiveType||'')
const still=()=>matchMedia('(prefers-reduced-motion: reduce)').matches

function blend(a,b,t){
  if(t>=1||!a||a.detail||b.detail)return b
  if(t<=0)return a
  const cut=mix(a.cut??76,b.cut??76,t)
  return {view:interpolate(a.view,b.view,t),cut,
    side:b.side??a.side,
    openness:cut>74?0:1,
    diagram:cut<74&&cut>-1?.77:0,
    spread:mix(a.spread||0,b.spread||0,t),
    dusk:mix(a.dusk||0,b.dusk||0,t)}
}

export async function play(canvas,{signal,ready,onEnd,onTime,onBuffer,onError,onPause,onZoom,onSelect,onResident,audio,onSound,onSky,qa=false}){
  let visible=true,wanted=true,paused=still(),moving=false,buffering=false,loadError=false
  let epoch=0,act='home',level=1,time=0,playhead=0,last=0,frame=0,dirty=true,swipe=false
  let start=null,phase=0,span=1,selected=null,waitTime=0,lostTimer=0
  let quality=1,slow=0,fast=0,frames=0,prevEnd=0
  let orbit={yaw:0,alt:0,zoom:1,sx:0,sy:0},side=1
  let momentum=null,baseView=null
  let aimX=0,aimY=0,x=0,y=0
  const pending={},loaded=new Set(),began=performance.now()*.001
  let arrived=false,waitingAt=null,score
  const stage=await makeStage(canvas,{signal,qa,redraw:wake,onSky,
    onStep(k){
      loaded.add(k)
      if(act==='tour'&&loaded.size===sequence.length&&canSpend())onResident?.()
      wake()
    },
    onLoss(){score?.stop();onBuffer(true);lostTimer=setTimeout(()=>onError(Error('Please reload the 3D view')),5200)},
    onRestore(){clearTimeout(lostTimer);onBuffer(false);wake()}
  })
  if(signal.aborted){stage.dispose();signal.throwIfAborted()}
  const pacing=pace(loaded,began)
  score=soundtrack(audio,signal,onSound,pacing)
  let take=defaultTake
  const dock=document.getElementById('dock'),panel=document.getElementById('skyPanel')
  let fit={zoom:1,sx:0,sy:0,roll:0},adjusting=false
  let framing,resizePending=true
  const ro=new ResizeObserver(()=>{
    resizePending=true
    wake()
  })
  ro.observe(canvas)
  if(dock)ro.observe(dock)
  if(panel)ro.observe(panel)
  function stop(){
    score.stop()
    momentum=null
    cancelAnimationFrame(frame)
    frame=0;last=0
  }
  function wake(){
    if(signal.aborted)return
    dirty=true
    if(!frame&&visible&&wanted&&!stage.lost)frame=requestAnimationFrame(loop)
  }
  function sync(){
    visible=!document.hidden
    if(visible&&wanted)wake()
    else stop()
  }
  function freeze(value){
    wanted=!value
    sync()
  }
  document.addEventListener('visibilitychange',sync,{signal})
  window.addEventListener('pageshow',sync,{signal})
  signal.addEventListener('abort',()=>{
    stop()
    clearTimeout(lostTimer)
    ro.disconnect()
    stage.dispose()
  },{once:true})
  const request=key=>{
    if(!pending[key]){
      pacing.begin(key)
      pending[key]=stage.prepare(key).then(()=>pacing.end(key)).catch(err=>{
        delete pending[key]
        throw err
      })
    }
    return pending[key]
  }
  function must(s){
    if(s==='home')return []
    if(s==='flight')return orbitals
    if(s==='tour')return sequence
    if(s==='cutaway')return anchors.slice(0,3)
    return anchors
  }
  async function ensure(view,priority=true){
    try{
      for(const key of must(view)){
        if(signal.aborted||(!priority&&act!=='home')||(priority&&act!==view))return
        if(loaded.has(key))continue
        await request(key)
        await tick()
      }
      if(priority&&view!=='home'&&view===act&&canSpend()&&!signal.aborted)
        stage.fillSky({fade:()=>!paused&&!still(),draw:wake})
    }catch(error){
      if(signal.aborted||!priority||act!==view||loadError)return
      loadError=true
      onError(error)
    }
  }
  function playable(t){
    if(act==='home')return true
    if(act!=='tour')return must(act).every(k=>loaded.has(k))
    return inTime(t,loaded)
  }
  function reset(){
    momentum=baseView=null
    orbit={yaw:0,alt:0,zoom:1,sx:0,sy:0}
    side=1
    onSelect(null)
    onZoom(false)
  }
  function model(kind,dt){
    adjusting=false
    if(kind==='tour'||kind==='home'){
      const shot=kind==='home'?stage.direct(0,time,x,y):launch(stage,playhead,time,x,y,epoch)
      if(shot.release!==undefined)shot.take=take
      return shot
    }
    if(framing?.kind!==kind){
      const aspect=stage.camera.aspect
      const view=arrived&&kind==='flight'?flyout(aspect):overview(kind,aspect,canvas.clientHeight,dock?.offsetTop)
      const end=besideSky(view,kind,panel,dock,canvas.clientWidth,canvas.clientHeight)
      framing={kind,view,from:fit,end,age:start||still()||!readySent?1:0}
    }
    let view=framing.view
    // Keep both low-sun approaches above the wing, preserving a visitor's
    // own orbit and zoom. At high sun return to the original lens.
    if(kind==='flight'&&stage.clock.height){
      const shift=stage.clock.height*(1-step(Math.abs(orbit.alt)+Math.abs(orbit.yaw)+Math.abs(orbit.zoom-1),0,.72))
      view={...view,alt:mix(view.alt,.098,shift)}
    }
    const {from,end}=framing
    if(framing.age<1&&from!==end){
      const t=step(framing.age+=dt/.36,0,1)
      adjusting=t<1
      fit={zoom:mix(from.zoom,end.zoom,t),sx:mix(from.sx,end.sx,t),sy:mix(from.sy,end.sy,t),roll:mix(from.roll,end.roll,t)}
    }else fit=end
    if(fit.zoom!==1||fit.sx||fit.sy||fit.roll)view={...view,width:view.width/fit.zoom,bank:view.bank+fit.roll,
      sx:(view.sx||0)*fit.zoom+fit.sx,sy:(view.sy||0)*fit.zoom+fit.sy}
    const s=Math.sin(view.yaw+orbit.yaw)
    if(side*s<-.25)side*=-1
    const cut=kind==='cutaway'?75-77*level:76
    const spread=kind==='assembly'?level:0
    return {view,spread,side,cut,
      openness:kind==='cutaway'?1:0,diagram:kind==='cutaway'?.95*step(level,0,.052)*(1-step(level,.94,1)):0,
      dusk:kind==='assembly'?.82*step(level,0,.79):0,still:paused}
  }
  // Apply input in camera space after interpolating. A finger landing
  // halfway through an assembly move should not jump to the final pose.
  function turn(frame){
    const v=baseView=frame.view
    const view={...v,yaw:v.yaw+orbit.yaw,alt:clamp(v.alt+orbit.alt,-1.47,1.48),
      width:v.width/orbit.zoom,sx:(v.sx||0)+orbit.sx,sy:(v.sy||0)+orbit.sy,
      bank:(v.bank||0)*(1-step(Math.abs(orbit.yaw)+Math.abs(orbit.alt),0,1.87))}
    return {...frame,view}
  }
  const userMode=()=>act!=='home'&&act!=='tour'
  const running=()=>act==='tour'&&!paused&&!swipe&&visible&&wanted&&!stage.lost
  function sound(){score.toggle(playhead,running()&&waitingAt===null)}
  function pause(value=!paused){
    paused=value
    if(paused)score.stop()
    else if(running()&&waitingAt===null)score.resume(playhead)
    onPause(paused)
    wake()
  }
  function show(next,{at=0,replay=false,progress=1,animate=true,gesture=false}={}){
    const from=act
    if(act===next&&act!=='home'&&!replay&&readySent&&act!=='tour'&&!loadError)return
    const transition=animate&&!still()&&selected?.view&&next!=='tour'&&from!=='tour'
    // Let the last chord ring out only on the uninterrupted handoff.
    const landing=next==='flight'&&from==='tour'&&playhead===duration
    // Keep an active sky on the same side of the aircraft when the visitor
    // returns from Cutaway or Assembly to the closing angle of the tour.
    arrived=landing||!!(arrived&&userMode()&&stage.clock.custom&&next!=='home'&&next!=='tour')
    if(!landing)score.stop()
    act=next
    framing=null
    loadError=false
    reset()
    start=transition?selected:null
    phase=0
    span=from==='home'||next==='home'?1.25:next==='assembly'||from==='assembly'?1.73:1.04
    if(next==='home')stage.clock.leave(start?span:0)
    level=progress
    waitingAt=null
    playhead=next==='tour'?at:0
    epoch=time-playhead
    swipe=false
    if(next==='tour'){
      // Re-read a choice saved in another tab only on entry. An active
      // release must not change its choreography partway through.
      take=opening()
      const coldScore=score.begin(playhead,gesture)
      pacing.reset(coldScore)
      pause(false)
    }
    else if(still())pause(true)
    if(next==='home')aimX=aimY=0
    readySent=false
    ensure(next)
    wake()
  }
  function seek(t){
    if(act!=='tour')return
    score.stop()
    waitingAt=null
    playhead=clamp(t,0,duration)
    onTime(playhead,duration)
    wake()
  }
  function amount(v){
    level=clamp(v,0,1)
    momentum=null
    wake()
  }
  function manipulate(dx=0,dy=0,zoom=1,fx=0,fy=0,pan=false){
    if(!userMode())return
    momentum=null
    onSelect(null)
    if(!pan){
      orbit.yaw+=dx*4.25
      orbit.alt=clamp(orbit.alt+dy*3.48,-1.6,1.35)
    }
    if(zoom!==1){
      let z=clamp(orbit.zoom*zoom,.7,9)
      const ratio=z/orbit.zoom
      const a=baseView||flying(stage.camera.aspect,act)
      const sx=a.sx||0,sy=a.sy||0
      orbit.sx=(orbit.sx+sx+fx)*ratio-fx-sx
      orbit.sy=(orbit.sy+sy-fy)*ratio+fy-sy
      orbit.zoom=z
    }
    if(pan){
      const limit=Math.max(2,orbit.zoom*.81)
      orbit.sx=clamp(orbit.sx-dx,-limit,limit)
      orbit.sy=clamp(orbit.sy+dy,-limit,limit)
    }
    onZoom(Math.abs(orbit.yaw)+Math.abs(orbit.alt)+Math.abs(orbit.sx)+Math.abs(orbit.sy)+Math.abs(orbit.zoom-1)>.0005)
    wake()
  }
  function restore(){
    if(!userMode())return
    phase=0
    start=!still()?selected:null
    span=.74
    reset()
    wake()
  }
  function pick(px,py){
    if(!userMode()||start||buffering||!stage.hit)return
    onSelect(stage.hit(px,py),px,py)
  }
  addGestures(canvas,{signal,manipulate,reset:restore,enabled:userMode,
    drift(u,v){if(act==='home'){aimX=u;aimY=v}},
    dragging:v=>{moving=v;momentum=null;wake()},pick,
    coast(u,v){
      const magnitude=Math.hypot(u,v)
      if(!userMode()||magnitude<.085||still())return
      const scale=Math.min(1,.93/magnitude)
      momentum={u:u*scale,v:v*scale}
      wake()
    }})
  let readySent=false
  function loop(now){
    frame=0
    if(signal.aborted||!wanted||!visible||stage.lost)return
    // Resizing clears WebGL's drawing buffer. Apply layout and quality
    // changes before framing and drawing, never after the final draw.
    if(resizePending){
      resizePending=false
      framing=null
      stage.resize(canvas.clientWidth||innerWidth,canvas.clientHeight||innerHeight,quality)
    }
    const elapsed=last?(now-last)*.001:0
    last=now
    const dt=Math.min(.075,elapsed)
    const advance=!(paused||swipe)
    if(momentum&&userMode()){
      const {u,v}=momentum
      const drop=Math.exp(-dt/.108)
      const delta=.108*(1-drop)
      manipulate(u*delta,v*delta)
      if(Math.hypot(u,v)*drop>.009)momentum={u:u*drop,v:v*drop}
    }
    if(advance)time+=dt
    const rate=act==='tour'&&advance?pacing.softLimit(playhead,dt):1
    const t=waitingAt??(act==='tour'&&advance?score.advance(playhead,dt,rate):playhead)
    // Let a shared sky arrive with the aircraft on a normal connection.
    // A slow optional texture should never block access to the model.
    const blocked=!playable(t)||userMode()&&!readySent&&stage.clock.waiting&&waitTime<4
    // Hold the first missing frame. Repeated play/pause requests for a
    // cold packet would otherwise make a short audible loop.
    if(blocked&&waitingAt===null){waitingAt=t;score.stop()}
    if(!blocked)waitingAt=null
    if(blocked)waitTime+=dt
    else waitTime=0
    if(buffering!==(waitTime>.145)){
      buffering=waitTime>.145
      onBuffer(buffering)
    }
    if(act==='tour'&&!blocked){
      if(t>=duration){
        playhead=duration
        if(advance)onEnd()
      }else playhead=t
      onTime(playhead,duration)
    }
    if(advance){
      const k=1-Math.exp(-dt*3.46)
      x=mix(x,aimX,k)
      y=mix(y,aimY,k)
    }
    stage.clock.advance(dt,advance&&!blocked,userMode()||!!start&&act==='home',act==='flight'?arrived:null)
    let next=blocked?selected||stage.direct(0,time):model(act,dt)
    if(start&&!blocked){
      phase=clamp(phase+dt/span,0,1)
      next=blend(start,next,ease(phase,0,1))
      if(phase>=1)start=null
    }
    if(userMode()&&!blocked)next=turn(next)
    if(advance||dirty||blocked||start){
      stage.draw(next,time,{held:!advance||blocked,stamp:act==='tour'?playhead:undefined,
        preview:act==='home'&&!start&&!next.spread&&!next.openness})
      selected=next
      if(!readySent&&!blocked){
        readySent=true
        ready(act)
      }
      frames++
      const age=performance.now()
      // Estimate sustained missed 60 Hz refreshes. Ignore the first shader
      // uploads, browser resize, tabs becoming visible, and isolated stalls.
      if(frames>32&&!qa&&!blocked&&prevEnd&&age-prevEnd<100&&elapsed>0){
        slow=elapsed>.021?slow+1:Math.max(0,slow-.42)
        fast=elapsed<.018?fast+1:Math.max(0,fast-4)
        if((slow>19&&quality>.7)||(fast>178&&quality<1)){
          quality=clamp(quality+(slow>19?-.11:.085),.69,1)
          slow=fast=0
          resizePending=true
        }
      }
      prevEnd=age
      dirty=false
    }
    if((!paused||start||blocked||moving||momentum||adjusting||resizePending||stage.clock.moving)&&!loadError)wake()
    else last=0
  }
  if(canSpend())tick().then(tick).then(()=>ensure('cutaway',false))
  return {show,seek,amount,freeze,pause,sound,manipulate,reset:restore,stage,
    get paused(){return paused},get act(){return act},get playhead(){return playhead},
    get view(){return selected},get level(){return level},
    get isReady(){return readySent&&!buffering},get frames(){return frames},
    get loaded(){return [...loaded]},get scrubbing(){return swipe},
    set scrubbing(v){swipe=v;if(v)score.stop();wake()}}
}
