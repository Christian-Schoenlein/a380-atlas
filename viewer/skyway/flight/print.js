import * as T from 'three'

function readPixels(blob,signal,channel,resizeWidth){
  return new Promise(resolve=>{
    const worker=new Worker(new URL('./air/print-worker.js',location.href))
    function end(data){
      signal?.removeEventListener('abort',cancel)
      worker.terminate()
      resolve(data)
    }
    function cancel(){end(null)}
    worker.onmessage=e=>end(e.data)
    worker.onerror=()=>end(null)
    signal?.addEventListener('abort',cancel,{once:true})
    try{worker.postMessage({blob,channel,resizeWidth})}
    catch{end(null)}
  })
}

// Some WebKit backends block the main thread while converting a large
// ImageBitmap to the destination format. Keep the 8-bit texture intact.
// The fallback takes the same path as the small non-streamed decals.
export async function artwork(blob,signal,channel=-1,large=true,resizeWidth=0){
  signal?.throwIfAborted()
  const decoded=large&&typeof OffscreenCanvas==='function'&&await readPixels(blob,signal,channel,resizeWidth).catch(()=>null)
  signal?.throwIfAborted()
  if(decoded){
    const {width,height,pixels}=decoded
    // A cached worker from the previous release can return all four
    // channels. The shader still reads RG in that case.
    const count=pixels.length/(width*height)
    const map=new T.DataTexture(pixels,width,height,count===2?T.RGFormat:count===1?T.RedFormat:T.RGBAFormat)
    map.magFilter=T.LinearFilter
    map.minFilter=T.LinearMipmapLinearFilter
    map.generateMipmaps=true
    map.needsUpdate=true
    return map
  }
  const image=await createImageBitmap(blob,{colorSpaceConversion:'none',premultiplyAlpha:'none',
    ...(resizeWidth?{resizeWidth,resizeQuality:'high'}:{})})
  if(signal?.aborted){image.close();signal.throwIfAborted()}
  const map=new T.Texture(image)
  map.addEventListener('dispose',()=>image.close())
  map.flipY=false
  if(channel===0)map.format=T.RedFormat
  map.needsUpdate=true
  return map
}
