// The studio and airfield share the same high sky. Their lower reflections
// are short, lossless differences. The original probes are kept as a
// fallback for a partial host upload or an older lighting catalogue.
import * as T from 'three'
import {unpackAsync} from './transfer.js'
import {fetchBin} from './network.js'
import {width,height,bytesPerWorld,curveSize} from './sky-pixels.mjs'

const read=key=>fetchBin('dawn/lighting/'+key+'.bin')
let afternoon
function common(){
  if(!afternoon)afternoon=read('afternoon').catch(error=>{afternoon=null;throw error})
  return afternoon.then(bytes=>bytes.slice())
}

function release(t){
  t.onUpdate=()=>{t.image.data=null;t.onUpdate=null}
  t.magFilter=t.minFilter=T.LinearFilter
  t.needsUpdate=true
  return t
}

export async function world(sky,floor,fallback){
  if(window.LIGHT_TUNE?.worlds===false)return fallback()
  try{
    const [main,ground]=await Promise.all([
      sky==='afternoon'?common():read(sky),floor&&read(sky+'-'+floor)
    ])
    main.rawLength=bytesPerWorld
    const rgba=await unpackAsync(main,0,'world',ground?[ground]:[])
    const texture=release(new T.DataTexture(rgba,width,height,T.RGBAFormat,T.HalfFloatType))
    texture.colorSpace=T.LinearSRGBColorSpace
    texture.mapping=T.CubeUVReflectionMapping
    return {texture,dispose(){texture.dispose()}}
  }catch{return fallback()}
}

export async function response(film,fallback){
  if(window.LIGHT_TUNE?.worlds===false)return fallback()
  try{
    const packed=await read('response-'+film)
    packed.rawLength=curveSize
    const pixels=await unpackAsync(packed,0,'curve')
    return release(new T.Data3DTexture(pixels,64,64,64))
  }catch{return fallback()}
}
