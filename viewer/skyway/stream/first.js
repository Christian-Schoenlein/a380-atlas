import {chooseFirst} from './priority.mjs'
import exposed from '../inspector/landing/sightlines.json'
// First draw on the detailed model. Filtered spherical harmonics keep
// the original sample offset in metres at each resolution.
import * as T from 'three'
import {unpackAsync} from './transfer.js'

export async function exterior(key,preview,full){
  const decode=async bytes=>{
    const [header,data]=await unpackAsync(bytes,0,'bounce')
    const [w,h,d]=header
    const texture=new T.Data3DTexture(data,w,h,d)
    texture.magFilter=texture.minFilter=T.LinearFilter
    if(!window.LIGHT_TUNE?.retainCPU)texture.onUpdate=tex=>{tex.image.data=null;tex.onUpdate=null}
    texture.needsUpdate=true
    return {texture,start:new T.Vector4(...header.slice(4,7),1/header[7]),
      bounds:new T.Vector4(...header.slice(8,11),header[11]),range:header.slice(12)}
  }
  if(preview){
    try{
      const response=await fetch('dawn/bounce-'+key+'.bin')
      if(response.ok)return await decode(new Uint8Array(await response.arrayBuffer()))
    }catch{}
  }
  return decode(await full())
}

export async function coefficientTexture(field,bytes,stride){
  const dims=field.size.map(n=>Math.ceil(n/stride))
  const [x,y,z]=dims
  bytes.rawLength=x*y*z*12
  const pixels=await unpackAsync(bytes,0,'cabin',dims)
  const tex=new T.Data3DTexture(pixels,x,y*3,z)
  tex.minFilter=tex.magFilter=T.LinearFilter
  tex.needsUpdate=true
  tex.userData.sampleStride=stride
  return tex
}

export async function firstLight(key,field,full){
  if(!globalThis.__A380_LIGHT_MIP__)return full()
  try{
    const response=await fetch('dawn/'+key+'.bin')
    if(!response.ok)return full()
    return await coefficientTexture(field,new Uint8Array(await response.arrayBuffer()),3)
  }catch{return full()}
}
export function attachGrid(owner,field,tex){
  const u=owner.u
  const stride=tex.userData.sampleStride||1
  const step=field.step*stride
  const offset=field.step*(stride-1)*.5
  const origin=field.origin.map(value=>value+offset)
  const dims=field.size.map(n=>Math.ceil(n/stride))
  u.cabinGrid.value?.dispose()
  u.cabinOrigin.value.set(...origin,1)
  u.cabinScale.value.set(...dims,1/step)
  u.cabinBias.value=(window.LIGHT_TUNE?.cabinBias??.78)/stride
  u.cabinGrid.value=tex
}

let rooms,reading
export function prepareRoom(stage){
  if(!globalThis.__A380_LIGHT_MIP__||stage.clip||stage.motion||stage.pickInfo&&!stage.seated)return
  const scene=stage.activeShot.scene
  if(!stage.seated&&scene!=='19'&&(!['01','24','25','27','46','47'].includes(scene)||Math.abs(stage.live.position.y)>3.6||
      stage.live.position.z<3.2||stage.live.position.z>10.5))return
  // Prefer the request started with the catalogue. Waiting until the first
  // camera is mounted can miss the scheduling window on a slow connection.
  if(window.LIGHT_TUNE?.schedule===false)return
  if(!rooms&&!reading){
    const request=window.__a380Rooms||fetch('dawn/rooms.bin')
    delete window.__a380Rooms
    reading=request.then(async res=>{
      if(!res?.ok)throw Error('Missing room index')
      if(res.body&&typeof DecompressionStream==='function'){
        rooms=await new Response(res.body.pipeThrough(new DecompressionStream('deflate'))).json()
      }else{
        const data=await unpackAsync(new Uint8Array(await res.arrayBuffer()))
        rooms=JSON.parse(new TextDecoder().decode(data))
      }
    }).catch(()=>rooms=null)
  }
  return reading
}

// The camera turns about a fixed eye in interior views. Keep what can be
// seen in every direction there, including behind the initial framing.
// The ordinary front-facing selection always remains available as a guard.
export function panorama(stage,frustum){
  const eye=stage.eyeline
  if(!eye?.active||stage.clip||window.LIGHT_TUNE?.around===false)return null
  if(window.LIGHT_TUNE?.around==='audit')return {has:()=>true}
  if(!rooms?.visible||window.LIGHT_TUNE?.schedule===false)return null
  const shot=stage.activeShot,list=rooms.visible[shot.id]
  if(!list)return null
  if(!eye.reserve){
    if(exposed[shot.id])eye.exposed=new Set(exposed[shot.id])
    eye.reserve=new Set([...list,...rooms.glass[shot.scene==='25'?'24':shot.scene],...(eye.exposed||[])])
  }
  // Preserve the initial frustum across turns. Otherwise merely looking
  // around would cause the streamer to request more invisible geometry.
  if(eye.frame)frustum.copy(eye.frame)
  else eye.frame=frustum.clone()
  return eye.reserve
}

export function roomFirst(stage,state,A){
  if(globalThis.__A380_LIGHT_MIP__&&window.LIGHT_TUNE?.schedule!==false)
    chooseFirst(stage,state,A,rooms)
}

if(globalThis.__FLIGHT_DEBUG__)globalThis.roomPriority={prepareRoom,roomFirst,T}
