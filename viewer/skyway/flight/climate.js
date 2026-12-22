import * as T from 'three'
import {artwork} from './print.js'
import {skyMaterial} from './sky.js'
import {leaders,starChart,stormCell} from './lightning.js'
import {crystals,windowGlow} from './precipitation.js'
import {cloudBank} from './cloud-bank.js'
import {traffic} from './traffic.js'
import {streets} from './streets.js'
import {boroughs} from './boroughs.js'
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
    equator:{value:new T.Matrix3()},chartMix:{value:0},
    leaders:{value:null},cells:{value:earth},stormDepth:{value:0},passage:{value:0},chart:{value:new T.Vector4()},survey:{value:new V()},structures:{value:new V()},
    alpine:{value:earth},chamonix:{value:earth},bossons:{value:earth},harbour:{value:earth},streets:{value:earth},streetChart:{value:earth},yards:{value:earth},yardLight:{value:0},overcast:{value:earth},
    quays:{value:earth},quayMix:{value:0},
    suburbs:{value:earth},lamps:{value:earth},approach:{value:earth},localMaps:{value:new T.Vector2()}
  }
  let material,probe,ice,windows,loading,ready=false,disposed=false,requested
  let minute=cruise,storm=0,mixIn=0,running=false,transition,side=1,dirty=false
  let cloud=0,polar=0,cloudAge=0,auroraAge=0,windowSide=0,windowTime=0,bank,occupied=0
  let lastMinute,lastStorm,lastSide,lastTravel
  const lastSky=new V(),lastAge=new V()
  let moving=false,elapsed=0,departure
  const cache=new Set()
  let upload=Promise.resolve(),decode=Promise.resolve()
  async function load(name,field,ground=false){
    if(cache.has(field))return
    const width=touch&&name!=='sky'?({alpine:1792,chamonix:2304,bossons:1920,harbour:1792,streets:3072,yards:2048,suburbs:2304,lamps:2048,quays:1024,cells:1536}[field]||2560):0
    const limit=AbortSignal.any?AbortSignal.any([signal,AbortSignal.timeout(24000)]):signal
    const res=await fetch(base+name+'.webp',{signal:limit})
    if(!res.ok)throw Error('Missing sky '+name)
    const blob=await res.blob()
    // Keep at most one full 4K bitmap and its conversion canvas in flight.
    const channel=field==='suburbs'||field==='lamps'||field==='quays'?-2:field==='streets'||field==='yards'||field==='chamonix'||field==='bossons'?0:-1
    const job=decode.then(()=>artwork(blob,limit,channel,true,width))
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
  const requests=new Map()
  const fade={cells:0,stars:0,harbour:0,quays:0,streets:0,yards:0,suburbs:0,lamps:0,alpine:0,chamonix:0,bossons:0,arve:0,skyline:0,boroughs:0,gardens:0,traffic:0}
  const layers=Object.keys(fade)
  let blocks,town,cars,gardens,lookingDown=false,detailTimer
  let mappedStars=false
  function available(layer){
    if(layer==='arve')return alps?.lit
    if(layer==='stars')return mappedStars
    if(layer==='harbour')return cache.has('harbour')&&cache.has('overcast')
    if(layer==='skyline')return blocks
    if(layer==='boroughs')return town
    if(layer==='traffic')return cars
    if(layer==='gardens')return gardens
    return cache.has(layer)
  }
  // These are optional refinements. Keep the four independent panoramic
  // skies playable as they arrive, even offline or with a partial cache.
  function request(field,job){
    if(disposed||cache.has(field))return
    if(requests.has(field))return requests.get(field)
    const task=job().then(()=>{
      if(disposed||signal.aborted)return
      lastSide=null
      redraw()
    }).catch(()=>{}).finally(()=>requests.delete(field))
    requests.set(field,task)
    return task
  }
  function landscape(minute,cycle,tasks){
    const need=(name,job)=>tasks.push(request(name,job))
    need('overcast',()=>load('cloud-deck','overcast'))
    need('harbour',()=>load('harbour','harbour',true))
    if(!blocks)need('skyline',async()=>{
      const city=await skyline({base,signal,uniforms,link,scene,renderer,camera,touch})
      if(disposed||signal.aborted){city.dispose();return}
      blocks=city
    })
    if(!town)need('boroughs',async()=>{
      const streets=await boroughs({base,signal,uniforms,link,scene,camera,touch})
      if(disposed||signal.aborted){streets.dispose();return}
      town=streets
    })
    if(!cars)need('traffic',async()=>{
      const vehicles=await traffic({base,signal,uniforms,link,scene,renderer})
      if(disposed||signal.aborted){vehicles.dispose();return}
      cars=vehicles
    })
    // A night-time visitor doesn't download the daylight close-up.
    // The solar clock prefetches both layers before the terminator.
    const noon=Math.abs(minute-720)
    if(cycle||noon>303){
      need('streets',()=>load('streets','streets',true))
      need('lamps',()=>load('porches','lamps',true))
    }
    if(cycle||noon<360){
      need('suburbs',()=>load('canopy','suburbs',true))
      if(!gardens)need('gardens',async()=>{
        const local=await streets({base,signal,uniforms,link,scene,renderer,camera,touch})
        if(disposed||signal.aborted){local.dispose();return}
        gardens=local
      })
    }
    need('quays',()=>load('quays','quays',true))
  }
  async function mapStars(){
    const limit=AbortSignal.any?AbortSignal.any([signal,AbortSignal.timeout(24000)]):signal
    const res=await fetch(base+'stars.webp',{signal:limit})
    if(!res.ok)throw Error('Missing star chart')
    const blob=await res.blob()
    if(disposed||signal.aborted)return
    uniforms.leaders.value??=leaders()
    const texture=await starChart(blob,uniforms.leaders.value,limit)
    if(disposed||signal.aborted){texture.dispose();return}
    try{renderer.initTexture(texture)}
    catch(e){texture.dispose();throw e}
    uniforms.leaders.value.dispose()
    uniforms.leaders.value=texture
    mappedStars=true
  }
  async function compile(){
    await nextFrame()
    signal.throwIfAborted()
    if(!material){
      uniforms.leaders.value??=leaders()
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
      if(!requested)report?.({loading:false})
      redraw()
    })
    return loading
  }
  // Mont Blanc needs a separate elevation mesh. Keep
  // the current sky alive until the terrain and both shaders are ready.
  function relief(){
    if(terrain)return terrain
    terrain=import('./alps.js').then(({loadAlps})=>{
      signal.throwIfAborted()
      return loadAlps({base,signal,renderer,link,redraw,touch,scene,camera,vapor:sky.uniforms.vapor.value,
        coverMap:uniforms.alpine,detailMap:uniforms.chamonix,surveyMap:uniforms.bossons})
    }).then(chart=>{
      if(disposed||signal.aborted){chart.dispose();return}
      alps=chart
    }).catch(error=>{
      if(!disposed&&!signal.aborted)console.warn('Mont Blanc:',error)
    }).finally(()=>{
      terrain=null
    })
    return terrain
  }
  // Start the charts in parallel with the sky shader. Present one complete
  // frame on refresh and leave the previous scene on screen during a scrub.
  // A stale request can fill the cache but can never switch the sky.
  let settling
  function change(state,seconds=0){
    clearTimeout(settling)
    const previous=requested
    requested=null
    const essential=[],optional=[]
    if(state.active){
      if(!ready)essential.push(prepare())
      if(!mappedStars&&(state.cycle||state.effect==='eclipse'||state.effect==='alpenglow'||
        (state.effect!=='storm'&&Math.abs(state.minute-720)>370)))
        optional.push(request('stars',mapStars))
      if(state.effect==='storm')optional.push(request('cells',()=>load('cells','cells')))
      if(state.effect==='alpenglow'){
        if(!alps)essential.push(relief())
        optional.push(request('alpine',()=>load('alpine','alpine',true)),
          request('chamonix',()=>load('chamonix','chamonix',true)),
          request('bossons',()=>load('bossons','bossons',true)))
        if(!alps?.lit&&(state.cycle||Math.abs(state.minute-720)>310)){
          optional.push(request('arve',async()=>{
            if(!alps)await relief()
            await alps?.streets()
          }))
        }
      }else if(!['storm','eclipse'].includes(state.effect)){
        landscape(state.minute,state.cycle,optional)
      }
    }
    const waiting=optional.filter(Boolean)
    if(!essential.length&&!waiting.length){
      if(previous||terrainError)report?.({loading:false})
      if(ready)activate(state,seconds)
      return
    }
    const cold=!ready&&!seconds
    const token=requested={}
    report?.({loading:true})
    // Missing or unusually slow optional data should still leave a usable
    // panorama. Any late layer gets the ordinary animated introduction.
    const softLimit=waiting.length?new Promise(resolve=>{
      // A shared deep link is still behind the initial gate. An in-place
      // change keeps the previous sky and should respond more quickly.
      settling=setTimeout(resolve,cold?8000:2850)
      Promise.all(waiting).then(resolve)
    }):null
    Promise.all([...essential,softLimit]).then(()=>{
      if(requested!==token||disposed||signal.aborted||!ready)return
      clearTimeout(settling)
      requested=null
      terrainError=state.effect==='alpenglow'&&!alps
      report?.({loading:false,error:terrainError})
      if(!terrainError){
        activate(state,seconds)
      }
      redraw()
    })
  }
  function activate(state,seconds){
    const {active,cycle,minute:target,effect}=state
    terrainError=false
    for(const layer of layers){
      if(available(layer))fade[layer]=1
    }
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
    // Keep the visitor's storm for Flight, but never send it to the
    // scripted window shot. Both the glass and wing read this directly.
    weather.set(alpha,alpha?storm:0,0,0)
    sky.sky.material=alpha?material:ambient
    skin.atmosphere.value=earth
    if(!alpha){
      departure=undefined
      clearTimeout(detailTimer)
      lookingDown=false
      effects.set(0,0,0,0)
      skin.bank.value.z=0
      views.reset()
      blocks?.update()
      town?.update()
      gardens?.update()
      cars?.update()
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
      if(fade[layer]===1||!available(layer))continue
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
  function capture(time,glow,clearance=0,heading,seat,sightline){
    if(!weather.x)return
    if(alps){
      const ridge=views.ridge
      ridge.heading=heading
      ridge.station=seat?.x
      alps.update(ridge,ease(fade.alpine,0,1),ease(fade.chamonix,0,1),ease(fade.bossons,0,1),ease(fade.arve,0,1))
    }
    const courseAngle=windowSide?-(1.14-(seat?.bearing||0))*windowSide:.615*side
    const a=courseAngle+.086
    // The map axes are east/north, but the aircraft travels along local
    // -X. Project displacement through exactly the same basis as the
    // buildings. Rejoin the finite survey under the solid cloud deck.
    const falloff=(1.-views.alpine)*(1.-storm)*(1.-views.eclipse)
    if(!falloff)departure=undefined
    const age=falloff?time-(departure??=time):0
    // The vessels stay in their shipping lanes for one flyover. Return
    // them to the start only when the chart itself is fully behind cloud.
    uniforms.passage.value=(age+100)%200-100
    const distance=uniforms.passage.value*.086
    const east=Math.cos(a),north=Math.sin(a)
    uniforms.chart.value.set(-23.3-distance*east,-1.6-distance*north,east,north)
    uniforms.chartMix.value=ease(fade.stars,0,1)
    if(uniforms.chartMix.value){
      // Equatorial frame over the virtual flight at latitude 40.72°.
      // Choose a summer sky. Rotate it with the simulated 24 h clock.
      const hour=uniforms.sidereal.value+4.035
      const c=Math.cos(hour),s=Math.sin(hour)
      const p=Math.sin(.7107),q=Math.cos(.7107)
      uniforms.equator.value.set(
        -c*p*north-s*east,-c*p*east+s*north,c*q,
        -s*p*north+c*east,-s*p*east-c*north,s*q,
        q*north,q*east,p)
    }
    const land=1-ease(Math.abs(distance),7.72,8.56)
    const lights=ease(fade.streets,0,1)
    // The daylight aerial survey and the individual night lamps share a
    // texture unit. At the handoff the wider area chart is fully visible.
    const z=uniforms.sun.value.z
    const detail=step(z,.034,.125)*ease(fade.suburbs,0,1)-step(-z,-.034,.036)*ease(fade.lamps,0,1)
    // The close-up is below the belly. Keep it off the launch path and
    // out of level Flight and night views. Re-entering the view retries
    // a failed fetch, never retry once per frame on a weak connection.
    const overhead=detail>.04&&z>.1&&land*falloff>.01&&camera.matrixWorld.elements[10]>.384
    // A quick orbit through the nadir should not start a 3 MB decode.
    // Wait for a sustained look, even if a paused camera stops drawing.
    if(overhead!==lookingDown){
      clearTimeout(detailTimer)
      lookingDown=overhead
      if(overhead&&!cache.has('yards'))detailTimer=setTimeout(()=>{
        if(!signal.aborted&&lookingDown)request('yards',()=>load('yards','yards',true))
      },205)
    }
    uniforms.streetChart.value=(z>.10?uniforms.yards:uniforms.streets).value
    uniforms.yardLight.value=step(z,.105,.23)*ease(fade.yards,0,1)
    uniforms.approach.value=(detail<0?uniforms.lamps:uniforms.suburbs).value
    uniforms.localMaps.value.set(lights,detail)
    uniforms.quayMix.value=ease(fade.quays,0,1)
    const weight=ease(fade.harbour,0,1)*mix(1,lights,weather.z)
    uniforms.survey.value.set(6.32,weight*falloff*land,camera.near)
    uniforms.structures.value.set(ease(fade.skyline,0,1),ease(fade.boroughs,0,1),ease(fade.traffic,0,1))
    blocks?.update()
    town?.update()
    gardens?.update(ease(fade.gardens,0,1))
    cars?.update()
    cycle(elapsed,storm,!reduced.matches,camera,uniforms,seat&&sightline)
    // Both sides of a focus pull draw at the same instant.
    elapsed=0
    const p=effects.y
    // The local cloud bank and the view into the storm are mutually
    // exclusive. Hand the sampler over while both contributions are zero.
    const cover=effects.x*step(p,-116,-82)*(1-step(p,89,145))*(1-ease(storm,.51,.75))
    uniforms.stormDepth.value=ease(fade.cells,0,1)*ease(storm,.75,.98)
    if(uniforms.stormDepth.value>0)uniforms.bankView.value=uniforms.cells.value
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
      // Match the multisampled scene so Metal can reuse its pipeline.
      // The reflection result only needs colour, never resolved depth.
      probe=new T.WebGLRenderTarget(size,size/2,{
        samples:4,resolveDepthBuffer:false,generateMipmaps:true,minFilter:T.LinearMipmapLinearFilter,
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
    clearTimeout(settling)
    clearTimeout(detailTimer)
    for(const field of cache)uniforms[field].value.dispose()
    uniforms.leaders.value?.dispose()
    ice?.dispose()
    windows?.dispose()
    bank?.dispose()
    alps?.dispose()
    blocks?.dispose()
    town?.dispose()
    cars?.dispose()
    gardens?.dispose()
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
    restore(){lastSide=null;bank?.restore();blocks?.restore()},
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
