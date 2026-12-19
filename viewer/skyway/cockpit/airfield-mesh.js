import * as T from 'three'
import {sheet} from './airfield-art.js'

const tau=Math.PI*2
const stride=12
export const tile=(x,y,u,v)=>[[x,v],[u,v],[u,y],[x,y]]
const blank=[[-1,-1],[-1,-1],[-1,-1],[-1,-1]]

// All of the static geometry is one draw. Keep the tug in a second batch
// so it can travel down the service lane without touching the vertex data.
export function scenery(material,capacity=1024){
  const rgb=new T.Color()
  let data=new Float32Array(stride*4*capacity),count=0
  function quad(a,b,c,d,hex,k=1,bottom=1,uv=blank,gloss=.18,normals){
    if(count+4*stride>data.length){
      const large=new Float32Array(data.length*2)
      large.set(data)
      data=large
    }
    const p=c[0]-a[0],q=c[1]-a[1],r=c[2]-a[2]
    const u=d[0]-b[0],v=d[1]-b[1],w=d[2]-b[2]
    const nx=q*w-r*v,ny=r*u-p*w,nz=p*v-q*u
    rgb.setHex(hex).multiplyScalar(k)
    const points=[a,b,c,d]
    for(let i=0;i<4;i++){
      const n=i<2?bottom:1
      const pt=points[i]
      data[count++]=pt[0]
      data[count++]=pt[1]
      data[count++]=pt[2]
      data[count++]=normals?normals[i][0]:nx
      data[count++]=normals?normals[i][1]:ny
      data[count++]=normals?normals[i][2]:nz
      data[count++]=rgb.r*n
      data[count++]=rgb.g*n
      data[count++]=rgb.b*n
      data[count++]=gloss
      data[count++]=uv[i][0]/sheet[0]
      data[count++]=uv[i][1]/sheet[1]
    }
  }
  function box(x,y,z,l,w,h,tint,k=1){
    const a=x-l/2,b=x+l/2,c=y-w/2,d=y+w/2,e=z+h
    const base=[[b,c,z],[b,d,z],[a,d,z],[a,c,z]]
    const top=base.map(([x,y])=>[x,y,e])
    for(let i=0;i<4;i++){
      const j=(i+1)%4
      quad(base[i],base[j],top[j],top[i],tint,k,z<.7?.65:.89)
    }
    quad(...top,tint,k)
    if(z>.01)quad(...base,tint,k*.74)
  }
  function drum(x,y,z,r,h,R,hex,n=12){
    const edge=(i,r,z)=>[x+r*Math.cos(i*tau/n),y+r*Math.sin(i*tau/n),z]
    const normal=i=>[Math.cos(i*tau/n),Math.sin(i*tau/n),(r-R)/h]
    for(let i=0;i<n;i++){
      const normals=n>=12?[normal(i),normal(i+1),normal(i+1),normal(i)]:undefined
      quad(edge(i,r,z),edge(i+1,r,z),edge(i+1,R,z+h),edge(i,R,z+h),hex,1,.83,blank,.22,normals)
    }
    for(let i=1;i<n-1;i+=2)
      quad(...[0,i,i+1,i+2].map(j=>edge(j,R,z+h)),hex)
  }
  // Square strut between two arbitrary bearings, with a round option.
  function rod(a,b,width,tint,n=4,k=1){
    const direction=new T.Vector3().fromArray(b).sub(new T.Vector3().fromArray(a)).normalize()
    const right=new T.Vector3()
    right.set(Math.abs(direction.z)>.9?1:0,0,Math.abs(direction.z)>.9?0:1).cross(direction).normalize()
    const up=new T.Vector3().crossVectors(direction,right)
    const cap=(p,i)=>{
      const s=.5*width*Math.sin(i*tau/n),c=.5*width*Math.cos(i*tau/n)
      return [p[0]+s*up.x+c*right.x,p[1]+s*up.y+c*right.y,p[2]+s*up.z+c*right.z]
    }
    for(let i=0;i<n;i++)quad(cap(a,i),cap(a,i+1),cap(b,i+1),cap(b,i),tint,k)
  }
  // Pair of tyres with a steel rim and hub on the visible end of each axle.
  function wheels(x,y,r,width){
    const n=r>.3?16:10
    const edge=(j,w,R=r)=>[x+w,y+R*Math.cos(tau*j/n),r+R*Math.sin(tau*j/n)]
    const a=width/2,b=a-r*.64
    rod([x-a,y,r],[x+a,y,r],r*.41,0x353841)
    for(let i=0;i<n;i++){
      for(const s of [-1,1])quad(edge(i,s*b),edge(i+1,s*b),edge(i+1,s*a),edge(i,s*a),0x111823)
      quad(edge(i,a),edge(i+1,a),edge(i+1,a+r*.09,r*.57),edge(i,a+r*.09,r*.57),0x20222b)
      quad(edge(i,a+r*.09,r*.57),edge(i+1,a+r*.09,r*.57),edge(i+1,a,r*.31),edge(i,a,r*.31),0x919ba4)
    }
    for(let i=1;i<n-1;i+=2){
      const ids=[0,i,i+1,i+2]
      quad(...ids.map(j=>edge(j,a,r*.31)),0x394550)
      quad(...ids.map(j=>edge(j,-b)),0x161b22)
    }
  }
  function mesh(name){
    const g=new T.BufferGeometry(),n=count/stride
    const indices=n>65535?new Uint32Array(n*1.5):new Uint16Array(n*1.5)
    for(let i=0,j=0;i<n;i+=4){
      indices[j++]=i;indices[j++]=i+1;indices[j++]=i+2
      indices[j++]=i;indices[j++]=i+2;indices[j++]=i+3
    }
    const buffer=new T.InterleavedBuffer(data.subarray(0,count),stride)
    g.setIndex(new T.BufferAttribute(indices,1))
    g.setAttribute('position',new T.InterleavedBufferAttribute(buffer,3,0))
    g.setAttribute('normal',new T.InterleavedBufferAttribute(buffer,3,3))
    g.setAttribute('finish',new T.InterleavedBufferAttribute(buffer,4,6))
    g.setAttribute('uv',new T.InterleavedBufferAttribute(buffer,2,10))
    const result=new T.Mesh(g,material)
    result.name=name
    return result
  }
  return {box,quad,drum,wheels,rod,mesh}
}

// A small two-channel bake from the actual ramp triangles. Red is height
// toward the low sun, green is proximity to the ground. It runs once at
// cockpit entry. A second, smaller footprint travels with the moving tug.
export const ray=[3.56,2.44]
export const shadow={x:135,y:110,span:220,size:1536}
export const train={x:47,y:12,span:22,size:256}
export function shelter(mesh,footprint=shadow){
  const [dx,dy]=ray,{x:ox,y:oy,span:world,size}=footprint
  const pixels=new Uint8Array(size*size*2),scale=size/world
  const verts=mesh.geometry.attributes.position.data.array
  const p=new Float32Array(12)
  // Span rasterisation keeps triangles with a long, narrow projection
  // (light poles, railings, etc.) cheap even on a phone.
  function raster(a,b,c,contact){
    let temp
    if(p[a+1]>p[b+1]){temp=b;b=a;a=temp}
    if(p[a+1]>p[c+1]){temp=c;c=a;a=temp}
    if(p[b+1]>p[c+1]){temp=c;c=b;b=temp}
    const x=p[a],y=p[a+1],z=p[a+2],x1=p[b],y1=p[b+1],z1=p[b+2],x2=p[c],y2=p[c+1],z2=p[c+2]
    const u=x1-x,v=y1-y,s=x2-x,t=y2-y,det=u*t-v*s
    if(Math.abs(det)<.01)return
    const top=Math.max(2,Math.ceil(y)),bottom=Math.min(size-3,Math.floor(y2))
    if(bottom<top)return
    const slope=((z1-z)*t-(z2-z)*v)/det,ax=s/t,bx=v?u/v:0,cx=t>v?(s-u)/(t-v):0
    const az=(z2-z)/t
    for(let j=top;j<=bottom;j++){
      const left=x+(j-y)*ax,right=j<y1?x+(j-y)*bx:x2+(j-y2)*cx
      const lo=Math.max(2,Math.ceil(Math.min(left,right))),hi=Math.min(size-3,Math.floor(Math.max(left,right)))
      let i=2*(j*size+lo)+contact
      let value=z+(j-y)*az+(lo-left)*slope
      for(let k=lo;k<=hi;k++,i+=2,value+=slope)if(value>pixels[i])pixels[i]=value
    }
  }
  for(let base=0;base<verts.length;base+=4*stride){
    if(verts[base+9]<0)continue // distant landscape
    for(let channel=0;channel<2;channel++){
      if(channel&&Math.min(verts[base+2],verts[base+stride+2],verts[base+stride*2+2],verts[base+stride*3+2])>2.6)continue
      for(let j=0;j<4;j++){
        const i=base+stride*j,z=verts[i+2]
        p[j*3]=(verts[i]+ox+(channel?0:dx*z))*scale-.5
        p[j*3+1]=(verts[i+1]+oy+(channel?0:dy*z))*scale-.5
        p[j*3+2]=channel?245/(1+z*1.17):Math.min(255,z*12+.5)
      }
      raster(0,3,6,channel)
      raster(0,6,9,channel)
    }
  }
  const shade=new T.DataTexture(pixels,size,size,T.RGFormat)
  shade.minFilter=shade.magFilter=T.LinearFilter
  shade.needsUpdate=true
  return shade
}
