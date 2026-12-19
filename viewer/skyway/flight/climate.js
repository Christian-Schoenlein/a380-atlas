import * as T from 'three'
import {artwork} from './print.js'
import {skyMaterial} from './sky.js'
import {leaders,stormCell} from './lightning.js'
import {crystals,windowGlow} from './precipitation.js'
import {cloudBank} from './cloud-bank.js'
import {skyline} from './skyline.js'
import {scenes} from './sky-scenes.js'

const {lerp:mix,smoothstep:step,smootherstep:ease}=T.MathUtils
const V=T.Vector3
const reduced=matchMedia('(prefers-reduced-motion: reduce)')
const nextFrame=()=>new Promise(r=>requestAnimationFrame(r))
export const cruise=17*60+15
const wrap=value=>(value%1440+1440)%1440

// Give the few minutes of rapidly changing light at each horizon more
// screen time when jumping between presets. Playback itself is linear.
function pace(value){
  const m=wrap(value)
  return value+590*(2*Math.floor(value/1440)+step(m,265,402)+step(m,1038,1175))
}
function crossfade(from,to){
  if(from===to)return ()=>to
  // Two daylight choices should always travel through midday. Going from
  // night to sunrise can instead cross midnight on the short arc.
  const daylight=m=>m>=320&&m<=1120
  const last=daylight(from)&&daylight(to)?to:from+wrap(to-from+720)-720
  const a=pace(from),b=pace(last)
  return u=>{
    if(u<=0)return from
    if(u>=1)return to
    const goal=mix(a,b,u)
    let lo=Math.min(from,last),hi=Math.max(from,last)
    for(let i=0;i<18;i++){
      const m=.5*(lo+hi)
      if(pace(m)<goal)lo=m
      else hi=m
    }
    return wrap(.5*(lo+hi))
  }
}

// One clock for the aircraft, the sky and its reflection probe. No wall
// clock deltas accumulate in background tabs or behind the directory.
export function climate({base,sky,air,scene,renderer,camera,link,signal,touch,redraw,report}){
  const skin=air.surface,earth=sky.uniforms.earth.value
  const ambient=sky.sky.material
  const original=skin.sunDirection.value.clone(),power=skin.sunlight.value.clone()
  const exposed=new T.Scene()
  const weather=skin.climate.value,effects=skin.phenomena.value
  const light={sun:original.clone(),weather,phenomena:effects,skies:skin.skies.value,ages:skin.ages.value}
  const views=scenes(skin,report)
  let alps,terrain,terrainError=false,lens
  const cycle=stormCell(report)
  const uniforms={
    ...sky.uniforms,climate:skin.climate,strike:skin.strike,
    phenomena:skin.phenomena,bank:skin.bank,bankView:{value:null},
    skies:skin.skies,ages:skin.ages,bowSun:skin.bowSun,eclipseSun:skin.eclipseSun,sunRadius:{value:.00468},
    sun:{value:light.sun},moon:{value:new V(-.734,-.55,.389).normalize()},
    solar:{value:new T.Vector4()},cloudFill:{value:new V()},cloudBeam:{value:new V()},
    veilColor:{value:new V()},sidereal:{value:0},morning:{value:0},probe:{value:false},leader:{value:0},discharge:{value:new V()},
    scattered:{value:earth},transport:{value:earth},midnight:{value:earth},anvil:{value:earth},
    leaders:{value:null},chart:{value:new T.Vector4()},survey:{value:new V()},
    alpine:{value:earth},chamonix:{value:earth},harbour:{value:earth},streets:{value:earth},overcast:{value:earth},
    suburbs:{value:earth},lamps:{value:earth},approach:{value:earth},localMaps:{value:new T.Vector2()}
  }
  let material,probe,ice,windows,loading,ready=false,disposed=false,requested
  let minute=cruise,storm=0,mixIn=0,running=false,transition,side=1,dirty=false
  let cloud=0,polar=0,cloudAge=0,auroraAge=0,windowSide=0,windowTime=0,bank,occupied=0
  let lastMinute,lastStorm,lastSide,lastTravel
  const lastSky=new V(),lastAge=new V()
  let moving=false,elapsed=0
  const cache=new Set()
  let upload=Promise.resolve(),decode=Promise.resolve()
  async function load(name,field,ground=false){
    if(cache.has(field))return
    const width=touch&&name!=='sky'?({alpine:1792,chamonix:2304,harbour:1792,streets:3072,suburbs:2304,lamps:2048}[field]||2560):0
    const limit=AbortSignal.any?AbortSignal.any([signal,AbortSignal.timeout(24000)]):signal
    const res=await fetch(base+name+'.webp',{signal:limit})
    if(!res.ok)throw Error('Missing sky '+name)
    const blob=await res.blob()
    // Keep at most one full 4K bitmap and its conversion canvas in flight.
    const job=decode.then(()=>artwork(blob,limit,['streets','suburbs','lamps','chamonix'].includes(field)?0:-1,true,width))
    decode=job.then(()=>{},()=>{})
    const img=await job
    if(ground){
      img.anisotropy=touch?2:4
    }else{
      if(name!=='sky')img.wrapS=T.RepeatWrapping
      img.generateMipmaps=false
      img.minFilter=T.LinearFilter
    }
    // Spread large texture uploads across frames on mobile GPUs.
    await (upload=upload.then(nextFrame))
    if(disposed||signal.aborted){img.dispose();return}
    try{renderer.initTexture(img)}
    catch(e){img.dispose();throw e}
    uniforms[field].value=img
    cache.add(field)
  }
  const requests=new Set()
  const fade={harbour:0,streets:0,suburbs:0,lamps:0,alpine:0,chamonix:0}
  const layers=Object.keys(fade)
  let blocks
  // These are optional refinements. Keep the four independent panoramic
  // skies playable as they arrive, even offline or with a partial cache.
  function request(field,job){
    if(disposed||requests.has(field)||cache.has(field))return
    requests.add(field)
    job().then(()=>{
      if(disposed||signal.aborted)return
      lastSide=null
      redraw()
    }).catch(()=>{}).finally(()=>requests.delete(field))
  }
  function landscape(minute,cycle){
    request('overcast',()=>load('cloud-deck','overcast'))
    request('harbour',()=>load('harbour','harbour',true))
    if(!blocks)request('skyline',async()=>{
      const city=await skyline({base,signal,uniforms,link,scene})
      if(disposed||signal.aborted){city.dispose();return}
      blocks=city
    })
    // A night-time visitor doesn't download the daylight close-up.
    // The solar clock prefetches both layers before the terminator.
    const noon=Math.abs(minute-720)
    if(cycle||noon>303){
      request('streets',()=>load('streets','streets',true))
      request('lamps',()=>load('lamps','lamps',true))
    }
    if(cycle||noon<360)request('suburbs',()=>load('approach','suburbs',true))
  }
  async function compile(){
    await nextFrame()
    signal.throwIfAborted()
    if(!material){
      uniforms.leaders.value=leaders()
      material=skyMaterial(uniforms,true)
      const dome=new T.Mesh(sky.sky.geometry,material)
      dome.frustumCulled=false
      exposed.add(dome)
      ice=crystals(touch)
      windows=windowGlow(air)
    }
    const scratch=new T.Scene()
    scratch.children=[exposed,ice.mesh,windows.mesh]
    await link(scratch)
  }
  function warm(){
    const scratch=new T.Scene()
    const target=new T.WebGLRenderTarget(4,4,{samples:4})
    const before=renderer.getRenderTarget()
    const effects=[ice.mesh,windows.mesh]
    scratch.children=[exposed,...effects]
    for(const obj of effects)obj.visible=true
    try{
      renderer.setRenderTarget(target)
      renderer.render(scratch,camera)
    }finally{
      for(const obj of effects)obj.visible=false
      renderer.setRenderTarget(before)
      target.dispose()
    }
    scene.add(...effects)
  }
  function prepare(){
    if(loading||disposed||ready)return loading
    report?.({loading:true})
    loading=Promise.allSettled([compile(),load('sky','scattered'),load('clouds','transport'),
      load('midnight','midnight'),load('storm','anvil')]).then(status=>{
      if(disposed||signal.aborted)return
      loading=null
      if(status.every(item=>item.status==='fulfilled')){
        try{warm();ready=true}
        catch(error){console.warn('Sky:',error)}
      }
      if(!ready){
        requested=null
        report?.({loading:false,error:true})
        redraw()
        return
      }
      if(requested)change(...requested)
      if(!requested)report?.({loading:false})
      redraw()
    })
    return loading
  }
  // Mont Blanc needs a separate elevation mesh. Keep
  // the current sky alive until the terrain and both shaders are ready.
  function relief(){
    if(terrain)return
    report?.({loading:true})
    terrain=import('./alps.js').then(({loadAlps})=>{
      signal.throwIfAborted()
      return loadAlps({base,signal,renderer,link,touch,scene,camera,vapor:sky.uniforms.vapor.value,
        coverMap:uniforms.alpine,detailMap:uniforms.chamonix})
    }).then(chart=>{
      if(disposed||signal.aborted){chart.dispose();return}
      alps=chart
    }).catch(error=>{
      if(!disposed&&!signal.aborted)console.warn('Mont Blanc:',error)
    }).finally(()=>{
      terrain=null
      if(disposed||signal.aborted||!requested)return
      const next=requested
      requested=null
      terrainError=!alps
      report?.({loading:false,error:terrainError})
      if(alps)activate(...next)
      redraw()
    })
  }
  function change(state,seconds=0){
    if(!ready){
      requested=state.active?[state,seconds]:null
      if(requested)prepare()
      return
    }
    // The DEM is sufficient to open the scene. The two optional surface
    // maps join it independently, so poor reception cannot stall the view.
    if(state.active&&state.effect==='alpenglow'){
      request('alpine',()=>load('alpine','alpine',true))
      request('chamonix',()=>load('chamonix','chamonix',true))
      if(!alps){
        requested=[state,seconds]
        relief()
        return
      }
    }
    activate(state,seconds)
  }
  function activate(state,seconds){
    const {active,cycle,minute:target,effect}=state
    if(terrainError||terrain&&requested){
      terrainError=false
      report?.({loading:false})
    }
    requested=null
    if(active&&!['storm','alpenglow','eclipse'].includes(effect))landscape(target,cycle)
    views.change(state)
    running=active&&cycle
    if(effect==='clouds'&&!cloud&&transition?.cloud!==1)cloudAge=0
    // Blend in and out of the original artwork at a fixed solar angle.
    // Only sweep through the intervening hours between two chosen times.
    const at=crossfade(!mixIn&&active?target:minute,active?target:minute)
    transition={at,
      first:storm,final:active?(effect==='storm'?1:0):storm,begin:mixIn,end:active?1:0,
      fromCloud:cloud,cloud:active&&effect==='clouds'?1:0,
      fromPolar:polar,polar:active&&effect==='polar'?1:0,
      age:0,duration:reduced.matches?0:seconds}
    redraw()
  }
  function advance(dt,playing,flying,flyout,seatSide=0){
    moving=false
    elapsed=0
    if(!seatSide||occupied!==seatSide)windowTime=0
    occupied=windowSide=seatSide
    if(!ready)return
    if(flying){
      const shifting=!!transition
      let progress=1
      if(flyout!==null)side=flyout?-1:1
      if(transition){
        const tr=transition
        const u=tr.duration?ease(tr.age+=dt,0,tr.duration):1
        progress=u
        minute=tr.at(u)
        storm=mix(tr.first,tr.final,u)
        cloud=mix(tr.fromCloud,tr.cloud,u)
        polar=mix(tr.fromPolar,tr.polar,u)
        mixIn=mix(tr.begin,tr.end,u)
        if(u>=1){
          transition=null
          if(!mixIn)storm=0
        }
        moving=!!transition
      }else if(running&&playing){
        minute=wrap(minute+20*dt)
        report?.({minute})
      }
      views.advance(dt,playing,progress,shifting)
      elapsed=playing?dt:0
      if(cloud>0){
        // A paused or reduced-motion first visit should catch the lit
        // edge of a bank, without moving the visitor's camera.
        if(!cloudAge&&!playing)cloudAge=3.06
        cloudAge+=elapsed
      }
      if(polar>0)auroraAge+=elapsed
      if(windowSide){
        if(!windowTime&&!playing)windowTime=4.8
        windowTime+=elapsed
      }
    }
    const alpha=flying?mixIn:0
    if(!alpha&&!dirty)return
    dirty=alpha>0
    weather.set(alpha,storm,0,0)
    sky.sky.material=alpha?material:ambient
    skin.atmosphere.value=earth
    if(!alpha){
      effects.set(0,0,0,0)
      skin.bank.value.z=0
      views.reset()
      blocks?.update()
      alps?.update(views.ridge)
      light.sun.copy(original)
      windows.mesh.visible=ice.mesh.visible=false
      skin.sunDirection.value.copy(original)
      skin.sunlight.value.copy(power)
      skin.skyGain.value.setScalar(1)
      skin.groundGain.value.setScalar(1)
      return
    }
    const stride=reduced.matches||!playing?1:dt/.74
    for(const layer of layers){
      if(fade[layer]===1||!cache.has(layer))continue
      if(layer==='harbour'&&!cache.has('overcast'))continue
      fade[layer]=Math.min(1,fade[layer]+stride)
      moving=true
    }
    illuminate()
  }
  const lamp=new V(),energy=new V(),bolt=new V(1,-.348,.174).normalize()
  const tint=new V(),lower=new V(),white=new V(1,1,1),thunderhead=new V(.159,.255,.466)
  function illuminate(){
    const a=minute*Math.PI/720
    // A virtual flight clock, independent of latitude. The aircraft course
    // curves between the two low-angle approaches, with high sun abeam.
    const rise=1-step(minute,640,800)
    const z=-.851*Math.cos(a)-.024
    const high=step(z,.012,.72)
    const golden=1-step(Math.abs(z+.016),.005,.168)
    const dark=step(-z,.049,.153)
    weather.z=dark
    const position=(cloudAge+1.4)%10.8*25-121
    effects.set(cloud*mixIn,position,polar*mixIn*dark,auroraAge)
    // At a window we bank into the light, then settle into a slow drift.
    // Keep the sun, its reflection and the light on the reveal in sync.
    const roll=windowSide&&!reduced.matches?1-ease(windowTime,0,3.8):0
    const drift=windowSide?Math.sin(.36*windowTime)*.083:0
    const heading=windowSide?windowSide*(1.17-.22*roll+drift):-mix(.682,.735,cloud)*side
    const az=mix(windowSide?heading:mix(heading,-.403*side,rise),-1.666*(windowSide?-windowSide:side),high)
    const apparent=z+(windowSide?.049*golden:0)
    const radius=Math.sqrt(1-apparent*apparent)
    const sun=uniforms.sun.value.set(Math.cos(az)*radius,Math.sin(az)*radius,apparent)
    const layer=z<0?Math.max(0,20+100*z):20+43*(Math.sqrt(.0529+3.08*z)-.23)/1.54
    uniforms.solar.value.set(high,layer,golden,windowSide?-windowSide:side)
    uniforms.sidereal.value=a
    uniforms.morning.value=rise
    const glow=step(z,-.115,-.006)
    const beam=uniforms.cloudBeam.value
    const fill=uniforms.cloudFill.value
    fill.set(.196,.32,.566).lerp(tint.set(.087,.091+.067*rise,.154+.13*rise),1-step(z,-.013,.185))
      .lerp(tint.set(.041,.045,.112),1-step(z,-.091,-.019))
    beam.set(.77,.74,.72).lerp(tint.set(1.22,.31+.36*rise,.087+.296*rise),golden)
      .lerp(tint.set(.92,.165,.058),1-step(z,-.054,-.014)).multiplyScalar(glow)
    // The below-horizon glow lasts longer in the upper atmosphere.
    const twilight=step(z,-.088,.054)
    energy.set(3.22,2.98,2.68).lerp(tint.set(3.64,1.11+.53*rise,.32+.44*rise),golden)
      .multiplyScalar(.12+.88*step(z,-.064,.01))
    const moon=uniforms.moon.value
    lamp.copy(sun).lerp(moon,step(-z,.049,.158)).normalize()
    energy.lerp(tint.set(.355,.63,1.07),dark)
    lamp.lerp(bolt,storm).normalize()
    energy.lerp(tint.set(.52,.61,.785).multiplyScalar(1-.63*dark),storm)
    const altitude=step(z,-.01,.36)
    tint.set(1.49,1.74,1.93).lerp(lower.set(.79,.76,.899),1-altitude)
      .lerp(lower.set(.32,.44,.67),1-twilight)
    tint.x*=1+golden*.19
    tint.z*=1-golden*.10
    tint.lerp(lower.set(.166,.274,.481),dark)
    tint.lerp(lower.set(.58,.72,.92).lerp(thunderhead,dark),storm)
    lens??=views.aim('flight',side,camera.aspect)
    views.lighting({minute,side,windowSide,alpha:mixIn,weather,lamp,energy,tint,lens})
    uniforms.sunRadius.value=lens.radius
    skin.skyGain.value.copy(white).lerp(tint,mixIn)
    lower.copy(tint).multiplyScalar(.83+.12*high)
    lower.x+=golden*.295+dark*.105
    lower.y+=golden*.083+dark*.038
    lower.z*=1-.192*golden
    // The amber street grid contributes to diffuse light on downward-
    // facing surfaces, in addition to the specular probe on the paint.
    const bounce=weather.z*fade.harbour*fade.streets*(1-storm)*(1-views.alpine)*(1-views.eclipse)
    lower.x+=.39*bounce
    lower.y+=.13*bounce
    lower.z+=.028*bounce
    views.bounce(lower,tint,weather.z)
    skin.groundGain.value.copy(white).lerp(lower,mixIn)
    skin.sunDirection.value.copy(original).lerp(lamp,mixIn).normalize()
    skin.sunlight.value.copy(power).lerp(energy,mixIn)
    uniforms.veilColor.value.set(.968,.979,1.).lerp(lower.set(1.,.668+.13*rise,.519+.20*rise),golden)
      .multiplyScalar(.59+.41*twilight).lerp(lower.set(.24,.336,.515),dark)
      .lerp(lower.set(.49,.567,.68).multiplyScalar(1-.64*dark),storm)
  }
  function capture(time,glow,clearance=0,heading,seat){
    if(!weather.x)return
    if(alps){
      const ridge=views.ridge
      ridge.heading=heading
      ridge.station=seat?.x
      alps.update(ridge,ease(fade.alpine,0,1),ease(fade.chamonix,0,1))
    }
    const courseAngle=windowSide?-(1.14-(seat?.bearing||0))*windowSide:.615*side
    const a=courseAngle+.086
    const t=time*.039
    uniforms.chart.value.set(-23.3-3.1*Math.sin(t),-1.6+2.7*(1.-Math.cos(t)),Math.cos(a),Math.sin(a))
    const falloff=(1.-views.alpine)*(1.-storm)*(1.-views.eclipse)
    const lights=ease(fade.streets,0,1)
    // The daylight aerial survey and the individual night lamps share a
    // texture unit. At the handoff the wider area chart is fully visible.
    const z=uniforms.sun.value.z
    const detail=step(z,.034,.125)*ease(fade.suburbs,0,1)-step(-z,-.034,.036)*ease(fade.lamps,0,1)
    uniforms.approach.value=(detail<0?uniforms.lamps:uniforms.suburbs).value
    uniforms.localMaps.value.set(lights,detail)
    const weight=ease(fade.harbour,0,1)*mix(1,lights,weather.z)
    uniforms.survey.value.set(6.32,weight*falloff,camera.near)
    blocks?.update()
    cycle(elapsed,storm,!reduced.matches,camera,uniforms)
    // Both sides of a focus pull draw at the same instant.
    elapsed=0
    const p=effects.y
    const cover=effects.x*step(p,-116,-82)*(1-step(p,89,145))
    const hand=windowSide||side
    skin.bank.value.set(hand,clearance,cover,6*Math.sin(cloudAge*.34))
    if(cover>.001){
      const {x:day,z:warm}=uniforms.solar.value
      const brightness=1-weather.z
      skin.shadeColor.value.set(.033,.023,.058).lerp(tint.set(.095,.152,.236),day)
        .multiplyScalar(.16+.84*brightness)
      skin.fillColor.value.set(.29,.32,.4).lerp(tint.set(.42,.198,.16),warm)
        .multiplyScalar(.092+.908*brightness)
      skin.beamColor.value.set(1.,.992,1.).lerp(tint.set(1.,.413,.103),warm)
        .lerp(lower.set(.094,.166,.32),weather.z).multiplyScalar(1.82-.8*day)
      bank??=cloudBank({renderer,uniforms,skin,touch})
      bank.render()
    }
    const canvas=renderer.domElement
    windows.update(weather.x*glow*Math.max(weather.z,.28*storm),canvas.height)
    ice.update(time,weather,windowSide?1:glow,canvas,views.precipitation)
    // The probe is small and only needs updates on a change of illumination
    // or a substantial translation. Glossy materials use its linear mip chain.
    if(!probe){
      const size=touch?512:1024
      probe=new T.WebGLRenderTarget(size,size/2,{
        depthBuffer:false,generateMipmaps:true,minFilter:T.LinearMipmapLinearFilter,
        wrapS:T.RepeatWrapping})
    }
    const course=windowSide?windowSide*2:side
    if(!lastSide||Math.abs(lastMinute-minute)>.88||Math.abs(lastStorm-storm)>.027||
      lastSky.distanceToSquared(light.skies)>.0009||lastAge.distanceToSquared(light.ages)>.0004||
      lastSide!==course||Math.abs(time-lastTravel)>(windowSide||effects.z||views.shower?.32:1.24)){
      const before=renderer.getRenderTarget()
      uniforms.probe.value=true
      const strength=weather.w
      weather.w=0
      renderer.setRenderTarget(probe)
      try{renderer.render(exposed,camera)}
      finally{
        renderer.setRenderTarget(before)
        weather.w=strength
        uniforms.probe.value=false
      }
      lastMinute=minute;lastStorm=storm;lastSide=course;lastTravel=time
      lastSky.copy(light.skies)
      lastAge.copy(light.ages)
    }
    skin.atmosphere.value=probe.texture
  }
  function dispose(){
    disposed=true
    for(const field of cache)uniforms[field].value.dispose()
    uniforms.leaders.value?.dispose()
    ice?.dispose()
    windows?.dispose()
    bank?.dispose()
    alps?.dispose()
    blocks?.dispose()
    sky.sky.material=ambient
    material?.dispose()
    probe?.dispose()
  }
  return {advance,prepare,change,capture,dispose,light,views,
    get shower(){return views.shower},
    aim(kind){
      if(views.eclipse||views.shower)return views.aim(kind,side,camera.aspect)
    },
    vantage(seat,exterior){
      if(!weather.x)return
      const hand=Math.sign(seat?.y||0)
      const next=hand?views.aim('window',hand,camera.aspect,seat.bearing):exterior||lens
      if(windowSide===hand&&next.az===lens.az&&next.bow===lens.bow&&next.radius===lens.radius)return
      windowSide=hand
      lens=next
      lastSide=null
      illuminate()
    },
    leave(duration){change({active:false,minute},duration)},
    restore(){lastSide=null;bank?.restore()},
    get moving(){return moving},
    get waiting(){return !!requested},
    get changing(){return moving||(running||windowSide)&&elapsed>0},
    get polar(){return effects.z},
    get clouds(){return effects.x},
    get crossing(){return -Math.cos(cloudAge*Math.PI/5.4)},
    get shimmer(){return Math.sin(auroraAge*.235-.81)},
    get lean(){return reduced.matches?0:1-ease(windowTime,0,4.8)},
    get custom(){return weather.x},
    get ready(){return ready},
    get height(){return weather.x*(1-step(Math.abs(uniforms.sun.value.z),.075,.46)+.45*uniforms.solar.value.x)*(1-weather.y*.72)},
    get haze(){return uniforms.veilColor.value}}
}
