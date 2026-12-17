import * as T from 'three'
import {unzlibSync} from 'fflate'

// The three sets of coefficients are nonzero only near the actual surfaces.
// Expand just those regions, copying shared edge samples into both tiles so
// hardware trilinear filtering remains continuous, including at the corners.
export function expand(bytes,offset,w,h,d){
  const [count,occupied]=new Uint32Array(bytes.buffer,offset,2)
  const nx=Math.ceil(w/3),ny=Math.ceil(h/3),nz=Math.ceil(d/3)
  if(occupied>=4096||offset+8+14*count!==bytes.length)throw Error('Invalid reflection table')
  const gaps=new Uint32Array(bytes.buffer,offset+8,count)
  const planes=bytes.subarray(offset+8+4*count)
  const codes=new Uint8Array(nx*ny*nz*4)
  const a=new Uint32Array(64**3),b=new Uint32Array(64**3),e=new Uint32Array(64**3)
  const channels=new Uint8Array(10)
  let index=0,cell=0
  for(let i=0;i<count;i++){
    index+=gaps[i]
    for(let j=0;j<10;j++)channels[j]+=planes[j*count+i]
    const va=channels[0]|channels[1]<<8|channels[2]<<16|channels[3]<<24
    const vb=channels[4]|channels[5]<<8|channels[6]<<16|0xff000000
    const red=channels[7],green=(red+channels[8])&255,blue=(red+channels[9])&255
    const ve=red|green<<8|blue<<16|0xff000000
    const x=index%w,y=Math.floor(index/w)%h,z=Math.floor(index/(w*h))
    for(let iz=Math.max(0,Math.floor((z-1)/3));iz*3<=z;iz++){
      for(let iy=Math.max(0,Math.floor((y-1)/3));iy*3<=y;iy++){
        for(let ix=Math.max(0,Math.floor((x-1)/3));ix*3<=x;ix++){
          const base=4*((iz*ny+iy)*nx+ix)
          if(!codes[base+3]){
            // Brick zero is permanently empty.
            cell++
            codes[base]=4*(cell&15)
            codes[base+1]=4*((cell>>4)&15)
            codes[base+2]=4*(cell>>8)
            codes[base+3]=255
          }
          const addr=codes[base]+x-ix*3+64*(codes[base+1]+y-iy*3)+4096*(codes[base+2]+z-iz*3)
          a[addr]=va;b[addr]=vb;e[addr]=ve
        }
      }
    }
  }
  if(cell!==occupied||index>=w*h*d)throw Error('Reflection field incomplete')
  return {codes,nx,ny,nz,a,b,e}
}

export async function reflections(base,signal){
  const res=await fetch(base+'return.bin?flight=2',{signal})
  if(!res.ok)throw Error('Missing reflection probes')
  const bytes=res.body&&typeof DecompressionStream==='function'
    ? new Uint8Array(await new Response(res.body.pipeThrough(new DecompressionStream('deflate'))).arrayBuffer())
    : unzlibSync(new Uint8Array(await res.arrayBuffer()))
  const origin=new T.Vector4().fromArray(new Float32Array(bytes.buffer,0,4))
  const [x,y,z,side]=new Int32Array(bytes.buffer,16,4)
  const length=(side+2)*(side+2)*7*4
  const {codes,nx,ny,nz,a,b,e}=expand(bytes,32+length*2,x,y,z)
  const data=new T.DataTexture(new Uint16Array(bytes.buffer,32,length),side+2,(side+2)*7,T.RGBAFormat,T.HalfFloatType)
  function linear(t){
    t.minFilter=t.magFilter=T.LinearFilter
    t.needsUpdate=true
    return {value:t}
  }
  const volume=words=>linear(new T.Data3DTexture(new Uint8Array(words.buffer),64,64,64))
  const address=new T.Data3DTexture(codes,nx,ny,nz)
  address.needsUpdate=true
  return {angular:linear(data),coefA:volume(a),coefB:volume(b),indirect:volume(e),
    address:{value:address},grid:{value:origin},fieldSize:{value:new T.Vector4(x,y,z,side)}}
}
