import * as T from 'three'
import {unpackAsync} from './transfer.js'
import {fetchPacket} from './network.js'
import {upload} from './relight.js'
import {attachGrid,firstLight,coefficientTexture} from './first.js'

let reading
async function get(name){
  const res=await fetch('dawn/volumes/'+name+'.bin')
  if(!res.ok)throw Error('Missing local lighting')
  return new Uint8Array(await res.arrayBuffer())
}
function catalog(){
  return reading??=get('index').then(data=>unpackAsync(data)).then(raw=>{
    const end=4+new DataView(raw.buffer,raw.byteOffset,4).getUint32(0,true)
    const [version,size,sets,rooms]=JSON.parse(new TextDecoder().decode(raw.subarray(4,end)))
    if(version!==3||size.join(',')!=='6,4,3')throw Error('Unknown light volume')
    const row=256*24*4
    if(raw.length!==end+rooms.length*row)throw Error('Incomplete luminaire index')
    const tables=Object.fromEntries(rooms.map((name,i)=>[name,raw.slice(end+i*row,end+(i+1)*row)]))
    return {sets,tables,size}
  })
}

export function primeFields(){
  if(window.LIGHT_TUNE?.tiles!==false)catalog().catch(()=>{})
}

async function windowField(eye,field,bank){
  const strips=!!bank
  const {sets,tables,size}=await catalog()
  const [files,span]=sets[eye][+strips]
  // Boarding shares the cabin coordinates, but has its own exterior lamps.
  const emitters=strips?tables[bank]:null
  if(strips&&!emitters)throw Error('Luminaire index')
  const [first,...rest]=await Promise.all(files.map(get))
  const whole=globalThis.__FLIGHT_DEBUG__&&window.LIGHT_TUNE?.tiles==='audit'?'audit':window.LIGHT_TUNE?.tiles==='whole'
  const [pixels,[left,top,x,y,z]]=await unpackAsync(first,0,'tiles',[rest,field.size,emitters,span,whole,size])
  const origin=field.origin.slice()
  origin[0]+=left*field.step
  origin[2]+=top*field.step
  return {...field,origin,size:[x,y,z],pixels,offset:[left,0,top]}
}

async function cropped(eye,field,full){
  if(eye){
    try{
      const data=await windowField(eye,field,false)
      const [x,y,z]=data.size
      const tex=new T.Data3DTexture(data.pixels,x,y*3,z)
      tex.userData.exactEye=eye
      tex.magFilter=tex.minFilter=T.LinearFilter
      if(!window.LIGHT_TUNE?.retainCPU)tex.onUpdate=t=>{t.image.data=null;t.onUpdate=null}
      tex.needsUpdate=true
      return [{...field,origin:data.origin,size:data.size},tex]
    }catch{}
  }
  return [field,await full()]
}

// The first draw can already afford the final diffuse field in small
// rooms. Retain its GPU texture when the other layers arrive.
async function firstField(eye,key,field,full){
  const fallback=()=>firstLight(key,field,full)
  if(eye&&window.LIGHT_TUNE?.firstField!==false){
    try{
      const [stride,code,n]=(await catalog()).sets[eye][2]
      if(stride===1)return cropped(eye,field,fallback)
      if((stride===2||stride===3)&&/^[a-f0-9]{16}$/.test(code)){
        const bytes=await get(code)
        if(bytes.length===n)return [field,await coefficientTexture(field,bytes,stride)]
      }
    }catch{}
  }
  return [field,await fallback()]
}

const stripBank=key=>key==='19'?'boarding':key==='46'||key==='47'||key?.startsWith('bed')?'beds':'cabin'
async function stripsFor(eye,key,meta,stage,read){
  if(eye){
    try{
      const part=stripBank(key)
      const cut=await windowField(eye,meta[part],part)
      return await read(key,meta,stage,cut)
    }catch{}
  }
  return read(key,meta,stage)
}

let windows
async function reflections(eye,key,info,stage,read,signal){
  const cfg=info?.[key],tune=window.LIGHT_TUNE||{}
  if(!cfg||tune.gloss===false||tune.gloss===0||typeof OffscreenCanvas==='undefined'||
     typeof createImageBitmap==='undefined')return read(key,info,stage)
  const limit=stage.renderer.capabilities.maxTextureSize
  const assign=([pixels,[w,rows,h,first,table]],scope)=>{
    const install=u=>{
      const texture=new T.DataTexture(pixels,w,rows)
      texture.magFilter=texture.minFilter=T.LinearFilter
      if(!tune.retainCPU)texture.onUpdate=t=>{t.image.data=null;t.onUpdate=null}
      texture.needsUpdate=true
      texture.userData.window=scope||'full'
      u.closeField.value.set(first,table,tune.trimMetal??1,tune.trimResolve??.5)
      u.glossOrigin.value.set(...cfg.origin,1/cfg.step)
      u.glossShape.value.set(...cfg.shape,h)
      u.glossDimensions.value.set(1/w,1/rows,cfg.tiles,w)
      u.cabinGloss.value=texture
    }
    install.region=scope
    return install
  }
  if(eye&&tune.shine!==false&&tune.fittings!==false){
    try{
      windows??=fetch('dawn/shine/index.json').then(r=>r.ok?r.json():{}).catch(()=>({}))
      const code=(await windows)[eye]
      if(code&&/^[a-f0-9]{16}$/.test(code)){
        const res=await fetch('dawn/shine/'+code+'.bin')
        if(!res.ok)throw Error('Missing reflection window')
        const count=cfg.shape.reduce((a,b)=>a*b)
        const data=await unpackAsync(new Uint8Array(await res.arrayBuffer()),0,'shine',[cfg.w,cfg.tiles,count,limit])
        return assign(data,eye)
      }
    }catch{}
  }
  if(globalThis.__A380_LIGHT_MIP__&&tune.glossWorker!==false&&tune.workers!==false){
    try{
      const extra=tune.fittings===false?null:stage.radiance.meta.fittings?.[key]
      const [raw,more]=await Promise.all([fetchPacket('cabin-reflect-'+key,signal),extra?fetchPacket('cabin-fittings-'+key,signal):null])
      return assign(await unpackAsync(raw,0,'reflections',[cfg,extra,more,limit]),null)
    }catch(error){if(signal?.aborted)throw error}
  }
  return read(key,info,stage)
}

function clear(u,gloss,grid=true,strips=true){
  const discard=(texture,origin)=>{
    origin.value.w=0
    texture.value?.dispose()
    texture.value=null
  }
  if(strips)discard(u.strips,u.stripsOrigin)
  if(grid)discard(u.cabinGrid,u.cabinOrigin)
  if(gloss)discard(u.cabinGloss,u.glossOrigin)
}

// A new gaze can reuse the same light window. A new eye can reuse the
// reflections. The entire previous view remains live until a new region,
// or the unrestricted scene for Orbit, has finished decoding.
export function setFields(owner,key,info,preview,interior,load,readGloss,readStrips){
  const {stage,u}=owner
  const meta=stage.radiance.meta
  const local=preview?null:key
  // A deck cutaway can use the small daylight grid at a distance and
  // still resolve full surface irradiance on the seat and its neighbours.
  // Leave the cockpit and full-cabin reflection atlases for seated views.
  const compact=preview||!!stage.rowSeat
  const id=stage.activeShot?.id
  const eye=interior&&globalThis.__A380_LIGHT_MIP__&&window.LIGHT_TUNE?.tiles!==false&&
    key&&id?.startsWith(key+'-')?id:null
  const touch=()=>Promise.all([
    owner.surface.set(local,meta.surface,local&&eye),
    owner.flight.set(stage.rowSeat?null:local,stage)
  ])
  const walking=stage.walk&&!owner.signal&&!preview&&key&&window.LIGHT_TUNE?.stroll!==false
  const near=walking?null:touch()
  const visit=job=>{
    if(!walking)return Promise.all([job,near])
    const mark=owner.visit={}
    const epoch=stage.epoch
    return Promise.resolve(job).then(()=>{
      if(owner.visit===mark&&stage.epoch===epoch&&stage.enabled)return touch()
    })
  }
  const same=owner.current===key
  if(same&&(!key||(!owner.preview||compact)&&(!owner.region||owner.region===eye)))
    return visit(owner.pending)
  owner.current=key
  owner.region=eye
  owner.preview=compact
  if(!key){
    clear(u,true)
    owner.stripBank=null
    owner.reflecting=owner.reflectionEye=null
    return owner.pending=near
  }
  const reuse=owner.reflecting===key&&(!owner.reflectionEye||owner.reflectionEye===eye)
  const field=info[key]
  const full=()=>load(key,field,owner.small,owner.signal)
  const retained=eye&&u.cabinGrid.value?.userData.exactEye===eye
  const grid=retained?null:compact?firstField(eye,key,field,full):cropped(eye,field,full)
  const gloss=compact||reuse?null:reflections(eye,key,meta.reflection,stage,readGloss,owner.signal)
  // The full strips for each deck layout are identical at all times of
  // day. Only the response changes. Cropped fields still belong to one eye.
  const bank=!compact&&!eye?stripBank(key):null
  const prev=owner.borrow
  const kept=prev&&bank&&bank===prev.stripBank&&!!prev.u.strips.value
  if(kept){
    for(const name of ['stripsOrigin','trimShape','lampOffset','stripsResponse'])u[name].value.copy(prev.u[name].value)
    u.strips.value=prev.u.strips.value
    u.stripsResponse.value.y=key==='27'||key==='47'?1:0
  }
  const strips=compact||kept?null:stripsFor(eye,key,meta.luminaires,stage,readStrips)
  const job=Promise.all([grid,gloss,strips]).then(async([diffuse,install,lighting])=>{
    if(owner.pending!==job){diffuse?.[1].dispose();return}
    clear(u,!reuse,!!diffuse,!kept)
    if(diffuse)attachGrid(owner,...diffuse)
    install?.(u)
    lighting?.(u)
    if(owner.signal){
      const textures=[diffuse?.[1],u.cabinGloss.value,!kept&&u.strips.value].filter(Boolean)
      await Promise.all(textures.map(t=>upload(stage,t,()=>owner.pending===job)))
    }
    owner.stripBank=bank
    owner.reflecting=reuse||!compact?key:null
    if(!reuse)owner.reflectionEye=install?.region
  })
  owner.pending=job
  return visit(job)
}
