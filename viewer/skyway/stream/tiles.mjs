// Worker-side assembly of the original 8-bit lighting channels. Select
// by camera position only. The view direction and lens are unrestricted.
export async function stitch(first,[rest,size,emitters,span,whole,unit],expand){
  const [nx,ny,nz]=size
  const [w,h,d]=unit,volume=w*h*d
  const ax=Math.ceil(nx/w),ay=Math.ceil(ny/h),az=Math.ceil(nz/d)
  const strips=!!emitters,channels=strips?16:12
  const blocks=[]
  const visited=new Uint8Array(ax*ay*az)
  let [left,top,right,bottom]=span
  if(left<0||top<0||right>nx||bottom>nz||left>=right||top>=bottom)throw Error('Light bounds')
  for(const file of [first,...rest]){
    const length=new DataView(file.buffer,file.byteOffset,file.byteLength).getUint32(0,true)
    if(length<16||length>9000000)throw Error('Light group size')
    const row=await expand(file.subarray(4),length)
    const head=new DataView(row.buffer,row.byteOffset,row.length)
    const n=head.getUint16(0,true)
    const bytes=n*volume
    const base=4+2*n
    const end=base+channels*bytes
    if(!n||head.getUint16(2,true)!==channels||end!==length)throw Error('Missing light coefficients')
    if(!strips){
      const green=base+bytes
      for(let j=green+w;j<green+bytes;j++)row[j]+=row[j-w]
      for(let j=green+1;j<green+bytes;j++)row[j]+=row[j-1]
      for(let j=0;j<bytes;j++){
        const g=row[green+j]
        row[base+j]+=g
        row[green+bytes+j]+=g
      }
    }
    for(let b=0;b<n;b++){
      const id=head.getUint16(4+b*2,true)
      if(id>=visited.length||visited[id])throw Error('Invalid light block')
      visited[id]=1
      const x=(id%ax)*w,y=(Math.floor(id/ax)%ay)*h,z=Math.floor(id/(ax*ay))*d
      if(whole||x>=left&&x<right&&z>=top&&z<bottom)blocks.push({x,y,z,row,bytes,start:base+b*volume})
    }
  }
  if(strips&&emitters.byteLength!==256*24*4)throw Error('Missing luminaire addresses')
  if(whole){left=top=0;right=nx;bottom=nz}
  // Two rows of 16 emitters fit into half of the source width.
  if(strips&&right-left<128){
    left=Math.max(0,right-128)
    right=left+128
  }
  const sx=right-left,sz=bottom-top
  const pixels=new Uint8Array(sx*ny*(channels*sz+(strips?4:0)))
  // In coverage tests, light every absent texel at full intensity. Use
  // the source dimensions, so interpolation has exactly the same rounding.
  if(whole==='audit')pixels.fill(255)
  for(const {x,y,z,row,bytes,start} of blocks){
    const l=Math.min(d,bottom-z),m=Math.min(h,ny-y),n=Math.min(w,right-x)
    for(let k=0;k<channels/4;k++)for(let u=0;u<l;u++){
      const plane=strips?k*sz+z-top+u:(z-top+u)*3+k
      const input=start+k*4*bytes+u*h*w
      for(let j=0;j<m;j++){
        let at=4*((plane*ny+y+j)*sx+x-left)
        for(let i=input+j*w,limit=i+n;i<limit;i++){
          pixels[at++]=row[i]
          pixels[at++]=row[i+bytes]
          pixels[at++]=row[i+2*bytes]
          pixels[at++]=row[i+3*bytes]
        }
      }
    }
  }
  if(emitters)fitLamps(pixels,sx,ny,emitters)
  return [pixels,new Uint32Array([left,top,sx,ny,sz])]
}

// For unrestricted views, move the original 256-wide last layer in
// place from the end backwards. Every record is eight RGBA texels.
export function fitLamps(pixels,w,h,source){
  if(w<128||h<48)throw Error('Insufficient luminaire storage')
  const base=pixels.length-4*w*h
  const stride=source?1024:4*w
  const table=source||pixels.subarray(base)
  for(let j=47;j>=0;j--){
    const start=(j>>1)*stride+(j&1)*512
    pixels.set(table.subarray(start,start+512),base+4*w*j)
  }
}
