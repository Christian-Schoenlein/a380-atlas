// Edit an item in its original local frame. Keep the shot's compact XYZ,
// baked light, artwork and draw boundaries everywhere else.
import * as T from 'three'
import {MeshoptDecoder,MeshoptEncoder} from 'meshoptimizer'
import {deflateSync,inflateSync} from 'node:zlib'

const pt=new T.Vector3(),n=new T.Vector3()
function unpackNormal(bytes,o){
  const x=bytes[o]/127.5-1,y=bytes[o+1]/127.5-1,z=1-Math.abs(x)-Math.abs(y)
  return n.set(z<0?(x<0?-1:1)*(1-Math.abs(y)):x,z<0?(y<0?-1:1)*(1-Math.abs(x)):y,z)
}
function packNormal(bytes,o,{x,y,z}){
  const inv=1/(Math.abs(x)+Math.abs(y)+Math.abs(z)||1)
  bytes[o]=Math.round(127.5+127.5*(z<0?(x<0?-1:1)*(1-Math.abs(y)*inv):x*inv))
  bytes[o+1]=Math.round(127.5+127.5*(z<0?(y<0?-1:1)*(1-Math.abs(x)*inv):y*inv))
}

function batch(p){
  const {min,span,stride}=p
  const grid=new T.Matrix4().makeScale(span[0]/65535,span[1]/65535,span[2]/65535).setPosition(...min)
  const toGrid=grid.clone().invert()
  const buffers=[],faces=[]
  let count=0,length=0

  function append(bytes,indices){
    const ix=Uint32Array.from(indices,i=>i+count)
    faces.push(ix);buffers.push(bytes)
    length+=ix.length;count+=bytes.length/stride
  }
  function local(matrix,bytes,index){
    const fromWorld=matrix.clone().invert(),normals=new T.Matrix3().getNormalMatrix(fromWorld)
    const fromGrid=fromWorld.multiply(grid)
    const size=bytes.length/stride
    const xyz=new Uint16Array(bytes.buffer,bytes.byteOffset,bytes.byteLength/2)
    const position=new Float32Array(3*size),normal=new Int8Array(3*size),finish=new Uint16Array(size)
    for(let i=0,o=0;i<size;i++,o+=stride){
      pt.fromArray(xyz,o/2).applyMatrix4(fromGrid).toArray(position,3*i)
      unpackNormal(bytes,o+6).applyNormalMatrix(normals).multiplyScalar(127).round().toArray(normal,i*3)
      finish[i]=bytes[o+11]
    }
    return {position,normal,finish,index,alpha:p.alpha,uv:p.texture>=0}
  }
  function write(g,matrix,shade,source){
    const {position,normal,finish,access}=g.attributes
    const base=source?.bytes.length/stride||0
    const transform=toGrid.clone().multiply(matrix),normals=new T.Matrix3().getNormalMatrix(matrix)
    const index=new Uint32Array(g.index.array)
    const [remap,size]=MeshoptEncoder.reorderMesh(index,true,true)
    const bytes=new Uint8Array(size*stride),xyz=new Uint16Array(bytes.buffer)
    for(let i=0;i<position.count;i++){
      const to=remap[i]
      if(!(to<size))continue
      const old=i<base,k=to*stride,id=finish.getX(i)
      if(old)bytes.set(source.bytes.subarray(i*stride,(i+1)*stride),k)
      pt.fromBufferAttribute(position,i).applyMatrix4(transform).round()
      if(!(pt.x>=0&&pt.y>=0&&pt.z>=0&&pt.x<=65535&&pt.y<=65535&&pt.z<=65535))
        throw Error('Outside the camera packet at '+pt.toArray()+' in '+g.name)
      pt.toArray(xyz,k/2)
      if(!old||source?.transformNormals){
        n.fromBufferAttribute(normal,i).applyNormalMatrix(normals)
        packNormal(bytes,k+6,n)
      }
      if(!old||bytes[k+11]!==id){
        const color=shade(id,access.getX(i),old?bytes.subarray(k+8,k+12):null)
        for(let j=0;j<3;j++)bytes[k+8+j]=T.MathUtils.clamp(Math.round(color[j]),0,255)
        bytes[k+11]=id
      }
    }
    append(bytes,index)
  }
  function encode(){
    const bytes=Buffer.concat(buffers)
    const index=new Uint32Array(length)
    let offset=0
    for(const ix of faces){index.set(ix,offset);offset+=ix.length}
    const verts=MeshoptEncoder.encodeVertexBufferLevel(bytes,count,stride,3)
    const ix=MeshoptEncoder.encodeIndexBuffer(new Uint8Array(index.buffer),length,4)
    Object.assign(p,{v:count,n:length,vs:verts.length,is:ix.length})
    return [verts,ix]
  }
  return {append,local,write,encode}
}

export async function repack(view,edit,surface){
  await Promise.all([MeshoptDecoder.ready,MeshoptEncoder.ready])
  const file=inflateSync(view.bytes),size=file.readUInt32LE(0)
  const header=JSON.parse(file.subarray(4,size+4))
  const buffers=[]
  let at=4+size,modified=false
  for(const [part,p] of header.parts.entries()){
    const runs=view.parts[part]
    const verts=file.subarray(at,at+=p.vs),ix=file.subarray(at,at+=p.is)
    const plan=edit(p,runs)
    if(!plan){buffers.push(verts,ix);continue}
    const bytes=new Uint8Array(p.v*p.stride),indices=new Uint32Array(p.n)
    MeshoptDecoder.decodeVertexBuffer(bytes,p.v,p.stride,verts)
    MeshoptDecoder.decodeIndexBuffer(new Uint8Array(indices.buffer),p.n,4,ix)
    const dest=batch(p)
    let vertex=0,first=0
    for(const [id,count] of runs){
      let end=first
      while(end<indices.length&&indices[end]<vertex+count){
        if(indices[end]<vertex)throw Error('Interleaved source geometry in '+view.name)
        end++
      }
      if(end===first||(end-first)%3)throw Error('Invalid item boundary in '+view.name)
      const block=bytes.subarray(vertex*p.stride,(vertex+count)*p.stride)
      const local=indices.subarray(first,end)
      for(let j=0;j<local.length;j++)local[j]-=vertex
      if(!plan.item(dest,id,block,local))dest.append(block,local)
      vertex+=count;first=end
    }
    if(vertex!==p.v||first!==p.n)throw Error('Incomplete source map for '+view.name)
    plan.extra(dest)
    buffers.push(...dest.encode())
    modified=true
  }
  let grain=file.subarray(at)
  if(grain.length){
    const shared=surface(grain)
    if(shared){
      header.surface=shared
      grain=Buffer.alloc(0)
      modified=true
    }
  }
  if(!modified)return view.bytes
  const head=Buffer.from(JSON.stringify(header)),prefix=Buffer.alloc(4)
  prefix.writeUInt32LE(head.length)
  return deflateSync(Buffer.concat([prefix,head,...buffers,grain]),{level:9})
}
