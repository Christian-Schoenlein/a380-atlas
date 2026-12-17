import {MeshoptDecoder} from 'meshoptimizer/meshopt_decoder.module.js'
self.onmessage=async e=>{
 try{
  const {name,base}=e.data
  const stream=await fetch(base+name+'.mesh')
  if(!stream.ok)throw Error('Missing '+name+' payload')
  const [buffer]=await Promise.all([new Response(stream.body.pipeThrough(new DecompressionStream('deflate'))).arrayBuffer(),MeshoptDecoder.ready])
  const size=new DataView(buffer).getUint32(0,true)
  const {parts,textures}=JSON.parse(new TextDecoder().decode(new Uint8Array(buffer,4,size)))
  let off=4+size
  const transfers=[]
  for(const p of parts){
   const verts=new Uint8Array(p.v*p.stride),ix=new Uint8Array(p.n*(p.v>65535?4:2))
   MeshoptDecoder.decodeVertexBuffer(verts,p.v,p.stride,new Uint8Array(buffer,off,p.vs));off+=p.vs
   MeshoptDecoder.decodeIndexBuffer(ix,p.n,p.v>65535?4:2,new Uint8Array(buffer,off,p.is));off+=p.is
   // Upload every byte once. Sharing a single buffer through differently
   // typed Three.js views would duplicate it in GPU memory.
   const all=new Uint16Array(verts.buffer),step=p.stride/2
   const attr=new Uint16Array(3*p.v),xyz=new Uint16Array((step-3)*p.v)
   for(let i=0,k=0,j=0;i<all.length;i+=step){
    xyz[k++]=all[i];xyz[k++]=all[i+1];xyz[k++]=all[i+2]
    attr[j++]=all[i+3];attr[j++]=all[i+4];attr[j++]=all[i+5]
    if(step===8){xyz[k++]=all[i+6];xyz[k++]=all[i+7]}
   }
   p.vertices=xyz.buffer;p.attributes=attr.buffer;p.index=ix.buffer
   transfers.push(xyz.buffer,attr.buffer,ix.buffer)
  }
  const grain=buffer.byteLength>off?buffer.slice(off):null
  if(grain)transfers.push(grain)
  self.postMessage({parts,textures,grain},transfers)
 }catch(e){self.postMessage({error:e.message})}
}
