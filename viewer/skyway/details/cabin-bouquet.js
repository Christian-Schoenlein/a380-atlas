import {Vector3} from 'three/src/math/Vector3.js'
import {Quaternion} from 'three/src/math/Quaternion.js'
import {arrangement} from './cabin-roses.js'

// The survey runs the other way along the aircraft from the vase's
// local axes. Align the three stems with the silver collar at the lip.
const origin=[10.733,1.029,8.787]
const axis=[-1,-1,1]
export function fitBouquet(p){
 if(p.texture!==-1||p.stride!==12)return
 const old=new Uint8Array(p.attributes)
 const source=new (p.v>65535?Uint32Array:Uint16Array)(p.index)
 const flower=i=>old[6*i+5]>=235&&old[6*i+5]<=237
 if(!source.some(flower))return
 const shape=arrangement(true,true,Vector3,Quaternion)
 const count=p.v+shape.finish.length
 const vertices=new Uint16Array(count*3),attributes=new Uint8Array(count*6)
 vertices.set(new Uint16Array(p.vertices))
 attributes.set(old)
 for(let i=0;i<shape.finish.length;i++){
  const j=3*i,o=(p.v+i)*6
  for(let k=0;k<3;k++){
   const pos=origin[k]+axis[k]*shape.position[j+k]
   const u=(pos-p.min[k])/p.span[k]
   if(!(u>=0&&u<=1))return
   vertices[3*p.v+j+k]=Math.round(65535*u)
  }
  const x=-shape.normal[j],y=-shape.normal[j+1],z=shape.normal[j+2]
  const inv=1/(Math.abs(x)+Math.abs(y)+Math.abs(z)||1)
  attributes[o]=Math.round(127.5+127.5*(z<0?(x<0?-1:1)*(1-Math.abs(y)*inv):x*inv))
  attributes[o+1]=Math.round(127.5+127.5*(z<0?(y<0?-1:1)*(1-Math.abs(x)*inv):y*inv))
  const id=shape.finish[i],light=shape.access[i*2]/255
  attributes[o+2]=id===235?18+48*light:24+(id===237?143:172)*light
  attributes[o+3]=id===235?32+72*light:3+30*light**3
  attributes[o+4]=id===235?11+31*light:12+34*light**2
  attributes[o+5]=id
 }
 // Keep the original buffers' layout for the prewarmed pipeline.
 const indices=new (count>65535?Uint32Array:Uint16Array)(source.length+shape.index.length)
 let n=0
 for(let i=0;i<source.length;i+=3){
  if(flower(source[i]))continue
  indices[n++]=source[i];indices[n++]=source[i+1];indices[n++]=source[i+2]
 }
 for(const i of shape.index)indices[n++]=p.v+i
 Object.assign(p,{v:count,n,vertices:vertices.buffer,attributes:attributes.buffer,index:indices.slice(0,n).buffer})
}
