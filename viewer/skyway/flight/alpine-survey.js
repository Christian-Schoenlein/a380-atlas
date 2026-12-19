// Elevations at 25 m intervals in the centre and 150 m further out.
// The visible horizon is the tangent to the upper hull of the samples
// seen so far. A point enters and leaves the stack only once per sweep.
// This allows us to move shadows with the clock, even while scrubbing,
// without marching 3D rays for every fragment of every frame.
export function* survey(data,size=1664){
  const n=size*size
  if(data.length!==2*n)throw Error('Incomplete Mont Blanc relief')
  const h=new Int16Array(n)
  const relief=new Uint8ClampedArray(4*n),skyline=new Uint8Array(2*n)
  const step=new Int32Array(size),x=new Int32Array(size),z=new Int32Array(size)
  for(let i=1;i<size;i++)step[i]=step[i-1]+(i>272&&i<=1392?25:150)
  function sweep(start,inc,channel,out,stride){
    let top=-1
    for(let i=0,j=start;i<size;i++,j+=inc){
      const v=h[j],d=inc>0?step[i]:step[size-1]-step[size-1-i]
      while(top>0&&(z[top]-v)*(d-x[top-1])<=(z[top-1]-v)*(d-x[top]))top--
      const rise=top<0?0:Math.max(0,z[top]-v)
      // Encode slope as rise/(rise+run). A clear horizon is exactly zero.
      out[j*stride+channel]=rise?Math.round(255*rise/(rise+d-x[top])):0
      x[++top]=d
      z[top]=v
    }
  }
  for(let y=0;y<size;y++){
    let sum=0
    for(let x=0,i=y*size;x<size;x++,i++){
      sum+=(data[i]|data[i+n]<<8)<<16>>16
      const value=h[i]=sum+(y?h[i-size]:0)
      relief[i*4]=value>>5
      relief[i*4+1]=(value&31)<<3
    }
    sweep(y*size,1,2,relief,4)
    sweep(y*size+size-1,-1,0,skyline,2)
    if(y%24===23)yield
  }
  for(let y=0;y<size;y++){
    sweep(n-size+y,-size,1,skyline,2)
    for(let x=0,i=y*size;x<size;x++,i++){
      const radius=Math.min(x,y,size-1-x,size-1-y)
      const a=Math.min(radius,4),b=Math.min(radius,22)
      const local=h[i-a]+h[i+a]+h[i-size*a]+h[i+size*a]
      const wide=h[i-b]+h[i+b]+h[i-size*b]+h[i+size*b]
      relief[i*4+3]=255*(.45+.0028*(h[i]-.25*local)+.001*(h[i]-.25*wide))
    }
    if(y%24===23)yield
  }
  return {relief:new Uint8Array(relief.buffer),skyline}
}
