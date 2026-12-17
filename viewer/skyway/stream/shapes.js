// The mesher wrote signed 16-bit position deltas and signed 8-bit normal
// deltas for each shape. Keep those numbers until the actual draw (or pick).
// A local palette replaces repeated normals, including the all-zero vector.
export function readShapes(decoder,bytes,offset,count,shapes){
  const layers=shapes.length,n=layers*count
  const pixels=new Uint16Array(n*4),units=new Float32Array(layers*3)
  const shape=new Uint8Array(count*12),signed=new Int16Array(shape.buffer)
  const dictionary=new Map(),table=[]
  let cursor=0
  for(let t=0;t<layers;t++){
    const [length,sx,sy,sz]=shapes[t]
    units.set([sx,sy,sz],3*t)
    decoder.decodeVertexBuffer(shape,count,12,bytes.subarray(offset,offset+length))
    offset+=length
    for(let i=0;i<count;i++){
      const j=12*i,a=shape[j+6],b=shape[j+7],c=shape[j+8]
      const key=a|(b<<8)|(c<<16)
      let tag=0
      if(key){
        tag=dictionary.get(key)
        if(tag===undefined){
          tag=dictionary.size+1
          if(tag>65535)throw Error('Pose palette exceeds 16 bits')
          dictionary.set(key,tag)
          table.push(a^128,b^128,c^128,0)
        }
      }
      pixels[cursor++]=signed[6*i]+32768
      pixels[cursor++]=signed[6*i+1]+32768
      pixels[cursor++]=signed[6*i+2]+32768
      pixels[cursor++]=tag
    }
  }
  const span=n+dictionary.size
  const width=Math.min(span,1024),height=Math.ceil(span/width)
  if(height>2048)throw Error('Pose field too tall')
  const data=new Uint16Array(width*height*4)
  data.set(pixels)
  data.set(table,4*n)
  return {units,data,width,height,count,layers,span,offset}
}
