// Both the packager and the optional runtime reader use the same schema.
// The mask uses original (item, level, primitive) addresses throughout.
export function floorIndex(raw){
  if(raw.byteLength%4)return
  const p=new Uint32Array(raw.buffer,raw.byteOffset,raw.byteLength/4)
  const [signature,batch,width,rows,x,y,n,end]=p
  const base=9+2*width*rows
  if(signature!==0xa3805a03||batch!==32||width!==53||rows!==8||x!==1000||y!==900||
      !n||end!==p.length||p[base-1]!==end||p[8]!==base+n||base+n>=end)return
  const tags=new Set(p.subarray(base,base+n))
  if(tags.size!==n)return
  let cells=0
  for(let i=8;i<base-1;i++){
    if(p[i]>p[i+1]||p[i+1]>end)return
    if(p[i]!==p[i+1])cells++
  }
  return {p,tags,width,rows,cells,stride:batch*3}
}

export function cellMasks({p,tags},cell){
  if(p[cell]>=p[cell+1])return
  const masks=new Map()
  for(let i=p[cell];i<p[cell+1];){
    const header=p[i++],words=header>>>24,tag=header&0xffffff
    if(!words||i+words>p[cell+1]||!tags.has(tag)||masks.has(tag))return
    masks.set(tag,i)
    i+=words
  }
  return masks
}
