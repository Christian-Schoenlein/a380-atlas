// CubeUV layout of a 1024-pixel equirectangular probe in this release of
// Three. Work on half-float bit patterns, including the alpha padding.
export const width=768,height=1024,area=width*height,bytesPerWorld=area*6+area/8
export const curveSize=64**3*3

export function restoreSky(raw,base){
  if(raw.length!==bytesPerWorld)throw Error('Incomplete environment map')
  const view=new Uint16Array(area*4)
  for(let c=0;c<3;c++){
    const lo=c*area,hi=lo+3*area
    for(let i=0;i<area;i+=width){
      let dx=0
      for(let x=i;x<i+width;x++){
        const zig=raw[lo+x]+(raw[hi+x]<<8),j=x*4+c
        dx+=(zig>>>1)^-(zig&1)
        view[j]=dx+(i?view[j-width*4]:0)
      }
    }
  }
  for(let p=0,j=0;p<area;p++,j+=4){
    view[j]+=view[j+1]
    view[j+2]+=view[j+1]
    view[j+3]=raw[area*6+(p>>3)]&(1<<(p&7))?0x3c00:0
  }
  if(base)for(let i=0;i<view.length;i++)view[i]+=base[i]
  return view
}

export function restoreCurve(data){
  if(data.length!==curveSize)throw Error('Incomplete film response')
  const result=new Uint8Array(64**3*4)
  // Independent colour planes. A LUT line along blue changes slowly.
  for(let i=0,j=0;i<64**3;i++,j+=4){
    result[j]=data[i]+(i<4096?0:result[j-16384])
    result[j+1]=data[i+64**3]+(i<4096?0:result[j-16383])
    result[j+2]=data[i+2*64**3]+(i<4096?0:result[j-16382])
    result[j+3]=255
  }
  return result
}
