import {MathUtils} from 'three'
import {interpolateLens} from './sky-scenes.js'
import {overview,besideSky,seatFraming,weatherView,sceneView,assemblyEclipse} from './framing.js'
import {defaultTake,opening} from './choices.js'
import {makeStage} from './stage.js'
import {interpolate,flying} from './director.js'
import {addGestures} from './gestures.js'
import {pace} from './pacing.js'
import {launch,flyout,sequence,duration,playable as inTime} from './launch.js'
import {soundtrack} from './score.js'
import {modes,wingSeat,panesPerSide,still} from './views.js'

export {duration}
export const acts=['home','tour',...modes]
const tick=()=>new Promise(r=>requestAnimationFrame(r))
const {lerp:mix,smootherstep:ease,smoothstep:step,clamp}=MathUtils
const anchors=sequence.slice(0,4)
const orbitals=['bank','far']
const byGlass=[...orbitals,'window']
const canSpend=()=>!navigator.connection?.saveData&&!/2g/.test(navigator.connection?.effectiveType||'')

// From the aft rows, look forward along the trailing edge.
const bearing=(x,views,aspect)=>{
  const aft=step(x,29.8,50)
  const yaw=-.79*aft
  // Keep a gap beside the nearest engine. Farther back the mountain
  // is framed below the wingtip, even on a narrow phone.
  const portrait=1-step(aspect,.47,1.3)
  const alpine=mix(yaw,-.197-(.329-.143*portrait)*aft,views.alpine)
  return mix(alpine,-.102-.525*aft,views.shower+views.eclipse)
}

// Put the actual pane in the centre of the frame before the close focus
// pull. The lens approaches from above the wing, on the selected side.
function embark(outside,inside,u){
  if(u>=.92)return inside
  const {x,y,z}=inside.seat
  const focus={aim:[x,y,z],yaw:Math.sign(y)*Math.PI*.5,alt:.09,bank:0,width:.83,distance:1.75}
  // Close the shell while there is still room between the camera and
  // the separated decks. Circling the nose at close range clips the skin.
  const align=outside.spread>0||outside.openness>0||Math.sin(outside.view.yaw)*y<0
  const start=align?.18:0
  const approach=blend(outside,{view:focus},align?ease(u,0,.39):ease(u,0,.92))
  if(align){
    approach.view=interpolate(outside.view,focus,ease(u,start,.92))
    approach.view.yaw=interpolate(outside.view,focus,ease(u,0,.59)).yaw
  }
  approach.lens=outside.lens
  const lead=ease(u,start,.73)
  approach.view.aim=outside.view.aim.map((v,i)=>mix(v,focus.aim[i],lead))
  approach.view.alt+=.21*Math.sin(Math.PI*lead)
  const mixIn=step(u,align?.55:.45,.91)
  return mixIn?{...approach,into:inside,mix:mixIn}:approach
}
function blend(a,b,t){
  if(t>=1||!a)return b
  if(t<=0)return a
  if(a.seat&&b.seat){
    // Different stations can look out opposite sides of the aircraft.
    // Pull focus between the panes without sliding through the cabin.
    if(a.seat.index!==b.seat.index)return {...a,into:b,mix:t}
    const seat={...b.seat}
    for(const k of ['yaw','pitch','progress'])seat[k]=mix(a.seat[k],seat[k],t)
    return {...b,seat}
  }
  if(a.seat&&b.view)return embark(b,a,1-t)
  if(b.seat&&a.view)return embark(a,b,t)
  if(a.detail||b.detail)return b
  const cut=mix(a.cut??76,b.cut??76,t)
  return {view:interpolate(a.view,b.view,t),cut,lens:interpolateLens(a.lens,b.lens,t),
    side:b.side??a.side,
    openness:cut>74?0:1,
    diagram:cut<74&&cut>-1?.77:0,
    spread:mix(a.spread||0,b.spread||0,t),
    dusk:mix(a.dusk||0,b.dusk||0,t)}
}

export async function play(canvas,{signal,ready,onEnd,onTime,onBuffer,onError,onPause,onZoom,onSelect,onResident,audio,onSound,onSky,qa=false}){
  let visible=true,wanted=true,paused=still(),moving=false,buffering=false,loadError=false
  let epoch=0,act='home',level=1,time=0,playhead=0,last=0,frame=0,dirty=true,swipe=false
  let start=null,handoff=null,phase=0,span=1,selected=null,waitTime=0,lostTimer=0
  let quality=1,slow=0,fast=0,frames=0,prevEnd=0
  let orbit={yaw:0,alt:0,zoom:1,sx:0,sy:0},side=1
  let seatIndex=wingSeat,returnOrbit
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
    if(s==='window')return byGlass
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
      if(view==='tour'&&act===view&&!signal.aborted)stage.resources.window.prepareGlass()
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
  function zoomChanged(){
    onZoom(Math.abs(orbit.yaw)+Math.abs(orbit.alt)+Math.abs(orbit.sx)+Math.abs(orbit.sy)+Math.abs(orbit.zoom-1)>.0005)
  }
  function model(kind,dt){
    adjusting=false
    if(kind==='tour'||kind==='home'){
      const shot=kind==='home'?stage.direct(0,time,x,y):launch(stage,playhead,time,x,y,epoch)
      if(shot.release!==undefined)shot.take=take
      return shot
    }
    const event=!!panel&&!panel.hidden&&panel.classList.contains('eclipsing')
    if(framing?.kind!==kind||framing.event!==event){
      const aspect=stage.camera.aspect
      const {clientWidth:w,clientHeight:h}=canvas
      const view=kind==='window'?null:arrived&&kind==='flight'?flyout(aspect):overview(kind,aspect,h,dock?.offsetTop)
      const end=view?besideSky(view,kind,panel,dock,w,h):seatFraming(panel,dock,w,h)
      framing={kind,event,view,from:fit,end,age:start||still()||!readySent?1:0}
    }
    const {from,end}=framing
    if(framing.age<1&&from!==end){
      const t=step(framing.age+=dt/.36,0,1)
      adjusting=t<1
      fit={zoom:mix(from.zoom,end.zoom,t),sx:mix(from.sx,end.sx,t),sy:mix(from.sy,end.sy,t),roll:mix(from.roll,end.roll,t)}
    }else fit=end
    let view=framing.view
    const sky=stage.clock
    if(kind==='window'){
      const station=stage.pane(seatIndex)
      const progress=clamp(orbit.zoom-.43-.31*sky.lean,0,1)
      const base=bearing(station.x,sky.views,stage.camera.aspect)
      const pitch=orbit.alt+.086*sky.polar+.09*sky.views.alpine+.084*sky.shower+.089*sky.views.eclipse
      return {detail:'window',seat:{...station,bearing:base,yaw:base+orbit.yaw,pitch,
        sx:fit.sx,sy:fit.sy,progress}}
    }
    // Keep the low sun above the wing, yielding to a visitor's own orbit.
    if(kind==='flight'&&sky.custom){
      const free=1-step(Math.abs(orbit.alt)+Math.abs(orbit.yaw)+Math.abs(orbit.zoom-1),0,.72)
      view={...view,alt:mix(view.alt,.098,sky.height*free)}
      if(sky.clouds)view=interpolate(view,weatherView(framing.view,false,sky.crossing,stage.camera.aspect),sky.clouds*free)
      if(sky.polar)view=interpolate(view,weatherView(framing.view,true,sky.shimmer,stage.camera.aspect),sky.polar*free)
      const {alpine,shower,eclipse,sweep,drift,position}=sky.views
      const angle=(id,t)=>sceneView(framing.view,id,t,stage.camera.aspect)
      if(alpine)view=interpolate(view,angle('alpenglow',sweep),alpine*free)
      if(shower)view=interpolate(view,angle('sunshower',drift),shower*free)
      if(eclipse)view=interpolate(view,angle('eclipse',2*position-1),eclipse*free)
    }
    if(kind==='assembly'&&sky.views.eclipse)
      view=interpolate(view,assemblyEclipse(view,stage.camera.aspect),sky.views.eclipse)
    if(fit.zoom!==1||fit.sx||fit.sy||fit.roll)view={...view,width:view.width/fit.zoom,bank:view.bank+fit.roll,
      sx:(view.sx||0)*fit.zoom+fit.sx,sy:(view.sy||0)*fit.zoom+fit.sy}
    const s=Math.sin(view.yaw+orbit.yaw)
    if(side*s<-.25)side*=-1
    const cut=kind==='cutaway'?75-77*level:76
    const spread=kind==='assembly'?level:0
    return {view,spread,side,cut,lens:sky.aim(kind),
      openness:kind==='cutaway'?1:0,diagram:kind==='cutaway'?.95*step(level,0,.052)*(1-step(level,.94,1)):0,
      dusk:kind==='assembly'?.82*step(level,0,.79):0,still:paused}
  }
  // Apply input in camera space after interpolating. A finger landing
  // halfway through an assembly move should not jump to the final pose.
  function turn(frame){
    if(act==='window'||!frame.view||frame.into)return frame
    const v=baseView=frame.view
    const view={...v,heading:v.yaw,yaw:v.yaw+orbit.yaw,alt:clamp(v.alt+orbit.alt,-1.47,1.48),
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
  function show(next,{at=0,replay=false,progress=1,animate=true,gesture=false,pane=wingSeat}={}){
    const from=act
    if(act===next&&act!=='home'&&!replay&&readySent&&act!=='tour'&&!loadError)return
    const transition=animate&&!still()&&(selected?.view||selected?.seat)&&next!=='tour'&&from!=='tour'
    // Let the last chord ring out only on the uninterrupted handoff.
    const landing=next==='flight'&&from==='tour'&&playhead===duration
    // Keep an active sky on the same side of the aircraft when the visitor
    // returns from Cutaway or Assembly to the closing angle of the tour.
    arrived=landing||!!(arrived&&userMode()&&(stage.clock.custom||from==='window'||next==='window')&&next!=='home'&&next!=='tour')
    if(next==='window'&&from!=='flight')arrived=pane<panesPerSide
    if(!landing)score.stop()
    act=next
    if(next==='window'){
      seatIndex=pane
      returnOrbit=from==='flight'?orbit:null
    }
    framing=null
    loadError=false
    reset()
    if(next==='flight'&&from==='window'&&returnOrbit){
      orbit=returnOrbit
      zoomChanged()
    }
    // Another tap during a dive can leave the lens a metre from the
    // shell. Re-aiming at the opposite pane from there traverses the hull.
    handoff=transition&&start&&(from==='window'||start.seat||selected.into?.seat||selected.handoff)?
      {source:selected}:null
    start=transition?(selected.mix>.5&&selected.into?selected.into:selected):null
    phase=0
    const both=[from,next]
    span=handoff?.48:from==='window'&&next==='window'?.62:
      both.includes('window')?(both.includes('assembly')||both.includes('cutaway')?2.78:2.08):
      both.includes('home')?1.25:both.includes('assembly')?1.73:1.04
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
    if(act==='window'){
      const base=bearing(stage.pane(seatIndex).x,stage.clock.views,stage.camera.aspect)
      orbit.yaw=clamp(orbit.yaw+dx*(seatIndex<panesPerSide?1.51:-1.51),-.97-base,.26-base)
      orbit.alt=clamp(orbit.alt+dy*1.14,-.21,.33)
      orbit.zoom=clamp(orbit.zoom+.68*Math.log(zoom),.43,1.43)
      zoomChanged()
      wake()
      return
    }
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
    zoomChanged()
    wake()
  }
  function restore(){
    if(!userMode())return
    phase=0
    handoff=null
    start=!still()?selected:null
    span=.74
    reset()
    wake()
  }
  function pick(px,py){
    if(!userMode()||act==='window'||start||buffering||!stage.hit)return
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
    const blocked=!playable(t)||userMode()&&!readySent&&stage.clock.waiting&&waitTime<9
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
    const seatSide=act==='window'?(seatIndex<panesPerSide?-1:1):Math.sign(start?.seat?.y||0)
    stage.clock.advance(dt,advance&&!blocked,userMode()||!!start&&act==='home',act==='flight'?arrived:null,seatSide)
    let next=blocked?selected||stage.direct(0,time):model(act,dt)
    // On the way out, return to the exact exterior angle that was tapped.
    // Applying a saved orbit after the dive would pull the pane off centre.
    const returning=start?.seat&&userMode()&&next.view&&!blocked
    if(returning)next=turn(next)
    if(start&&!blocked){
      phase=clamp(phase+dt/span,0,1)
      if(handoff){
        if(phase<1)next={...next,handoff,opacity:step(phase,0,1)}
      }else{
        const boarding=start.seat?.index!==next.seat?.index
        next=blend(start,next,boarding?phase:ease(phase,0,1))
      }
      if(phase>=1)start=handoff=null
    }
    if(userMode()&&!blocked&&!returning)next=turn(next)
    if(advance||dirty||blocked||start){
      // A late texture can request another draw during this one, even if
      // the visitor has paused on a window before the reflection fades in.
      dirty=false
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
