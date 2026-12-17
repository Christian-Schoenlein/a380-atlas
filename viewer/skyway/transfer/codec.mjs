// Reversible byte transforms only. These run on the *original* deflate input,
// before the existing texture assembler. All additions wrap modulo 256.
function delta(a,lo,hi,stride,inverse){
  if(inverse){
    for(let i=lo+stride;i<hi;i++)a[i]+=a[i-stride]
  }else{
    for(let i=hi-1;i>=lo+stride;i--)a[i]-=a[i-stride]
  }
}

function study(a,[,n,countBytes,planes,diffs,plain],inverse){
  // Keep high depth and normals in their original order. Use them with
  // ray side as a stable sort key for the remaining planes in each tile.
  const head=a.length-n*planes
  const counts=countBytes===1?a:new Uint16Array(a.buffer,a.byteOffset,head/2)
  const tile=65536, bins=new Uint32Array(16384)
  const order=new Uint16Array(tile), temp=new Uint8Array(tile)
  let column=-1,left=0
  for(let offset=0;offset<n;offset+=tile){
    const len=Math.min(tile,n-offset),start=head+offset
    bins.fill(0)
    for(let j=0;j<len;j++){
      while(!left){
        if(++column>=head/countBytes)throw Error('Missing lighting columns')
        left=counts[column]
      }
      const i=start+j
      const code=
        ((a[i+n]>>>1)<<7)|((a[i+2*n]>>>5)<<4)|((a[i+3*n]>>>5)<<1)
      const id=code|(column&1)
      order[j]=id
      bins[id]++
      left--
    }
    for(let id=0,pos=0;id<bins.length;id++){
      const count=bins[id]
      bins[id]=pos
      pos+=count
    }
    for(let j=0;j<len;j++)order[j]=bins[order[j]]++
    for(let p=0;p<planes;p++){
      if(plain&(1<<p))continue
      const at=start+p*n
      if(inverse){
        if(diffs&(1<<p))delta(a,at,at+len,1,true)
        temp.set(a.subarray(at,at+len))
        for(let j=0;j<len;j++)a[at+j]=temp[order[j]]
      }else{
        for(let j=0;j<len;j++)temp[order[j]]=a[at+j]
        a.set(temp.subarray(0,len),at)
        if(diffs&(1<<p))delta(a,at,at+len,1,false)
      }
    }
  }
}

export function transform(a,recipe,inverse){
  const [type,n,width]=recipe
  if(type==='study')study(a,recipe,inverse)
  else if(type==='travel')delta(a,a.length-64*n,a.length,4*n,inverse)
  else if(type==='rgb'){
    if(width&&inverse){
      delta(a,n,2*n,width,true)
      delta(a,n,2*n,1,true)
    }
    const sign=inverse?1:-1
    for(let i=0;i<n;i++){
      const g=a[n+i]*sign
      a[i]+=g
      a[2*n+i]+=g
    }
    if(width&&!inverse){
      delta(a,n,2*n,1,false)
      delta(a,n,2*n,width,false)
    }
  }else throw Error('Unknown lighting transform')
  return a
}
