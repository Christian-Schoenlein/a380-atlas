// Worker and local fallback use the same byte layout. Run CPU-only light
// decompression here so the interactive renderer can keep drawing.
import {unzlibSync} from 'fflate'
export function unfold({bytes,skip,kind,size}){
  const raw=unzlibSync(bytes.subarray(skip))
  if(kind==='foils'){
    const [side,depth]=size,n=side*side*depth
    if(raw.length!==3*n)throw Error('Incorrect aerofoil data')
    const dst=new Uint8Array(4*n)
    for(let i=0;i<n;){
      let r=0,g=0,b=0
      for(const end=i+side;i<end;i++){
        dst[4*i]=r+=raw[i]
        dst[4*i+1]=g+=raw[i+n]
        dst[4*i+2]=b+=raw[i+n*2]
        dst[4*i+3]=255
      }
    }
    return dst
  }
  if(kind==='pavement'){
    const [side,az,levels]=size
    const skip=8+80*5*2*8+az*levels*9*8
    if(raw.length!==skip+side*side*12)throw new Error('Invalid apron reflection')
    for(let i=skip;i<raw.length;){
      const end=i+side*4
      for(i+=4;i<end;i++)raw[i]+=raw[i-4]
    }
    return raw
  }
  if(kind==='flight'){
    const [side,layers]=size
    const n=side*side*layers
    if(raw.length!==2*n)throw new Error('Invalid flight deck visibility')
    const pixels=new Uint16Array(n)
    for(let i=0;i<n;){
      let last=0
      for(let j=0;j<side;++j,i++)pixels[i]=last=(last+raw[i]+(raw[n+i]<<8))&65535
    }
    return pixels
  }
  if(kind==='cabin'){
    const [x,y,z]=size
    const n=x*y*z
    if(raw.length!==n*12)throw new Error('Invalid cabin volume')
    const pixels=new Uint8Array(n*12)
    const stride=x*y
    for(let bank=0;bank<3;bank++){
      let i=bank*4*n
      for(let k=0;k<z;k++){
        let at=(3*k+bank)*4*stride
        for(let j=0;j<stride;j++,i++){
          pixels[at++]=raw[i]
          pixels[at++]=raw[n+i]
          pixels[at++]=raw[2*n+i]
          pixels[at++]=raw[3*n+i]
        }
      }
    }
    return pixels
  }
  if(kind==='hull'){
    const [n,plain,extra]=size
    if(raw.length!==4*n)throw Error('Missing reflection tiles')
    const rgba=new Uint8Array(4*(n+extra))
    for(let i=0;i<n;++i){
      const green=raw[i+n]
      const carry=i<plain?0:green
      rgba[4*i]=raw[i]+carry
      rgba[4*i+1]=green
      rgba[4*i+2]=raw[i+n*2]+carry
      rgba[4*i+3]=raw[i+n*3]
    }
    return rgba
  }
  if(kind==='travel'){
    const [columns,n,w,layers,countBytes]=size
    const mapBytes=2*columns*countBytes
    if(raw.length!==mapBytes+n*(6+4*layers))throw Error('Invalid gear illumination')
    const values=columns+n*(1+Math.ceil(layers/2))
    const data=new Uint16Array(Math.ceil(values/w)*w*4)
    const counts=countBytes===2?new Uint16Array(raw.buffer,raw.byteOffset,2*columns):raw
    let top=columns
    for(let i=0;i<columns;i++){
      const left=counts[2*i],right=counts[2*i+1]
      data[4*i]=top&65535
      data[4*i+1]=top>>>16
      data[4*i+2]=left
      data[4*i+3]=right
      top+=left+right
    }
    if(top!==columns+n)throw Error('Incomplete gear light field')
    const dest=new Uint8Array(data.buffer,8*columns)
    const samples=raw.subarray(mapBytes)
    for(let j=0;j<6;j++){
      const p=n*j
      for(let i=0;i<n;i++)dest[8*i+j]=samples[p+i]
    }
    for(let k=0;k<layers;k++){
      let offset=(1+(k>>1))*n*8+(k&1)*4
      const p=n*(6+4*k)
      for(let i=0;i<n;i++){
        const green=samples[p+n+i]
        dest[offset]=green+samples[p+i]
        dest[offset+1]=green
        dest[offset+2]=green+samples[p+2*n+i]
        dest[offset+3]=samples[p+3*n+i]
        offset+=8
      }
    }
    return data
  }
  if(kind==='casing'){
    const [n,count,w]=size
    const bank=3*1024*1024
    if(raw.length!==4*n+4*count+bank)throw Error('Incorrect metal visibility field')
    const records=4*w*Math.ceil(n/(2*w))
    const dst=new Uint32Array(records+bank/4)
    const codes=new Uint32Array(raw.buffer,raw.byteOffset+n*4,count)
    let top=0
    for(let i=0;i<n;i++){
      const tag=raw[i],g=raw[2*n+i]
      const r=(raw[n+i]+g)&255,b=(raw[3*n+i]+g)&255
      dst[2*i]=tag===2?codes[top++]+2:tag
      dst[2*i+1]=r|(g<<8)|(b<<16)
    }
    if(top!==count)throw Error('Incomplete metal visibility field')
    new Uint8Array(dst.buffer,records*4).set(raw.subarray(raw.length-bank))
    return dst
  }
  if(kind==='study'){
    const [columns,n,w,lamps,countBytes=1]=size
    const bytes=18+2*lamps,planes=Math.ceil(bytes/8)
    const mapBytes=2*columns*countBytes
    if((countBytes!==1&&countBytes!==2)||raw.length!==mapBytes+bytes*n)throw Error('Invalid machine illumination')
    const data=new Uint16Array(Math.ceil((columns+planes*n)/w)*w*4)
    // Dense cross sections may stack several hundred surfaces on a ray.
    const counts=countBytes===2?new Uint16Array(raw.buffer,raw.byteOffset,2*columns):raw
    let top=columns
    for(let i=0;i<columns;i++){
      const left=counts[2*i],right=counts[2*i+1]
      data[4*i]=top&65535
      data[4*i+1]=top>>>16
      data[4*i+2]=left
      data[4*i+3]=right
      top+=left+right
    }
    if(top!==columns+n)throw Error('Incomplete machine illumination')
    const records=raw.subarray(mapBytes)
    const dest=new Uint8Array(data.buffer,8*columns)
    // Each column search reads just one compact row per candidate.
    // The angular lobe and source visibility are fetched only on a hit.
    for(let part=0;part<planes;part++){
      const c=part*8*n
      for(let j=0;j<8;j++){
        if(part*8+j>=bytes)break
        const src=c+j*n
        const color=part===0?4:part===1?0:-4
        if(j===color||j===color+2){
          const green=c+(color+1)*n
          for(let i=0;i<n;++i)dest[c+i*8+j]=records[src+i]+records[green+i]
        }else for(let i=0;i<n;++i)dest[c+i*8+j]=records[src+i]
      }
    }
    return data
  }
  if(kind==='panels'){
    const [table,n]=size
    if(raw.length!==2*table+7*n)throw Error('Invalid exterior panel table')
    const lengths=new Uint16Array(raw.buffer,raw.byteOffset,table)
    const dst=new Uint32Array(table+2*n)
    let total=0
    for(let i=0;i<table;i++){
      const count=lengths[i]
      dst[i]=total+(count<<23)
      total+=count
    }
    if(total!==n)throw Error('Missing exterior panels')
    const p=raw.subarray(2*table)
    for(let i=0;i<n;++i){
      dst[table+i]=p[i]+(p[i+n]<<8)+(p[i+n*2]<<16)+(p[i+n*3]<<24)
      const g=p[i+n*5],r=(p[i+n*4]+g)&255,b=(p[i+n*6]+g)&255
      dst[table+n+i]=r+(g<<8)+(b<<16)
    }
    return dst
  }
  return raw
}
