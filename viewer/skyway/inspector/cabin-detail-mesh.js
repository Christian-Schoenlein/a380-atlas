import {BufferAttribute} from 'three'

// Merge fitted details into the original packet. This preserves picking,
// visibility, deck cuts and lighting without issuing another draw call.
export function fitDetail(g,{index,finish},shape,offset=null,ranges=[[0,index.length]],kept=index.length){
  const count=finish.length+shape.finish.length
  for(const [name,attr] of Object.entries(g.attributes)){
    const size=attr.itemSize,src=attr.array
    const values=new src.constructor(count*size)
    values.set(src)
    if(shape[name])values.set(shape[name],src.length)
    if(offset&&name==='position')for(let i=src.length;i<values.length;i+=3){
      values[i]+=offset[0];values[i+1]+=offset[1];values[i+2]+=offset[2]
    }
    g.setAttribute(name,new BufferAttribute(values,size,attr.normalized))
  }
  const Index=count>65535?Uint32Array:Uint16Array
  const indices=new Index(kept+shape.index.length)
  let cursor=0
  for(const [a,b] of ranges){
    indices.set(index.subarray(a,b),cursor)
    cursor+=b-a
  }
  for(let i=0;i<shape.index.length;i++)indices[cursor+i]=shape.index[i]+finish.length
  g.setIndex(new BufferAttribute(indices,1))
  // The original cluster offsets no longer index this triangle list.
  g.userData.pretrim=true
}
