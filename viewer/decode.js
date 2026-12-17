import { MeshoptDecoder } from 'meshoptimizer'
import { unzlibSync } from 'fflate'

export const ready = MeshoptDecoder.ready
export const inflate = bytes => unzlibSync(bytes)

export function unbase64(source) {
  if (Uint8Array.fromBase64) return Uint8Array.fromBase64(source)
  const raw = atob(source), bytes = new Uint8Array(raw.length)
  for (let i=0; i<bytes.length; i++) bytes[i]=raw.charCodeAt(i)
  return bytes
}

// The angle-preserving coordinates, material data and UVs all come from
// Blender. Only triangle ordering and the vertex representation change here.
export function unpack(bytes, start, primitives) {
  let offset = start
  return primitives.map(([tex, alpha, count, length, stride, vs, is, span, shapes]) => {
    const data=new Uint8Array(count * stride)
    MeshoptDecoder.decodeVertexBuffer(data,count,stride,bytes.subarray(offset,offset+vs))
    offset+=vs
    const index=new (count>65535 ? Uint32Array : Uint16Array)(length)
    MeshoptDecoder.decodeIndexBuffer(new Uint8Array(index.buffer),length,index.BYTES_PER_ELEMENT,bytes.subarray(offset,offset+is))
    offset+=is
    const u16 = new Uint16Array(data.buffer)
    const normal=new Int8Array(count*3), position=new Float32Array(count*3)
    const finish=new Uint16Array(count), uv=tex>=0 ? new Float32Array(count*2) : null
    const wide = stride > (uv?16:12)
    for (let i=0,p=0; i<count; i++,p+=stride) {
      const o=p>>1, h=p+stride-4
      for (let a=0;a<3;a++) {
        const q=u16[o+a]+(wide?(data[h+a]<<16):0)
        position[i*3+a]=span[a]+span[3+a]*q
        normal[i*3+a]=data[p+8+a]
      }
      finish[i]=u16[o+3]
      if(uv) {
        uv[i*2]=span[6]+span[8]*u16[o+6]
        uv[i*2+1]=span[7]+span[9]*u16[o+7]
      }
    }
    const targets=[]
    if(shapes)for(const [length,sx,sy,sz] of shapes){
      const shape=new Uint8Array(count*12)
      MeshoptDecoder.decodeVertexBuffer(shape,count,12,bytes.subarray(offset,offset+length))
      offset+=length
      const signed=new Int16Array(shape.buffer), normals=new Int8Array(shape.buffer)
      const delta=new Float32Array(count*3), bent=new Float32Array(count*3)
      for(let j=0;j<count;j++){
        delta[j*3]=signed[j*6]*sx
        delta[j*3+1]=signed[j*6+1]*sy
        delta[j*3+2]=signed[j*6+2]*sz
        for(let a=0;a<3;a++)bent[j*3+a]=normals[j*12+6+a]/63.5
      }
      targets.push({delta,normal:bent})
    }
    return { position, normal, uv, finish, index, alpha, tex, targets }
  })
}
