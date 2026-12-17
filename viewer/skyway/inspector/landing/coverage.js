import {inflate,unbase64} from '../../../decode.js'
import additions from './clusters.json'
import ground from './ground.json'

// A short supplemental ID survey covers surfaces revealed by the new
// opening, with the original margins left intact. Index entries retain
// their old 48-triangle (eye) and 32-triangle (walk) group addresses.
// Copy only the active cell in the 53 × 8 × 2 floor grid.
function combine(encoded,p,masks,start=0,end=p.length){
  const bytes=inflate(unbase64(encoded))
  const patch=new Uint32Array(bytes.buffer,bytes.byteOffset,bytes.byteLength/4)
  const length=end-start+(start?1:0)
  const data=new Uint32Array(length+patch.length)
  data.set(p.subarray(start,end),start?1:0)
  data.set(patch,length)
  if(start)for(const [tag,offset] of masks)masks.set(tag,offset-start+1)
  for(let i=length;i<data.length;){
    const tag=data[i]&0xffffff,n=data[i++]>>>24
    const base=masks.get(tag)
    if(base&&data[base-1]>>>24===n){
      for(let j=0;j<n;j++)data[base+j]|=data[i+j]
    }else if(!base&&(start||base===0))masks.set(tag,i)
    i+=n
  }
  return data
}

export function widen(shot,p,masks){
  return additions[shot]&&p[2]===48?combine(additions[shot],p,masks):p
}

export function widenFloor(cell,p,masks){
  return ground[cell]?combine(ground[cell],p,masks,p[cell],p[cell+1]):p
}
