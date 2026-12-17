import {Unzlib} from 'fflate'
import {transform} from './codec.mjs'

// Stream each input to bound temporary memory. In particular, never allocate
// a second volume to hold the lighting difference between two cabin variants.
async function inflate(bytes,out,add){
  let at=0,offset=0
  function accept(value){
    if(offset+value.length>out.length)throw Error('Oversized lighting field')
    if(add){
      for(let j=0;j<value.length;j++)out[offset+j]+=value[j]
    }else out.set(value,offset)
    offset+=value.length
  }
  if(typeof DecompressionStream!=='function'){
    const reader=new Unzlib(accept)
    for(let at=0;at<bytes.length;at+=4096)
      reader.push(bytes.subarray(at,at+4096),at+4096>=bytes.length)
    if(offset!==out.length)throw Error('Incomplete lighting field')
    return
  }
  const stream=new ReadableStream({pull(controller){
    if(at>=bytes.length){controller.close();return}
    controller.enqueue(bytes.subarray(at,at+65536))
    at+=65536
  }})
  const reader=stream.pipeThrough(new DecompressionStream('deflate')).getReader()
  for(;;){
    const {value,done}=await reader.read()
    if(done)break
    accept(value)
  }
  if(offset!==out.length)throw Error('Incomplete lighting field')
}

export async function restore({bytes,length,transport}){
  const out=new Uint8Array(length)
  await inflate(bytes,out,false)
  transform(out,transport.recipe,true)
  if(transport.patch)await inflate(transport.patch,out,true)
  return out
}
