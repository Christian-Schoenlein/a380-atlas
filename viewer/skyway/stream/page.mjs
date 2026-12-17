// A 3 m slice of the cabin. Convert the two planar source buffers
// to the exact RGBA16UI layout in a worker. The render thread only
// submits the finished page, even while the aisle camera is moving.
export function surfacePage(planes,colours,lights,m,n,stride,half,end){
  if(planes.length!==2*m+5*n||colours.length!==7*n||half<m+n||
    end<half+Math.ceil(n/2)||end*4+lights.length>stride*4)
    throw Error('Bad cabin illumination page')
  const output=new Uint16Array(stride*4)
  const bytes=new Uint8Array(output.buffer)
  let sum=m
  for(let i=0;i<m;i++){
    const a=planes[i],b=planes[m+i]
    const addr=4*i
    output[addr]=sum
    output[addr+1]=sum>>>16
    output[addr+2]=a
    output[addr+3]=b
    sum+=a+b
  }
  if(sum!==m+n)throw Error('Missing cabin lighting columns')
  for(let i=0,j=m*2;i<n;i++,j++){
    const hit=8*(m+i),fixture=8*half+4*i
    bytes[hit]=planes[j]
    bytes[hit+1]=planes[j+n]
    bytes[hit+2]=planes[j+n*2]
    bytes[hit+3]=planes[j+n*3]
    bytes[hit+4]=colours[i]
    bytes[hit+5]=colours[i+n]
    bytes[hit+6]=colours[i+n*2]
    bytes[hit+7]=planes[j+n*4]
    bytes[fixture]=colours[i+n*3]
    bytes[fixture+1]=colours[i+n*4]
    bytes[fixture+2]=colours[i+n*5]
    bytes[fixture+3]=colours[i+n*6]
  }
  output.set(lights,end*4)
  return output
}
