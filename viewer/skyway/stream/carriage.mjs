// Preserve the controller's original projection grid and paint the sixteen
// light states from a palette of measured colours. Each surface stores a
// component ID and a 24-bit pointer to its complete illumination curve.
export function carriage(raw,[columns,n,width,frames]){
  const view=new DataView(raw.buffer,raw.byteOffset,16)
  const colours=view.getUint32(8,true),curves=view.getUint32(12,true)
  const base=n+columns,rows=base+32768
  const expected=16+2*columns+8*n+colours*4+32*curves
  if(view.getUint32(0,true)!==columns||view.getUint32(4,true)!==n||frames!==16||
     colours>65536||rows+curves*4>2**24||raw.length!==expected)throw Error('Incorrect motion light field')
  const data=new Uint16Array(Math.ceil((rows+curves*4)/width)*width*4)
  const bytes=new Uint8Array(data.buffer)
  let at=columns
  for(let i=0;i<columns;i++){
    const left=raw[16+2*i],right=raw[17+2*i]
    data[4*i]=at&65535;data[4*i+1]=at>>>16
    data[4*i+2]=left;data[4*i+3]=right
    at+=left+right
  }
  if(at!==base)throw Error('Incomplete projection grid')
  const hit=16+2*columns,links=hit+5*n
  for(let j=0;j<5;j++){
    const start=hit+j*n
    for(let i=0;i<n;i++)bytes[(columns+i)*8+j]=raw[start+i]
  }
  for(let i=0;i<n;i++){
    const key=raw[links+i]|(raw[links+n+i]<<8)|(raw[links+n*2+i]<<16)
    if(key>=curves)throw Error('Invalid pose curve')
    const offset=rows+key*4
    bytes[8*(columns+i)+5]=offset>>>16
    data[4*(columns+i)+3]=offset&65535
  }
  const palette=hit+8*n,pose=palette+4*colours
  bytes.set(raw.subarray(palette,pose),base*8)
  for(let k=0;k<16;k++){
    const lo=pose+2*k*curves
    for(let i=0,j=rows*4+k;i<curves;i++,j+=16){
      const zz=raw[lo+i]|(raw[lo+curves+i]<<8)
      data[j]=(k===0?0:data[j-1])+((zz>>>1)^-(zz&1))
    }
  }
  return data
}

export const paletteShader=`
  vec4 timingSample(uvec4 hit,int k){
    int track=int(hit.w|((hit.z>>8u)<<16u));
    uvec4 quad=studyRow(track+(k>>2));
    int colour=int(quad[k&3]);
    ivec3 grid=studyGrid.xyz;
    int start=grid.x*grid.y+grid.x*grid.z+grid.y*grid.z+studyGrid.w;
    uvec4 pair=studyRow(start+(colour>>1));
    return studyFlux((colour&1)==0?pair.xy:pair.zw);
  }
`
