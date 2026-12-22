import {weaveMap} from '../../cabin-weave.js'
import {MeshoptDecoder} from 'meshoptimizer/meshopt_decoder.module.js'
const shots=globalThis.__A380_SHOTS__
async function inflate(url){
  const response=await fetch(url)
  if(!response.ok)throw Error('Missing detail payload '+url)
  return new Response(response.body.pipeThrough(new DecompressionStream('deflate'))).arrayBuffer()
}
self.onmessage=async e=>{
 try{
  const {name,base,cabinDetails,hasSurface}=e.data
  // An old, pre-weave tab can still use the original camera packets.
  const file=cabinDetails&&shots?.[name]||name+'.mesh'
  const [buffer]=await Promise.all([inflate(base+file),MeshoptDecoder.ready])
  const size=new DataView(buffer).getUint32(0,true)
  const {parts,textures,surface}=JSON.parse(new TextDecoder().decode(new Uint8Array(buffer,4,size)))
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
   transfers.push(p.vertices,p.attributes,p.index)
  }
  let grain=buffer.byteLength>off?buffer.slice(off):null
  if(surface&&!hasSurface)grain=await inflate(base+surface)
  // Tabs opened before this update still request the original red-only map.
  if(cabinDetails&&(hasSurface!==undefined||name==='cabin'||name==='aisle'||name==='washroom')&&grain?.byteLength===48**3+256**2){
   const volume=48**3,packed=new Uint8Array(volume+256**2*4)
   packed.set(new Uint8Array(grain,0,volume))
   packed.set(weaveMap(new Uint8Array(grain,volume),1),volume)
   grain=packed.buffer
  }
  if(grain)transfers.push(grain)
  self.postMessage({parts,textures,grain,surface},transfers)
 }catch(e){self.postMessage({error:e.message})}
}
