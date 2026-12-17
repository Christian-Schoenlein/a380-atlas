// Some inspection cameras cover the entire span of the aircraft even
// though most rays through that volume never touch the selected system.
// Keep all surface samples in the original order. Group the lookup into
// spans of 32 columns, with a pointer and a mask for the occupied ones.
export function study(raw,[columns,n,width,lights,countBytes=1]){
  const bytes=18+2*lights,planes=Math.ceil(bytes/8)
  const mapBytes=2*columns*countBytes
  if((countBytes!==1&&countBytes!==2)||raw.length!==mapBytes+bytes*n)throw Error('Invalid machine illumination')
  const counts=countBytes===2?new Uint16Array(raw.buffer,raw.byteOffset,2*columns):raw
  let filled=0
  for(let i=0;i<2*columns;i+=2)if(counts[i]|counts[i+1])filled++
  const first=n*planes,groups=Math.ceil(columns/32)
  const data=new Uint16Array(Math.ceil((first+groups+filled)/width)*width*4)
  let top=0,at=first+groups
  for(let t=0;t<groups;t++){
    const header=4*(first+t)
    data[header]=at&65535
    data[header+1]=at>>>16
    let mask=0
    const end=Math.min((t+1)*32,columns)
    for(let i=t*32;i<end;i++){
      const left=counts[2*i],right=counts[2*i+1]
      if(!(left|right))continue
      mask|=1<<(i&31)
      data[4*at]=top&65535
      data[4*at+1]=top>>>16
      data[4*at+2]=left
      data[4*at+3]=right
      at++
      top+=left+right
    }
    data[header+2]=mask&65535
    data[header+3]=mask>>>16
  }
  if(top!==n||at!==first+groups+filled)throw Error('Incomplete machine illumination')
  const records=raw.subarray(mapBytes)
  const dest=new Uint8Array(data.buffer,0,first*8)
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

// GLES 3.0 has no integer bitCount. The five 32-bit operations below
// count the occupied cells preceding this one without a per-fragment loop.
export const lookup=`
  uniform int studyHead;
  uvec4 studyColumn(int i){
    uvec4 info=studyRow(studyHead+(i>>5));
    uint mask=info.z|(info.w<<16u);
    uint bit=1u<<uint(i&31);
    if((mask&bit)==0u)return uvec4(0u);
    uint a=mask&(bit-1u);
    a=a-((a>>1u)&0x55555555u);
    a=(a&0x33333333u)+((a>>2u)&0x33333333u);
    a=(a+(a>>4u))&0x0f0f0f0fu;
    uint offset=(a*0x01010101u)>>24u;
    return studyRow(int(info.x+(info.y<<16u)+offset));
  }
`
