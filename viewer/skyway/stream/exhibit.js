// Reconstruct the packed volumes and shared border texels in the decoder.
export function exhibit(raw,words=12){
  const pos=4*words
  const header=new Float32Array(raw.buffer,raw.byteOffset,words)
  const [w,h,d,bz]=header
  const n=w*h*d
  if(![w,h,d].every(x=>Number.isInteger(x)&&x>0&&x<=256)||bz!==header[10]||raw.length!==pos+n*4)
    throw new Error('Invalid exhibit lighting volume')
  const rgba=new Uint8Array(n*4)
  for(let i=0;i<n;i++){
    rgba[4*i]=raw[pos+i];rgba[4*i+1]=raw[pos+i+n]
    rgba[4*i+2]=raw[pos+i+2*n];rgba[4*i+3]=raw[pos+i+3*n]
  }
  if(words===12&&header[11]<0){
    // A neighbouring tile owns each common face. Restore the upper
    // endpoints in reverse spatial order, including edges and corners.
    const data=new Uint32Array(rgba.buffer)
    const nx=header[8],ny=header[9],plane=w*h
    function address(i){
      return 5*rgba[i*4]+5*w*rgba[i*4+1]+plane*(bz+35*rgba[i*4+2])
    }
    function copy(i,j,step,along,across){
      if(!rgba[j*4+3])return
      const dest=address(i)+4*step,src=address(j)
      for(let layer=0;layer<7;layer++)for(let y=0;y<5;y++){
        const a=5*layer*plane+across*y
        for(let x=0;x<5;x++)data[dest+a+along*x]=data[src+a+along*x]
      }
    }
    for(let z=bz-1;z>=0;z--)for(let y=ny-1;y>=0;y--)for(let x=nx-1;x>=0;x--){
      const i=x+y*w+z*plane
      if(!rgba[i*4+3])continue
      if(x+1<nx)copy(i,i+1,1,w,plane)
      if(y+1<ny)copy(i,i+w,w,1,plane)
      if(z+1<bz)copy(i,i+plane,plane,1,w)
    }
  }
  return [header.slice(),rgba]
}

// The eight local service volumes use a horizontal delta predictor.
// Keep their 48 MB decoded arrays in the worker until they are complete.
export function service(raw){
  const header=new Float32Array(raw.buffer,raw.byteOffset,404)
  const [w,h,d,count]=header
  const n=w*h*d
  if(count!==8||w!==240||d!==240||h!==208||raw.length!==1616+4*n)throw Error('Invalid service light field')
  const rgba=new Uint8Array(4*n)
  for(let c=0;c<4;c++){
    let src=1616+c*n
    for(let i=c;i<4*n;){
      let sum=0
      for(let x=0;x<w;x++,i+=4)rgba[i]=sum+=raw[src++]
    }
  }
  return [header.slice(),rgba]
}
