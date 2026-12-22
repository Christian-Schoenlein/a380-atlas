// The old light bake has no samples beneath or behind the original pots.
// Keep the replacement's exact surface, adding light samples on broad
// flat panels. Every midpoint is shared by the two neighbouring faces.
import * as T from 'three'

function refine(g,source,shade){
  const pos=g.attributes.position.array
  const p=Array.from(pos),n=Array.from(g.attributes.normal.array),f=Array.from(g.attributes.finish.array)
  const map=new Map(),index=[],colors=Array.from(source)
  const old=source.length/12
  for(let i=old;i<f.length;i++){
    const color=shade(f[i],g.attributes.access.getX(i))
    for(let k=0;k<3;k++)colors[i*12+8+k]=color[k]
    colors[i*12+11]=f[i]
  }
  const distance=(i,j)=>(p[3*i]-p[3*j])**2+(p[3*i+1]-p[3*j+1])**2+(p[3*i+2]-p[3*j+2])**2
  function split(a,b,c){
    const ab=distance(a,b),ac=distance(a,c),bc=distance(b,c)
    const longest=Math.max(ab,ac,bc)
    if(longest<.017**2){index.push(a,b,c);return}
    if(longest===ac)[a,b,c]=[c,a,b]
    else if(longest===bc)[a,b,c]=[b,c,a]
    const key=Math.min(a,b)*2**32+Math.max(a,b)
    let mid=map.get(key)
    if(mid===undefined){
      mid=f.length
      map.set(key,mid)
      for(let k=0;k<3;k++){
        p.push(.5*(p[3*a+k]+p[3*b+k]))
        n.push(Math.round(.5*(n[3*a+k]+n[3*b+k])))
        colors[mid*12+8+k]=Math.round(.5*(colors[a*12+8+k]+colors[b*12+8+k]))
      }
      f.push(f[a]);colors[mid*12+11]=f[a]
    }
    split(a,mid,c);split(mid,b,c)
  }
  const ix=g.index.array
  for(let i=0;i<ix.length;i+=3){
    const a=ix[i],b=ix[i+1],c=ix[i+2]
    // Only the two tray tops and the faces behind the pots receive
    // these shadows. Leave the rounded edges and hidden faces alone.
    const k=3*a
    const tray=n[k+2]>110&&p[k+2]>.24&&p[k+2]<.26
    const guard=n[k+1]<-110&&p[k+1]>.29&&p[k+2]<.48
    if(a<old&&f[a]===199&&(tray||guard))split(a,b,c)
    else index.push(a,b,c)
  }
  g.setIndex(index)
  g.setAttribute('position',new T.Float32BufferAttribute(p,3))
  g.setAttribute('normal',new T.Int8BufferAttribute(n,3,true))
  g.setAttribute('finish',new T.Uint16BufferAttribute(f,1))
  // The light now lives in the returned byte stream for every sample.
  g.deleteAttribute('access')
  return colors
}

// Orthographic depth in the light's frame. All work happens in the build
// process. No shadow maps, lamps or extra geometry passes on the phone.
function project(depth,size,v,index){
  depth.fill(-Infinity)
  for(let i=0;i<index.length;i+=3){
    const a=index[i]*3,b=index[i+1]*3,c=index[i+2]*3
    const x=v[a],y=v[a+1],z=v[a+2]
    const u=v[b]-x,w=v[b+1]-y,p=v[c]-x,q=v[c+1]-y
    const det=u*q-w*p
    if(Math.abs(det)<.01)continue
    const x0=Math.ceil(Math.min(x,v[b],v[c])),x1=Math.floor(Math.max(x,v[b],v[c]))
    const y0=Math.ceil(Math.min(y,v[b+1],v[c+1])),y1=Math.floor(Math.max(y,v[b+1],v[c+1]))
    for(let j=y0;j<=y1;j++)for(let k=x0;k<=x1;k++){
      const s=((k-x)*q-(j-y)*p)/det,t=((j-y)*u-(k-x)*w)/det
      if(s>=0&&t>=0&&s+t<=1){
        const h=z+s*(v[b+2]-z)+t*(v[c+2]-z),cell=size*j+k
        if(depth[cell]<h)depth[cell]=h
      }
    }
  }
}

export function brewLight(g,bytes,shade){
  const colors=refine(g,bytes,shade)
  g.computeBoundingSphere()
  const {center,radius}=g.boundingSphere
  const {position,normal}=g.attributes,size=640,scale=(size/2-2)/radius
  const depth=new Float32Array(size*size),v=new Float32Array(position.count*3)
  const open=new Float32Array(position.count),total=new Float32Array(position.count)
  const count=64
  for(let j=0;j<count;j++){
    // Cosine-weighted visibility under the broad cabin and ceiling sources.
    const z=(j+.5)*2/count-1,r=Math.sqrt(1-z*z),az=j*2.39996323
    const c=Math.cos(az),s=Math.sin(az)
    for(let i=0,k=0;i<position.count;i++,k+=3){
      const x=position.getX(i)-center.x,y=position.getY(i)-center.y,h=position.getZ(i)-center.z
      v[k]=size*.5+scale*(s*x-c*y)
      v[k+1]=size*.5+scale*(r*h-z*(c*x+s*y))
      v[k+2]=r*(c*x+s*y)+z*h
    }
    project(depth,size,v,g.index.array)
    for(let i=0,k=0;i<position.count;i++,k+=3){
      const d=r*(c*normal.getX(i)+s*normal.getY(i))+z*normal.getZ(i)
      if(d<.05)continue
      const w=d*(1+.35*z-.45*s*r)
      total[i]+=w
      const h=depth[size*Math.round(v[k+1])+Math.round(v[k])]
      if(h-v[k+2]<.0016/d)open[i]+=w
    }
  }
  const out=new Uint8ClampedArray(colors.length)
  for(let i=0;i<position.count;i++){
    const id=colors[i*12+11]
    let gain=1
    if(i>=bytes.length/12||id===189||id===199){
      const ambient=open[i]/Math.max(total[i],.001)
      gain=id===209?.50+.75*ambient:.34+.89*ambient
    }
    for(let k=0;k<3;k++)out[i*12+8+k]=colors[i*12+8+k]*gain
    out[i*12+11]=id
  }
  return out
}
