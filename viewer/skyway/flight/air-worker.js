// Keep decompression, cache reordering and expansion off the animation thread.
import {MeshoptDecoder} from 'meshoptimizer/meshopt_decoder.module.js'
import {unzlibSync} from 'fflate'

async function decode(bytes) {
  const request = new Response(bytes)
  const inflated = typeof DecompressionStream==='function' && request.body
    ? new Uint8Array(await new Response(request.body.pipeThrough(new DecompressionStream('deflate'))).arrayBuffer())
    : unzlibSync(new Uint8Array(await request.arrayBuffer()))
  const end = 4+new DataView(inflated.buffer).getUint32(0,true)
  const meta = JSON.parse(new TextDecoder().decode(inflated.subarray(4,end)))
  const buffers = [], geometry = []
  let offset=end
  await MeshoptDecoder.ready
  for (const [group,spin,count,size,vs,is,x,y,z,sx,sy,sz] of meta.meshes) {
    const bytes=new Uint8Array(count*16)
    if(meta.planes){
      if(vs!==bytes.length)throw new Error('Incomplete rib geometry')
      let k=offset
      for(let j=0;j<16;j++)for(let i=j;i<bytes.length;i+=16)bytes[i]=inflated[k++]
      const words=new Uint16Array(bytes.buffer)
      for(let a=0;a<3;a++){
        let at=0
        for(let i=a;i<words.length;i+=8){
          const q=words[i]
          words[i]=at+=(q>>>1)^-(q&1)
        }
      }
    }else MeshoptDecoder.decodeVertexBuffer(bytes,count,16,inflated.subarray(offset,offset+vs))
    offset+=vs
    const index=new (count>65535 ? Uint32Array : Uint16Array)(size)
    MeshoptDecoder.decodeIndexBuffer(new Uint8Array(index.buffer),size,index.BYTES_PER_ELEMENT,inflated.subarray(offset,offset+is))
    offset+=is
    if(meta.predict)for(let i=12;i<bytes.length;i+=16){
      bytes[i]+=bytes[i+1]
      bytes[i+2]+=bytes[i+1]
    }
    const shorts=new Uint16Array(bytes.buffer), signed=new Int16Array(bytes.buffer)
    const position=new Float32Array(count*3), oct=new Int16Array(count*2), finish=new Uint16Array(count)
    const light=new Uint8Array(count*4), from=new Uint32Array(bytes.buffer), to=new Uint32Array(light.buffer)
    for (let i=0,j=0; i<count; i++,j+=8) {
      position[3*i]=x+shorts[j]*sx
      position[3*i+1]=y+shorts[j+1]*sy
      position[3*i+2]=z+shorts[j+2]*sz
      finish[i]=shorts[j+3]
      oct[2*i]=signed[j+4]
      oct[2*i+1]=signed[j+5]
      to[i]=from[4*i+3]
    }
    // Draw the flight-deck and cabin glazing last. The cabin behind the
    // laminated panes becomes visible as the skin lifts off.
    let clear=0
    if(group==='skinL'||group==='skinR'){
      const panes=[]
      for(let i=0;i<index.length;i+=3){
        if(finish[index[i]]===8||finish[index[i]]===12)panes.push(index[i],index[i+1],index[i+2])
        else if(panes.length){
          const j=i-panes.length
          index[j]=index[i];index[j+1]=index[i+1];index[j+2]=index[i+2]
        }
      }
      clear=panes.length
      if(clear)index.set(panes,index.length-clear)
    }
    buffers.push(index.buffer,position.buffer,oct.buffer,finish.buffer,light.buffer)
    geometry.push({group,spin,clear,index,position,oct,finish,light,bounds:[x,y,z,sx*65535,sy*65535,sz*65535]})
  }
  if(offset!==inflated.byteLength)throw new Error('Incomplete flight geometry')
  postMessage({geometry,meta},buffers)
}
self.onmessage = ({data})=>decode(data).catch(error=>postMessage({error:String(error)}))
