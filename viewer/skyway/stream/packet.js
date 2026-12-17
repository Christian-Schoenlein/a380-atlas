// Both worker and restricted-browser fallback use the original unpackers.
// Raw lengths are measured by the packer, never estimated from entropy.
import {stitch} from './tiles.mjs'
import {shine,reflections} from './glints.mjs'
import {unzlibSync} from 'fflate'
import {exhibit,service} from './exhibit.js'
import {ready,unpack} from '../../decode.js'
import {unfold} from '../../unfold.js'
import {carriage} from './carriage.mjs'
import {surfacePage} from './page.mjs'
import {study} from './columns.mjs'
import {decodePhase} from './phases.mjs'
import {readTracks} from './tracks.mjs'
import {restoreSky,restoreCurve} from './sky-pixels.mjs'

async function expand(bytes,n){
  if(!n)return unzlibSync(bytes)
  const out=new Uint8Array(n)
  if(typeof DecompressionStream!=='function'||bytes.length<54000)
    return unzlibSync(bytes,{out})
  // Use native 32K-window zlib without holding a second full decoded buffer.
  const reader=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate')).getReader()
  let offset=0
  for(;;){
    const {value,done}=await reader.read()
    if(done)break
    out.set(value,offset)
    offset+=value.length
  }
  if(offset!==n)throw Error('Incomplete aircraft packet')
  return out
}

export async function decode(job){
  const {kind,bytes,skip,length}=job
  if(kind==='tiles')return stitch(bytes,job.size,expand)
  if(kind==='reflections')return reflections(bytes,job.size,expand)
  if(kind==='shine')return shine(bytes,job.size,expand,part=>decode({kind:'art',bytes:part}))
  if(kind==='art'||kind==='sky'){
    const [ground,small,mask]=kind==='sky'?job.size:[]
    const decoded=await createImageBitmap(new Blob([bytes],{type:kind==='sky'?'image/jpeg':'image/webp'}),{
      imageOrientation:ground?'flipY':'none',premultiplyAlpha:'none',colorSpaceConversion:'none'
    })
    const scale=small&&decoded.width>1536?.5:1
    const width=decoded.width*scale,height=decoded.height*scale
    const canvas=new OffscreenCanvas(width,height)
    try{
      const ctx=canvas.getContext('2d',{willReadFrequently:true})
      ctx.drawImage(decoded,0,0,width,height)
      const image=ctx.getImageData(0,0,width,height)
      let pixels=new Uint8Array(image.data.buffer)
      if(mask){
        const red=new Uint8Array(width*height)
        for(let i=0;i<red.length;i++)red[i]=pixels[i*4]
        pixels=red
      }
      return [pixels,new Uint32Array([width,height])]
    }finally{
      decoded.close()
      canvas.width=canvas.height=0
    }
  }
  if(kind==='page')return surfacePage(bytes,...job.size)
  if(kind==='mesh'){
    const view=new DataView(bytes.buffer,bytes.byteOffset,12)
    const cut=12+view.getUint32(0,true)
    const geometry=view.getUint32(4,true),light=view.getUint32(8,true)
    // An HTML fallback page from a static host must never be treated as
    // a pair of very large output lengths. Current packets expand to <4 MiB.
    if(cut>=bytes.length||cut<14||geometry+light>64*1024*1024||!geometry||!light)
      throw Error('Invalid aircraft geometry packet')
    const payload=await Promise.all([expand(bytes.subarray(12,cut),geometry),expand(bytes.subarray(cut),light)])
    if(job.size.length){
      await ready
      const meshes={}
      for(const [key,start,layout] of job.size){
        const pieces=unpack(payload[0],start,layout)
        for(const piece of pieces){
          if(!piece.field)piece.sphere=sphere(piece.position)
        }
        meshes[key]=pieces
      }
      payload.push(meshes)
    }
    return payload
  }
  const raw=await expand(bytes.subarray(skip),length)
  if(kind==='curve')return restoreCurve(raw)
  if(kind==='world'){
    const base=restoreSky(raw)
    if(!job.size[0])return base
    return restoreSky(await expand(job.size[0],length),base)
  }
  if(kind==='pose')return decodePhase(raw,...job.size)
  if(kind==='carriage')return carriage(raw,job.size)
  if(kind==='study')return study(raw,job.size)
  if(kind==='service')return service(raw)
  if(kind==='bounce')return exhibit(raw,32)
  if(kind==='exhibit')return exhibit(raw)
  if(kind==='track')return readTracks(raw)
  return unfold(job,raw)
}

// Same midpoint and maximum squared distance as BufferGeometry. Animated
// meshes still use Three's morph-aware bounds on the rendering thread.
function sphere(p){
  let x0=Infinity,y0=Infinity,z0=Infinity,x1=-Infinity,y1=-Infinity,z1=-Infinity
  for(let i=0;i<p.length;i+=3){
    x0=Math.min(x0,p[i]);x1=Math.max(x1,p[i])
    y0=Math.min(y0,p[i+1]);y1=Math.max(y1,p[i+1])
    z0=Math.min(z0,p[i+2]);z1=Math.max(z1,p[i+2])
  }
  const x=(x0+x1)/2,y=(y0+y1)/2,z=(z0+z1)/2
  let r=0
  for(let i=0;i<p.length;i+=3){
    const a=p[i]-x,b=p[i+1]-y,c=p[i+2]-z
    r=Math.max(r,a*a+b*b+c*c)
  }
  return [x,y,z,Math.sqrt(r)]
}
