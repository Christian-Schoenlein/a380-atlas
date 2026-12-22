// Preparing byte arrays in the worker keeps ImageBitmap conversion and
// channel extraction out of the frame that submits a texture to WebGL.
async function prepare({blob,channel,resizeWidth,bitmap}){
  if(bitmap){
    const image=await createImageBitmap(blob,bitmap)
    postMessage({image},[image])
    return
  }
  // Canvas 2D composites premultiplied pixels. Passing straight-alpha
  // WebP here clips the chart's RGB in WebKit. getImageData below returns
  // the straight bytes required by the shader, including elevation in A.
  const image=await createImageBitmap(blob,{premultiplyAlpha:'premultiply',colorSpaceConversion:'none'})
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
    if(channel===-2){
      // A local map has a classification mask in R and fine detail in G.
      pixels=new Uint8Array(width*height*2)
      for(let i=0,j=0;i<pixels.length;i+=2,j+=4){
        pixels[i]=bytes[j]
        pixels[i+1]=bytes[j+1]
      }
    }else if(channel>=0){
      pixels=new Uint8Array(width*height)
      for(let i=0,j=channel;i<pixels.length;i++,j+=4)pixels[i]=bytes[j]
    }
    postMessage({width,height,pixels},[pixels.buffer])
  }finally{image.close()}
}
self.onmessage=({data})=>prepare(data).catch(()=>postMessage(null))
