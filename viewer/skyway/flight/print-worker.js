// Preparing byte arrays in the worker keeps ImageBitmap conversion and
// channel extraction out of the frame that submits a texture to WebGL.
async function prepare({blob,channel,resizeWidth}){
  const image=await createImageBitmap(blob,{premultiplyAlpha:'none',colorSpaceConversion:'none'})
  const width=resizeWidth||image.width
  const height=resizeWidth?Math.round(image.height*width/image.width):image.height
  try{
    const canvas=new OffscreenCanvas(width,height)
    const ctx=canvas.getContext('2d',{willReadFrequently:true})
    if(resizeWidth)ctx.imageSmoothingQuality='high'
    ctx.drawImage(image,0,0,width,height)
    const bytes=ctx.getImageData(0,0,width,height).data
    canvas.width=canvas.height=1
    let pixels=new Uint8Array(bytes.buffer)
    if(channel>=0){
      pixels=new Uint8Array(width*height)
      for(let i=0,j=channel;i<pixels.length;i++,j+=4)pixels[i]=bytes[j]
    }
    postMessage({width,height,pixels},[pixels.buffer])
  }finally{image.close()}
}
self.onmessage=({data})=>prepare(data).catch(()=>postMessage(null))
