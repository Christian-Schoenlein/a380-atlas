// An HTML image may be decoded synchronously at the point that WebGL
// first sees it. A cabin placard can share a 4096² atlas. Decode its
// pixels off-thread so turning to face it cannot stall a walk.
import * as T from 'three'
import {planPrints,printExtent,containsPrint} from './prints.js'
import {unpackAsync} from './transfer.js'

// Metal uploads of very large sRGB images can block for 100+ ms. Stage
// their RGBA bytes as a plain lossless texture, then copy texels 1:1 on
// the GPU into the original sRGB-encoded mip chain, including alpha.
function stager(stage){
  const renderer=stage.renderer
  const camera=new T.Camera()
  const src={value:null},area={value:new T.Vector4()}
  const plane=new T.Mesh(new T.PlaneGeometry(2,2),new T.ShaderMaterial({
    uniforms:{src,area},depthTest:false,depthWrite:false,toneMapped:false,
    vertexShader:'void main(){gl_Position=vec4(position.xy,0.,1.);}',
    fragmentShader:`
      uniform sampler2D src;
      uniform vec4 area;
      void main(){
        ivec2 source=ivec2(gl_FragCoord.xy)+ivec2(area.xy);
        ivec2 full=ivec2(area.zw);
        vec4 c=texelFetch(src,(source+full)%full,0);
        gl_FragColor=sRGBTransferEOTF(c);
      }`
  }))
  plane.frustumCulled=false
  return (rt,source,width,height,extent)=>{
    const previous=renderer.getRenderTarget()
    try{
      src.value=source
      // Keep every used texel plus a gutter for filtered mip lookups.
      const [x,y,w,h,cols,rows]=extent
      area.value.set(x,y,cols,rows)
      rt.texture.repeat.set(width/w,height/h)
      rt.texture.offset.set(-x/w,-y/h)
      rt.setSize(w,h)
      renderer.setRenderTarget(rt)
      renderer.render(plane,camera)
    }finally{
      renderer.setRenderTarget(previous)
      src.value=null
      source.dispose()
    }
    stage.request()
  }
}
function sample(image){
  image.flipY=false
  image.generateMipmaps=false
  image.magFilter=image.minFilter=T.NearestFilter
  image.colorSpace=T.NoColorSpace
  image.needsUpdate=true
  return image
}

const owned=new WeakMap()
const panels=new Map()

async function readImage(url,signal){
  const response=await fetch(url,{signal})
  if(!response.ok)throw Error('Missing artwork')
  return new Uint8Array(await response.arrayBuffer())
}

// The same welcome screen is fitted to armrests and partitions. Each
// sampler needs its own buffer when the decoder transfers ownership.
async function screen(url){
  if(!panels.has(url))panels.set(url,readImage(url).catch(e=>{panels.delete(url);throw e}))
  return (await panels.get(url)).slice()
}
export const preparePrints=(lib,lists,data,boundsOnly)=>planPrints(lib,lists,data,owned,boundsOnly)
let coverage

// The catalogue supplies min/span of every UV channel for both levels.
// A 4K sheet of legends has more than 2,900 completely transparent rows.
function verticalRange(data,key){
  if(window.LIGHT_TUNE?.trimPaper===false)return 1
  if(!coverage){
    const bounds=new Map()
    for(const mesh of data.meshes){
      for(const rows of [mesh.h,mesh.l]){
        if(!rows)continue
        for(const entry of rows){
          const id=entry[0],s=entry[7]
          if(id<0)continue
          const max=s[7]<0?1:s[7]+65535*s[9]
          bounds.set(id,Math.max(max,bounds.get(id)||0))
        }
      }
    }
    coverage=bounds
  }
  return Math.min(1,(coverage.get(key)||1)+.07)
}

export function artwork(stage,texture,url,image,large,data,id){
  if(window.LIGHT_TUNE?.bitmaps===false){
    image.src=url
    return texture
  }
  const transfer=large&&window.LIGHT_TUNE?.stageArt!==false
  let rt,target=stage.source.printBounds?.get(id),extent,oldWidth,oldHeight,job
  let compressed
  const stop=new AbortController()
  const fraction=transfer?verticalRange(data,id):1
  if(transfer){
    stage.print??=stager(stage)
    rt=new T.WebGLRenderTarget(1,1,{
      colorSpace:texture.colorSpace,generateMipmaps:true,depthBuffer:false,
      anisotropy:texture.anisotropy,wrapS:texture.wrapS,wrapT:texture.wrapT,
      minFilter:texture.minFilter,magFilter:texture.magFilter
    })
    image.onload=()=>upload(sample(texture),image.naturalWidth,image.naturalHeight)
  }
  function upload(source,width,height){
    oldWidth=width;oldHeight=height
    extent=printExtent(texture,width,height,fraction,target)
    stage.print(rt,source,width,height,extent)
  }
  // An orbit may add other sheets. Keep the old contents live until a
  // replacement is ready, then widen once for the rest of this visit.
  function fit(bounds,reset){
    if(!rt)return
    if(job)return job.then(()=>{if(!stop.signal.aborted)return fit(bounds,false)})
    if(!extent){
      if(target){
        target[0]=Math.min(target[0],bounds[0]);target[1]=Math.min(target[1],bounds[1])
        target[2]=Math.max(target[2],bounds[2]);target[3]=Math.max(target[3],bounds[3])
      }
      return
    }
    const next=printExtent(texture,oldWidth,oldHeight,fraction,bounds)
    const areaSaved=extent[2]*extent[3]-next[2]*next[3]
    if(containsPrint(extent,next)&&(!reset||areaSaved<2e6))return
    if(!target&&!reset)return
    target=reset?bounds:null
    job=load().finally(()=>job=null)
    return job
  }
  async function load(){
    if(typeof OffscreenCanvas!=='undefined'&&typeof createImageBitmap==='function'){
      try{
        let bytes
        if(compressed)bytes=compressed.slice()
        else{
          bytes=data.night?.summit.includes(id)?await screen(url):await readImage(url,stop.signal)
          if(transfer)compressed=bytes.slice()
        }
        const [pixels,dims]=await unpackAsync(bytes,0,'art')
        const [width,height]=dims
        if(stop.signal.aborted)return
        if(transfer){
          upload(sample(new T.DataTexture(pixels,width,height)),width,height)
        }else{
          texture.isDataTexture=true
          texture.image={width,height,data:pixels}
          texture.onUpdate=()=>{
            texture.image.data=null
            texture.onUpdate=null
          }
          image.onload()
        }
        return
      }catch{}
    }
    if(stop.signal.aborted)return
    if(transfer)target=null
    image.src=url
  }
  const map=rt?.texture||texture
  owned.set(map,{large,used:0,fit,release(){
    image.onload=image.onerror=null
    stop.abort()
    if(rt)rt.dispose()
    else texture.dispose()
  }})
  const loading=load()
  if(globalThis.__FLIGHT_DEBUG__)map.userData.settled=loading.then(async()=>{
    if(image.src&&!image.complete)await image.decode().catch(()=>{})
  })
  return map
}

// All solid faces share a depth material. Three copies the colour map
// onto it even when the shadow shader has no alpha cutout. The cached
// sampler can then refer to an evicted decal when returning through a
// loading door. Strip the unused map from the shadow pass only.
function solidShadow(renderer,object,camera,light,geometry,depth){
  depth.map=null
}

// Broad changes of view should not keep the previous cabin's 4K sheets
// in graphics memory. Dispose only textures without a single live user.
// Small common signs remain hot for seat-to-seat and aisle navigation.
export function trimArtwork(lib,model,preview){
  if(!lib.textures.size)return
  const unused=preview||window.LIGHT_TUNE?.recycle===false?null:new Set(lib.textures.values())
  for(const g of [model,lib.stage.horizon]){
    if(!g)continue
    for(const obj of g.children){
      const mat=obj.material
      if(obj.castShadow&&mat.map&&!mat.alphaTest&&!mat.alphaToCoverage&&!obj.customDepthMaterial&&
         obj.onBeforeShadow===T.Object3D.prototype.onBeforeShadow)obj.onBeforeShadow=solidShadow
      if(!unused)continue
      if(Array.isArray(mat))for(const m of mat)unused.delete(m.map)
      else unused.delete(mat.map)
    }
  }
  if(!unused)return
  const done=new Set(),retain=[]
  for(const map of lib.textures.values()){
    const entry=owned.get(map)
    if(!entry)continue
    if(!unused.has(map))entry.used=lib.clock
    else if(entry.large)done.add(map)
    else if(window.LIGHT_TUNE?.trimPaper!==false)retain.push(map)
  }
  // The small sheets can add up to 86 MB after crossing sections.
  // Allow the nearby seats and aisle signs to stay warm during a walk.
  retain.sort((a,b)=>owned.get(b).used-owned.get(a).used)
  let budget=lib.stage.walk?3_200_000:1_500_000
  for(const map of retain){
    const im=map.image
    const area=im?.width&&im?.height?im.width*im.height:512*512
    if(area<=budget)budget-=area
    else done.add(map)
  }
  if(!done.size)return
  for(const [k,entry] of lib.finishes){
    const m=Array.isArray(entry)?entry.at(-1):entry
    if(done.has(m.map)){
      lib.finishes.delete(k)
      m.dispose()
    }
  }
  for(const [name,map] of lib.textures)if(done.has(map)){
    lib.textures.delete(name)
    owned.get(map).release()
    owned.delete(map)
  }
}

// The oblique cabin views use numerical WebP fields behind each pressure
// window. Their values are linear data. Never run these through an sRGB
// conversion, or allocate their mip levels as if they were photographs.
export async function windowField(src,field){
  if(window.LIGHT_TUNE?.bitmaps!==false&&typeof OffscreenCanvas!=='undefined'&&typeof createImageBitmap==='function'){
    try{
      const response=await fetch(src)
      if(!response.ok)return
      const [pixels,dims]=await unpackAsync(new Uint8Array(await response.arrayBuffer()),0,'art')
      if(dims[0]!==field.w||dims[1]!==field.h)return
      const t=new T.DataTexture(pixels,field.w,field.h)
      t.minFilter=t.magFilter=T.LinearFilter
      t.onUpdate=()=>{t.image.data=null;t.onUpdate=null}
      t.needsUpdate=true
      return t
    }catch{}
  }
}

// Light emissive display art while the enclosing geometry is in flight.
// A black 1x1 fallback reads as an unpowered flight deck. Request exactly
// the maps used by the first draw, including the night substitutions.
export function lightDisplays(lib,active,A){
  const cam=lib.stage.live
  if(!cam.isPerspectiveCamera)return
  const frustum=new T.Frustum().setFromProjectionMatrix(
    new T.Matrix4().multiplyMatrices(cam.projectionMatrix,cam.matrixWorldInverse))
  const close=id=>{
    const box=A.items[id].box
    return box.distanceToPoint(cam.position)<3.1&&frustum.intersectsBox(box)
  }
  const summit=A.night?.summit||[]
  const panel=A.textures.findIndex(t=>t.name==='avionics.png')
  const legends=A.textures.findIndex(t=>t.name==='legends.png')
  for(const entry of active.values()){
    const override=entry.style?.screen
    for(const [key] of A.meshes[entry.id][entry.level]){
      const display=summit.includes(key)
      if(key<0||!display&&key!==panel&&key!==legends)continue
      if(!entry.items.some(close))continue
      const tex=display&&override!==undefined?override:key
      if(tex>=0)lib.texture(tex,entry.high||!A.textures[tex].small)
    }
  }
}
