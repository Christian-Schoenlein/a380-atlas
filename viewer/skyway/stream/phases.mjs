// The preview is a second difference per animation channel. The second
// packet restores the exact source float bits, including signed zeros.
export function decodePhase(raw,width,frames,detail){
  const n=width*frames
  if(raw.length!==n*(detail?4:2))throw Error('Incorrect wing animation length')
  const rows=detail?new Int32Array(n):new Float32Array(n)
  let p=0
  for(let col=0;col<width;col++){
    let position=0,slope=0
    for(let i=col;i<n;i+=width,p++){
      let v=raw[p]|(raw[n+p]<<8)
      if(detail)v|=(raw[2*n+p]<<16)|(raw[3*n+p]<<24)
      const delta=(v>>>1)^-(v&1)
      if(detail)rows[i]=delta
      else{
        slope+=delta
        position+=slope
        rows[i]=position/8192
      }
    }
  }
  return rows
}

export function restore(samples,patch){
  if(patch.length!==samples.length)throw Error('Incomplete wing animation')
  const u=new Int32Array(samples.buffer,samples.byteOffset,samples.length)
  for(let i=0;i<u.length;i++)u[i]+=patch[i]
  return samples
}
