import * as T from 'three'
import {unpackAsync} from './transfer.js'
import {imageURL} from './runtime.js'

// A rapid scrub through the selector should fetch only the final preset.
// The old cabin stays fully interactive until ALL replacement fields, the
// panorama and any new artwork are ready. A shot change retires the job.
export function beginRelight(stage,target,apply){
  const replacing=!!stage.relight
  cancelRelight(stage)
  const rig=stage.radiance
  const key=target.scene
  if(stage.initial||!rig.cabin.current||rig.current?.id===key||
     window.LIGHT_TUNE?.relight===false)return apply()
  const job=new AbortController()
  job.ready=new Promise(done=>setTimeout(done,85))
  // A handoff already handed its scene to the renderer. Supersede its
  // survey ticket synchronously before any aborted image promise returns.
  if(!stage.walk||replacing){
    stage.relight=job
    return apply()
  }
  // Keep the live walk's survey queue free to stream a different row or
  // deck even when the new lighting is only trickling in. The handoff
  // below starts a fresh survey from the camera's latest coordinates.
  stage.incomingLight=job
  job.ready.then(async()=>{
    if(job.signal.aborted)return
    const {sky,background}=rig.meta.stages[key]
    const limit=stage.renderer.capabilities.maxTextureSize
    if(!background&&limit>=2048&&!rig.skies.has(sky)){
      const small=rig.small||limit<rig.meta.sky[sky].size[0]
      const url=imageURL('sky-'+sky+(small?'-small':'-sky'))
      job.pendingSky=cabinImage(stage,sky,url,()=>null,false,false,job)
    }
    const [image]=await Promise.all([job.pendingSky,prepareCabin(rig,key,{},job)])
    if(job.signal.aborted)return
    if(image)rig.skies.set(sky,job.pendingSky)
    job.pendingSky=null
    stage.incomingLight=null
    stage.relight=job
    apply()
  }).catch(error=>{
    if(job.signal.aborted)return
    cancelRelight(stage)
    stage.failure(error)
  })
}

function release(cabin,keep){
  cabin.pending=cabin.visit=null
  cabin.surface.slots=[]
  for(const key of ['cabinGrid','cabinGloss','strips','nearSurface','flightDepth']){
    const t=cabin.u[key].value
    // Both contact and flight-light classes keep a shared one-row default.
    if(t&&t!==keep.u[key].value&&t.image?.height>1)t.dispose()
  }
}

export function cancelRelight(stage){
  const job=stage.relight||stage.incomingLight
  if(!job)return
  stage.relight=stage.incomingLight=null
  job.abort()
  const rig=stage.radiance
  if(job.cabin)release(job.cabin,rig.cabin)
  if(job.apron)rig.floor.userData.release()
  if(job.pendingSky)job.pendingSky.then(t=>t?.dispose(),()=>{})
  else if(job.sky&&rig.skies.has(job.sky)){
    const task=rig.skies.get(job.sky)
    rig.skies.delete(job.sky)
    task.then(t=>t?.dispose(),()=>{})
  }
}

export function prepareCabin(rig,key,state,job=rig.stage.relight){
  const {stage,cabin,meta}=rig
  if(!job||!key||key===cabin.current)return cabin.set(key,meta.volumes,state.preview,state.interior)
  if(!job.cabin){
    const next=job.cabin=new cabin.constructor(stage,rig.small)
    next.signal=next.surface.signal=job.signal
    next.borrow=cabin
    // The flight deck's 81 depth layers and fixture positions are fixed.
    // Give the staged rig its own radiance array, but borrow a completed
    // shadow field when switching presets at the forward stairs.
    if(cabin.u.flightDepth.value.image.height>1){
      for(const key of ['flightDepth','flightCenter','flightRight','flightUp'])next.u[key].value=cabin.u[key].value
      next.flight.promise=cabin.flight.promise
    }
  }
  return job.cabin.set(key,meta.volumes,false,false).catch(error=>{
    if(!job.signal.aborted)throw error
  })
}

export function commitRelight(rig){
  const job=rig.stage.relight
  if(!job)return
  rig.stage.relight=null
  const next=job.cabin
  if(!next)return
  const prev=rig.cabin
  release(prev,next)
  // Previously compiled materials retain references to uniform wrappers.
  // Swap values, then rebind both mobile page writers to those wrappers.
  for(const k in next.u)prev.u[k].value=next.u[k].value
  next.u=prev.u
  for(const group of [next.surface,next.flight]){
    for(const k in group.u)group.u[k]=next.u[k]
  }
  next.signal=next.surface.signal=next.borrow=null
  rig.cabin=next
}

// Keep a single shader layout while the cabin is interactive. The two
// Night spots illuminate the tail logo. Parked views use two or three
// softboxes. A change to either count otherwise links every single cabin
// material again, including the ones already on the screen.
export function cabinRig(stage,profile,group){
  if(!stage.seated||window.LIGHT_TUNE?.relight===false)return
  for(let i=profile.flood.length;i<2;i++){
    const spot=new T.SpotLight(0,0)
    spot.position.z=-200
    spot.target.position.z=-201
    group.add(spot,spot.target)
  }
  for(let i=profile.areas.length+Math.min(4,profile.work.length);i<3;i++){
    const lamp=new T.RectAreaLight(0,0)
    lamp.position.z=-200
    group.add(lamp)
  }
}

// Keep the original dorsal beacon falloff. Only a night-time exterior
// material enables it, even when two materials share one GPU program.
export function cabinBeacon(shader,style,illuminate){
  illuminate(shader,{})
  shader.uniforms.cabinBeacon={value:!!style&&!style.interior}
  shader.fragmentShader='uniform bool cabinBeacon;\n'+shader.fragmentShader
    .replace('outgoingLight+=diffuseColor.rgb*vec3(.34','if(cabinBeacon)outgoingLight+=diffuseColor.rgb*vec3(.34')
}

// All jobs use one queue. Even when the worker hands back the panorama,
// grid and specular field together, leave a frame between transfer bursts.
const queues=new WeakMap()
export function uploadTurn(stage,write){
  return new Promise((resolve,reject)=>{
    const work=()=>{
      try{write();resolve()}catch(error){reject(error)}
    }
    const jobs=queues.get(stage)
    if(jobs){jobs.push(work);return}
    const next=[work]
    queues.set(stage,next)
    requestAnimationFrame(function tick(){
      const start=performance.now()
      do{next.shift()()}while(next.length&&performance.now()-start<2.5)
      if(next.length)requestAnimationFrame(tick)
      else queues.delete(stage)
    })
  })
}

// The renderer owns the texture and its state cache. With a typed buffer
// and a full row stride we can write directly, without the five synchronous
// pixel-store queries performed by copyTextureToTexture on every slice.
export function writeTexture(r,t,write){
  const gl=r.getContext()
  const target=t.isData3DTexture?gl.TEXTURE_3D:t.isDataArrayTexture?gl.TEXTURE_2D_ARRAY:gl.TEXTURE_2D
  const handle=r.properties.get(t).__webglTexture
  r.state.bindTexture(target,handle)
  try{
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,false)
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,false)
    gl.pixelStorei(gl.UNPACK_ALIGNMENT,1)
    write(gl,target)
  }finally{r.state.unbindTexture()}
}

export async function upload(stage,t,valid){
  const r=stage.renderer
  const {width:w,height:h,depth:d,data}=t.image
  if(!data||!valid())return
  // On Apple WebKit the first partial write to a large field can block
  // presentation for 100–160 ms. Submit a complete level instead, then
  // let the compositor present the running camera before swapping rigs.
  if(navigator.vendor?.startsWith('Apple')){
    await uploadTurn(stage,()=>{if(valid())r.initTexture(t)})
    return new Promise(requestAnimationFrame)
  }
  const mask=t.format===T.RedFormat
  const rows=d||h,stride=d?w*h*4:w*(mask?1:4)
  const chunk=Math.max(1,Math.floor(9*1024*1024/stride))
  for(let i=0;i<rows;i+=chunk){
    if(!valid())return
    await uploadTurn(stage,()=>{
      if(!valid())return
      if(i===0){
        t.source.dataReady=false
        r.initTexture(t)
        t.source.dataReady=true
      }
      const n=Math.min(chunk,rows-i)
      writeTexture(r,t,(gl,target)=>{
        if(d)gl.texSubImage3D(target,0,0,0,i,w,h,n,gl.RGBA,gl.UNSIGNED_BYTE,data,i*stride)
        else gl.texSubImage2D(target,0,0,i,w,n,mask?gl.RED:gl.RGBA,gl.UNSIGNED_BYTE,data,i*stride)
        if(t.generateMipmaps&&i+n===rows)gl.generateMipmap(target)
      })
    })
  }
}

export async function warmMaps(stage,world,film){
  const job=stage.relight
  const [{texture},response]=await Promise.all([world,film])
  for(const t of [texture,response]){
    if(t?.image.data&&!job.signal.aborted)await uploadTurn(stage,()=>{
      if(!job.signal.aborted)stage.renderer.initTexture(t)
    })
  }
}

export async function warmApron(stage,group){
  const r=stage.renderer
  if(!stage.relight||!stage.finish||!r.extensions.has('KHR_parallel_shader_compile'))return
  const previous=r.getRenderTarget()
  try{
    r.setRenderTarget(stage.finish.target)
    return r.compileAsync(group,stage.live,stage.scene)
  }finally{r.setRenderTarget(previous)}
}

export async function cabinImage(stage,key,url,fallback,ground=false,small=false,job=stage.relight){
  if(!job||
    typeof createImageBitmap==='undefined'||typeof OffscreenCanvas==='undefined')return fallback()
  if(ground)job.apron=true
  else job.sky=key
  let t
  try{
    const response=await fetch(url,{signal:job.signal})
    if(!response.ok)throw Error('Missing panorama')
    const bytes=new Uint8Array(await response.arrayBuffer())
    if(job.signal.aborted)return
    const mask=ground&&key!=='light'
    const [data,[w,h]]=await unpackAsync(bytes,0,'sky',[ground,small,mask])
    if(job.signal.aborted)return
    t=new T.DataTexture(data,w,h,mask?T.RedFormat:T.RGBAFormat)
    t.generateMipmaps=true
    if(ground){
      t.anisotropy=small?2:4
      if(key==='noise')t.wrapS=t.wrapT=T.MirroredRepeatWrapping
    }else t.wrapS=T.RepeatWrapping
    t.minFilter=T.LinearMipmapLinearFilter
    t.magFilter=T.LinearFilter
    t.needsUpdate=true
    await upload(stage,t,()=>!job.signal.aborted)
    if(!window.LIGHT_TUNE?.retainCPU)t.image.data=null
    return t
  }catch{
    t?.dispose()
    if(!job.signal.aborted)return fallback()
  }
}
