import * as T from 'three'
import {firstFrame} from '../../first-frame.js'
import {airframe,packet,skinMaterial,shadowMaterial} from './air.js'
import {atmosphere,skyMaterial,previewSky} from './sky.js'
import {climate} from './climate.js'
import {gust} from './gust.js'
import {wake,lamps,trailMaterial} from './weather.js'
import {loadDecks,deckLayouts} from '../decks/index.js'
import {loadDetail,detailLayouts} from '../details/index.js'
import {pose,timeline} from './director.js'
import {localCamera} from '../details/poses.js'
import {details} from './itinerary.js'
import {aircraftWindow,inWindow} from './window.js'
import {validPane,panesPerSide} from './views.js'
import {splice} from './dissolve.js'
import {releaseMotion,separate} from './separation.js'

const {smoothstep:step}=T.MathUtils

const tick=()=>new Promise(r=>requestAnimationFrame(r))
const subdir=dir=>new URL('./'+dir+'/',location.href).href

// On smaller WebKit canvases the first frame with both decks can stall
// while the graphics process grows its working set. Compiling programs
// on a tiny offscreen target doesn't exercise the display buffer. Reuse
// the 128k-triangle opening mesh to prime it behind the loading screen.
function primeReveal(renderer,root,camera){
  const {width,height}=renderer.domElement
  const pixels=width*height
  if(navigator.vendor!=='Apple Computer, Inc.'||pixels>=2_000_000)return
  const box=renderer.getScissor(new T.Vector4())
  const clipped=renderer.getScissorTest(),clear=renderer.autoClear
  try{
    renderer.setScissor(0,0,1,1)
    renderer.setScissorTest(true)
    renderer.autoClear=false
    // Keep fragment work to one pixel. With the visible draw, this
    // approximates the wide reveal or, on small buffers, the fly-through.
    const passes=pixels<1_000_000?13:7
    for(let i=0;i<passes;i++)renderer.render(root,camera)
  }finally{
    renderer.autoClear=clear
    renderer.setScissor(box)
    renderer.setScissorTest(clipped)
  }
}

// The flight and the entire prologue share a WebGL context, a depth buffer
// and the same camera. Geometry decompression takes place in short-lived workers.
export async function makeStage(canvas,{signal,onStep=()=>{},onLoss=()=>{},onRestore=()=>{},redraw=()=>{},onSky,qa=false}){
  const renderer=new T.WebGLRenderer({canvas,antialias:true,alpha:false,
    preserveDrawingBuffer:qa,powerPreference:'high-performance'})
  const touch=matchMedia('(pointer:coarse)').matches
  // The airborne shaders already return display values after grading.
  // Three maps both outputs to an sRGB canvas. Match the scratch buffer's
  // shader prefix so a shot's first visible frame reuses the same program.
  renderer.outputColorSpace=T.LinearSRGBColorSpace
  renderer.setClearColor(0x0a1626,1)
  const scene=new T.Scene(),camera=new T.PerspectiveCamera()
  const b=subdir('air'),resources={},pending={},materials={}
  let air,sky,wind,inside,section,clock
  const turned=[],core=[]
  let pieces=[],lost=false,disposed=false,factor=1,firstView=true
  const master=new T.Group(),transition=splice(renderer)
  const lightMap=touch?2048:3072
  const restore=()=>{
    if(!air||disposed)return
    for(const item of turned)item.visible=true
    for(const group of Object.values(air.groups)){
      group.position.setScalar(0)
      group.quaternion.identity()
      group.visible=true
    }
    master.visible=true
    air.shadows(renderer,lightMap)
    clock?.restore()
    lost=false
    onRestore()
  }
  const lose=e=>{
    e.preventDefault()
    lost=true
    // Framebuffer copies belong to this context. Release their listeners
    // before Three creates new GPU handles for the restored canvas.
    resources.window?.clearRain()
    transition.release()
    onLoss()
  }
  function resize(w,h,quality=factor){
    if(!w||!h||disposed)return
    factor=quality
    const px=Math.min(devicePixelRatio,touch?2.45:2,
      Math.sqrt((touch?2240000:4570000)/(w*h)))*factor
    const nx=Math.round(w*px),ny=Math.round(h*px)
    if(nx!==canvas.width||ny!==canvas.height)renderer.setSize(nx,ny,false)
    camera.aspect=w/h
    if(camera.view)camera.view.enabled=false
    camera.updateProjectionMatrix()
  }
  const layouts=new T.Scene()
  const shell=new T.BufferGeometry()
  const bulbs=lamps()
  const reduced=matchMedia('(prefers-reduced-motion: reduce)')
  const studies=[...deckLayouts(),...detailLayouts(),previewSky()]
  // Start compiling the first shot while the aircraft and cloud layers stream.
  layouts.add(new T.Mesh(shell,skyMaterial()),new T.Mesh(shell,skinMaterial(false)),
    new T.Mesh(shell,skinMaterial(true)),new T.Mesh(shell,trailMaterial()),
    bulbs.root,...studies,new T.Mesh(shell,shadowMaterial()))
  // Three keeps polling program handles after compileAsync returns. If a
  // request fails mid-link, let that poll finish before freeing the handles.
  const linking=new Set()
  async function link(objects){
    const task=renderer.compileAsync(objects,camera)
    linking.add(task)
    try{await task}finally{linking.delete(task)}
  }
  async function prime(){
    await link(layouts)
    if(lost||disposed||signal.aborted)return
    for(const obj of layouts.children){
      renderer.properties.get(obj.material).currentProgram?.getUniforms()
    }
    const scratch=new T.Scene()
    scratch.children=studies
    for(const obj of studies)obj.frustumCulled=false
    const rt=new T.WebGLRenderTarget(4,4,{samples:4})
    renderer.setRenderTarget(rt)
    try{renderer.render(scratch,camera);transition.warm()}
    finally{renderer.setRenderTarget(null);rt.dispose()}
  }
  function dispose(){
    if(disposed)return
    disposed=true
    canvas.removeEventListener('webglcontextlost',lose)
    canvas.removeEventListener('webglcontextrestored',restore)
    if(linking.size)Promise.allSettled(linking).then(release)
    else release()
  }
  function release(){
    for(const s of Object.values(resources))s.dispose()
    for(const texture of Object.values(materials))texture.dispose()
    section?.dispose()
    inside?.dispose()
    clock?.dispose()
    air?.dispose()
    sky?.dispose()
    wind?.dispose()
    bulbs.dispose()
    transition.dispose()
    for(const obj of layouts.children){
      obj.material.dispose()
      if(obj.isInstancedMesh)obj.dispose()
    }
    for(const g of new Set(studies.map(o=>o.geometry)))g.dispose()
    shell.dispose()
    renderer.dispose()
    renderer.forceContextLoss()
  }
  try{
    resize(canvas.clientWidth||innerWidth,canvas.clientHeight||innerHeight)
    const ready=firstFrame(renderer.getContext())
    const weather=Promise.all([atmosphere(b,signal).then(s=>sky=s),ready]).then(async()=>{
      signal.throwIfAborted()
      renderer.initTexture(sky.uniforms.earth.value)
      await tick()
      signal.throwIfAborted()
      renderer.initTexture(sky.uniforms.closer.value)
    })
    await Promise.all([airframe(b,signal).then(f=>air=f),weather,prime()])
    signal.throwIfAborted()
    wind=wake(air.meta.fans,air.surface)
    sky.uniforms.vapor.value=wind.cloud
    air.surface.atmosphere.value=sky.uniforms.earth.value
    clock=climate({base:b,air,sky,scene,camera,renderer,link,touch,signal,redraw,report:onSky})
    master.add(air.root)
    scene.add(sky.sky,master,wind.root,bulbs.root)
    air.shadows(renderer,lightMap)
    canvas.addEventListener('webglcontextlost',lose)
    canvas.addEventListener('webglcontextrestored',restore)
  }catch(err){
    dispose()
    throw err
  }

  const fixedCamera=new T.PerspectiveCamera()
  function draw(state,time,{preview=false,held=false,stamp}={}){
    if(disposed||lost)return
    // The tour supplies its own slow-motion fan and shutter.
    air.surface.rotorExposure.value=held||state.still||state.rotorAngle!==undefined?0:1
    if(!state.into&&!state.seat)resources.window?.clearRain()
    const grading=stamp!==undefined
    const scan=state.detail==='section'&&!!section
    // Both passenger decks are already resident before this cut. Keep the
    // shot moving toward the window if the optional line data didn't arrive.
    if(state.detail==='section'&&!scan){
      const push=step(state.progress,-.32,5.51),aspect=camera.aspect
      state={side:-1,openness:1,cut:63-60*step(state.progress,-.4,3.8),
        diagram:1-push,dusk:.65*(1-push),
        view:{aim:[39-10.12*push,0,7-1.27*push],yaw:4.45+.26*push,alt:.12-.1*push,
          width:Math.max(1,aspect/2.1)*90*Math.exp(-1.75*push),distance:132-73*push,
          bank:(aspect<1?.83:.09)*(1-push)}}
    }
    const result=scan?section.draw(renderer,state.progress,camera.aspect):
      exposeFrame(state,time,preview,held,grading)
    if(!grading)return result
    const {triangles,calls}=result
    transition.grade(stamp,scan)
    return {triangles:triangles+4,calls:calls+2}
  }
  function exposeFrame(state,time,preview,held,grading){
    if(state.handoff){
      // Resolve the previous shot once, including any focus pull that
      // was already in progress. Reuse the tour's full-resolution plate.
      const {handoff,opacity}=state
      if(handoff.source){
        exposeFrame(handoff.source,time,preview,held,true)
        transition.plateCopy()
        handoff.source=null
      }
      const result=render(state,time,preview)
      if(!transition.fitted)return result
      transition.blend(opacity)
      return {triangles:result.triangles+2,calls:result.calls+1}
    }
    if(state.shutter&&!held){
      const {triangles,calls}=render(state,time,preview)
      fixedCamera.aspect=camera.aspect
      localCamera(fixedCamera,state.shutter.next)
      transition.expose(camera,fixedCamera,state.shutter.distance)
      return {triangles:triangles+2,calls:calls+1}
    }
    if(!state.into){
      const transfer=state.lock&&resources.engine?step(state.lock,.578,.742):0
      if(transfer>0&&transfer<1){
        const low=render(state,time,preview,0)
        const stat={triangles:low.triangles+2,calls:low.calls+1}
        transition.plateCopy()
        const high=render(state,time,preview,1)
        stat.triangles+=high.triangles
        stat.calls+=high.calls
        transition.blend(transfer)
        return stat
      }
      if(!grading)transition.release()
      return render(state,time,preview,transfer)
    }
    const stat={triangles:2,calls:1}
    function expose(frame,second){
      const {triangles,calls}=render(frame,time,preview)
      stat.triangles+=triangles+2;stat.calls+=calls+1
      transition.save(second)
    }
    if(state.mix<.81)expose(state,false)
    if(state.mix>.19)expose(state.into,true)
    transition.mix(state.mix)
    return stat
  }
  function render(state,time,preview,transfer=0){
    let {detail,progress=0,view,side=1,cut=76,openness=0,spread=0,passage:pass,
      dusk=0,lock=0,passBy=0,diagram=0,offset,rotorAngle}=state
    const switchover=pass?1-pass.rejoin:transfer
    const boarding=lock>0&&switchover>0
    const closeUp=detail&&resources[detail]
    const atGlass=detail==='window'&&!!closeUp
    clock.vantage(state.seat,state.lens)
    if(atGlass)closeUp.look(camera,state.seat,clock.light,progress)
    else if(closeUp)closeUp.update(camera,progress,state.shaftTime??time,offset,rotorAngle,switchover||1,
      pass?detail==='cockpit'?step(pass.t,22.72,23.88):1-step(pass.t,18.05,18.75):1,pass)
    else if(pass)localCamera(camera,pass)
    else if(view)pose(camera,view)
    else return
    if(boarding&&resources.engine){
      fixedCamera.aspect=camera.aspect
      resources.engine.update(fixedCamera,0,state.shaftTime??time,undefined,rotorAngle,switchover,step(lock,.599,.968))
    }
    for(const [name,r] of Object.entries(resources)){
      r.group.visible=name===detail||boarding&&name==='engine'
      if(name==='engine'&&r.group.visible){
        // While the two fan meshes trade places their pivots must agree.
        // The lens keeps moving independently through the entire fade.
        r.group.position.copy(r.origin).add(r.delta)
        if(boarding){
          r.group.position.addScaledVector(r.flex,1-step(lock,.73,.984))
        }else camera.position.add(r.delta)
      }
    }
    if(pass){
      localCamera(camera,pass)
      camera.near=.023+1.6*step(pass.t,17.92,19.15)*(1-step(pass.t,19.87,22.58))
      camera.updateProjectionMatrix()
      passBy=1-step(pass.t,15.85,17.41)
    }
    // The flight-only load has no deck layout to reset these flags on
    // the first frame back outside.
    if(air.surface.byWindow.value&&!atGlass){
      for(const group of Object.values(air.groups))group.visible=true
    }
    air.surface.byWindow.value=atGlass?1:0
    master.visible=pass?pass.t>=15.85:atGlass||!closeUp&&lock<.98
    if(master.visible){
      for(const item of turned)item.visible=!preview
      air.relight(renderer,lightMap,!clock.changing)
      const info={time,spread,openness,cut,side,diagram,switchover,rotorAngle}
      air.update(info)
      // Object3D.visible is tested against boolean false. Numeric zero still
      // submits the interior, even when the uncut shell hides every seat.
      const exposing=spread>0||(openness>0&&cut<73)||!!pass
      const cockpit=inside&&view&&camera.position.x<15&&!preview?
        (1-step(view.width,16,43))*(1-step(spread,0,.165)):0
      air.surface.observer.value=pass?step(pass.t,22.26,23.44):0
      air.surface.windscreen.value=pass?step(pass.t,21.03,22.7):cockpit
      if(inside){
        inside.update(info)
        for(const piece of pieces){
          const {code,obj,delta,from,to,deck,legs}=piece
          if(state.release!==undefined)separate(piece,state.release,state.take)
          else{
            obj.quaternion.identity()
            obj.position.copy(delta).multiplyScalar(step(spread,from,to))
          }
          if(legs){
            const s=step(spread,.19,.53)
            obj.scale.setScalar(s)
            if(s!==1)obj.position.addScaledVector(gearPivot.copy(legs).applyQuaternion(obj.quaternion),1-s)
          }
          if(code==='cowl2'&&(lock||pass))obj.position.lerp(air.groups.engine2.position,pass?1:step(lock,.12,.57))
          // Keep the near half of the fuselage below the camera until it has
          // cleared the open side of the flight deck. The outer skin closes last.
          if(pass&&(code==='skinL'||code==='bodyL'||code==='trimL')){
            const ridge=step(pass.t,18.76,21.57)*pass.open
            const dipping=step(pass.t,18.76,21.27)*(1-step(pass.t,21.66,23.10))
            obj.position.x+=10*dipping
            obj.position.y-=8*ridge
            obj.position.z-=8*dipping
          }
          if(code==='flight'&&resources.cockpit&&detail==='cockpit'){
            resources.cockpit.group.position.copy(obj.position)
            for(const mesh of resources.cockpit.port)mesh.position.copy(air.groups.skinL.position).sub(obj.position)
          }
          if(passBy&&code!=='engine2'&&code!=='cowl2')obj.position.x-=passBy*131
          obj.visible=(!deck||exposing||(cockpit>0&&(code==='flight'||code==='pilot')))&&(!legs||spread>.19)&&
            !(switchover===1&&(code==='cowl2'||code==='engine2'))&&!(detail==='cockpit'&&code==='flight')
        }
      }
      if(atGlass){
        for(const [code,group] of Object.entries(air.groups)){
          group.visible=inWindow(code,state.seat?.y)
          group.position.setScalar(0)
        }
      }
      for(const mesh of core)mesh.visible=spread>.025||(exposing&&mesh.name==='rad')
    }
    if(detail==='cockpit'&&!pass&&resources.cockpit)resources.cockpit.group.position.setScalar(0)
    // The lamp halos follow the moving parts. Fade them along with
    // the world-space trails during separation.
    const glow=pass||closeUp?0:state.take&&state.release!==undefined?1-step(state.release,5.74,6.1):1-step(spread,0,.26)
    const atmosphere=air.surface.climate.value
    const night=clock.custom*Math.max(atmosphere.z,atmosphere.y*.61)
    wind.update(time,glow*clock.views.trail*(1-.49*night),clock.haze,clock.custom)
    // Both the tip and its strobe follow the score on replay and seek.
    // Interactive seats follow the flight clock on the selected side.
    const wing=atGlass&&!reduced.matches?Math.sign(state.seat?.y??-1):0
    const motion=state.windowTime??time
    gust(air.surface.gust.value,motion,wing,atmosphere.y,air.surface.bank.value.z,clock.shower)
    const wingLight=wing?(state.seat?clock.custom:1)*(.26+.73*night):0
    bulbs.update(motion,wingLight+glow*(1+night*1.12),canvas.height,air)
    sky.uniforms.density.value=pass?.23+.77*step(pass.t,16.91,18.85)*(1-step(pass.t,20.72,23.41)):
      closeUp&&!atGlass?.23:1-.77*step(lock,.827,1)
    sky.update(camera,time,dusk*(1-.56*clock.custom))
    if(atGlass&&!state.seat)closeUp.rollSky(sky,progress)
    clock.capture(time,glow,-26*openness-64*spread,view?.heading??view?.yaw,state.seat,
      atGlass&&closeUp.sightline)
    if(firstView){
      firstView=false
      // A direct #tour link also starts on the lightweight aircraft,
      // without going through the home preview.
      if(!turned.length)primeReveal(renderer,air.root,camera)
    }
    renderer.render(scene,camera)
    if(atGlass&&state.seat)closeUp.rain(renderer,camera,time,clock.shower,wind.cloud)
    return renderer.info.render
  }

  const gearPivot=new T.Vector3()
  function index(){
    pieces=[]
    for(const {code,start,end,delta} of air.meta.assembly){
      const obj=air.groups[code]||inside?.groups[code]
      if(!obj)continue
      const gear=code==='nose'||/^[bw][tb][LR]$/.test(code)
      const legs=gear?new T.Box3().setFromObject(obj).getCenter(new T.Vector3()):null
      pieces.push({code,obj,from:start,to:end,motion:releaseMotion(code,air.meta.assembly),delta:new T.Vector3().fromArray(delta),
        deck:!air.groups[code],legs})
    }
  }
  // Prime shaders and attribute buffers ahead of the visible shot. Preheating
  // a tiny target avoids paying the full screen fill cost for a hidden frame.
  async function warm(models){
    if(lost||disposed||signal.aborted)return
    const scratch=new T.Scene()
    const meshes=[],maps=new Set()
    for(const obj of models)obj.traverse(o=>{
      if(o.isMesh||o.isLineSegments)meshes.push(o)
      for(const field of Object.values(o.material?.uniforms||{})){
        const tex=field?.value
        if(tex?.isTexture&&!tex.isRenderTargetTexture&&!tex.isDepthTexture&&tex.image?.width>=1024)maps.add(tex)
      }
    })
    for(const tex of maps){
      if(renderer.properties.get(tex).__webglTexture)continue
      await tick()
      if(lost||disposed||signal.aborted)return
      renderer.initTexture(tex)
      await tick()
      if(lost||disposed||signal.aborted)return
    }
    scratch.children=meshes
    await link(scratch)
    if(lost||disposed||signal.aborted)return
    // Keep a burst of hundreds of separate vertex buffers from stalling
    // the compositor when both decks (or all turbine stages) arrive.
    const rt=new T.WebGLRenderTarget(4,4,{samples:4})
    try{
      const budget=touch?4:8
      let i=0
      while(i<meshes.length){
        await tick()
        if(lost||disposed||signal.aborted)return
        const batch=[],old=[]
        let bytes=0
        do{
          const obj=meshes[i++],geo=obj.geometry
          batch.push(obj)
          old.push([obj,obj.frustumCulled,obj.visible])
          obj.frustumCulled=false
          obj.visible=true
          bytes+=geo.index?.array.byteLength||0
          for(const data of new Set(Object.values(geo.attributes).map(a=>a.array)))bytes+=data.byteLength
        }while(i<meshes.length&&batch.length<budget*4&&bytes<budget*1048576)
        scratch.children=batch
        const saved=renderer.getRenderTarget()
        renderer.setRenderTarget(rt)
        try{renderer.render(scratch,camera)}
        finally{
          renderer.setRenderTarget(saved)
          for(const [o,c,v] of old){o.visible=v;o.frustumCulled=c}
        }
      }
    }finally{rt.dispose()}
  }
  async function load(key){
    signal.throwIfAborted()
    if(key==='decks'){
      inside=await loadDecks({base:subdir('decks'),signal,lighting:air.surface})
      if(disposed){inside.dispose();signal.throwIfAborted();return}
      const objects=Object.values(inside.groups)
      for(const group of objects)group.visible=false
      master.add(...objects)
      index()
      await warm(objects)
    }else if(key==='bank'||key==='far'||key==='ribs'){
      const loaded=await packet(b,key,signal)
      if(disposed)return
      const objects=air.include(loaded)
      for(const mesh of objects){
        if(key==='ribs'||mesh.name==='rad')core.push(mesh)
        else turned.push(mesh)
      }
      if(key==='far'||key==='bank'){
        // Draw the assembled shadow casters, even if a panel is currently
        // being inspected. Hidden core hardware sits outside this pass.
        for(const m of core)m.visible=false
        for(const m of turned)m.visible=true
        air.shadows(renderer,lightMap)
      }
      for(const mesh of objects)mesh.visible=false
      index()
      await warm(objects)
    }else if(key==='section'){
      try{
        const {section:makeSection}=await import('./section.js')
        signal.throwIfAborted()
        const study=await makeSection(signal)
        if(disposed){study.dispose();signal.throwIfAborted();return}
        section=study
      }catch(error){
        signal.throwIfAborted()
        console.warn('Using the cabin cutaway for this shot',error)
      }
      if(section)await warm([section.scene])
    }else if(details.includes(key)){
      const detail=key==='window'?aircraftWindow({base:b,signal,redraw}):await loadDetail(key,{base:subdir('details'),signal,materials})
      if(disposed){detail.dispose();signal.throwIfAborted();return}
      resources[key]=detail
      detail.origin=detail.group.position.clone()
      detail.delta=new T.Vector3().fromArray(air.meta.assembly.find(g=>g.code==='engine2').delta)
      detail.flex=new T.Vector3().fromArray(air.meta.fans['2']).sub(detail.origin)
      detail.group.visible=false
      scene.add(detail.group)
      await warm([detail.group])
    }else throw Error('Unknown shot')
    if(!disposed&&!signal.aborted)onStep(key)
  }
  function prepare(key){
    if(!pending[key])pending[key]=load(key).catch(e=>{delete pending[key];throw e})
    return pending[key]
  }
  let panorama=null
  function fillSky(options={}){
    // A lower-frequency version is present at every angle from frame one.
    // These optional sectors must never hold up a tour or an orbit.
    panorama??=(async()=>{
      for(const i of [3,2,1]){
        if(signal.aborted||disposed)return
        await tick()
        if(signal.aborted||disposed)return
        try{
          await sky.segment(i,renderer,options.fade?.()??false)
          if(!signal.aborted)options.draw?.()
        }catch(e){
          if(qa&&!signal.aborted)console.warn('Optional sky sector',i,e)
        }
      }
    })()
    return panorama
  }
  function direct(t,time=0,x=0,y=0,epoch=time-t){
    return timeline(camera.aspect,air.meta,time,t,x,y,epoch)
  }
  function pane(index){
    const data=air.panes.positions,k=3*index
    // The optional pane-light atlas can fail independently of the aircraft.
    if(!data[k+1])return {x:26.4899,y:index<panesPerSide?-3.039:3.039,z:8.951,index}
    return {x:data[k],y:data[k+1],z:data[k+2],index}
  }
  function hit(px,py){
    const bounds=canvas.getBoundingClientRect()
    const ray=new T.Raycaster()
    ray.setFromCamera(new T.Vector2((px-bounds.x)*2/bounds.width-1,1-(py-bounds.y)*2/bounds.height),camera)
    const targets=[]
    master.traverseVisible(o=>{if(o.isMesh)targets.push(o)})
    const pick=ray.intersectObjects(targets,false)
    const point=pick.find(it=>{
      const piece=it.object.name
      const p=it.point.clone().sub(it.object.parent.position)
      if(air.surface.opened.value>.5&&p.x>air.surface.edge.value){
        if(/^(skin|keel|body|trim)[LR]$/.test(piece)&&
          piece.endsWith(air.surface.side.value>0?'R':'L'))return false
      }
      return true
    })
    if(!point)return null
    const code=point.object.name
    const {x,y,z}=point.point.clone().sub(point.object.parent.position)
    if(code==='skinL'||code==='skinR'){
      const {geometry}=point.object
      const index=geometry.attributes.finish.getX(point.face.a)-1024
      if(validPane(index))return {x,y,z,code,pane:index}
      // At overview scale a pane is only a few pixels wide. Enlarge the
      // target on the skin, never picking through an engine or the wing.
      const padding=Math.min(.235,point.distance*(touch?13:7)/(camera.projectionMatrix.elements[5]*bounds.height))
      const centers=air.panes.positions
      let nearest,dist=Infinity
      for(let i=0;i<centers.length;i+=3){
        if(centers[i+1]*y<=0)continue
        const dx=Math.abs(centers[i]-x),dz=Math.abs(centers[i+2]-z)
        const d=dx*dx+dz*dz
        if(dx<.167+padding&&dz<.21+padding&&d<dist){dist=d;nearest=i/3}
      }
      if(nearest!==undefined)return {x,y,z,code,pane:nearest}
    }
    return {x,y,z,code}
  }
  return {renderer,camera,meta:air.meta,hit,pane,resources,draw,direct,resize,dispose,prepare,fillSky,clock,
    ...(globalThis.__FLIGHT_DEBUG__?{subject:master}:{}),
    get lost(){return lost},get count(){return pieces.length},get factor(){return factor}}
}
