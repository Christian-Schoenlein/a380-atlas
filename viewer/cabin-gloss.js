// Omnidirectional captures of nearby fittings, glass, lights and upholstery.
// All five GGX octaves plus the selection and depth tables occupy one sampler.
import * as T from 'three'
import {block} from './library.js'
import {unbase64,inflate} from './decode.js'

const options=window.LIGHT_TUNE||{}
export const glossDecl=`
  uniform highp sampler2D cabinGloss;
  uniform vec4 glossOrigin,glossShape,glossDimensions;
  uniform vec2 glossResponse;
  uniform vec4 closeField;
  vec3 captureEye(int center){
    vec4 r=texelFetch(cabinGloss,ivec2(center,int(glossShape.w)),0)*255.;
    return vec3((r.x+256.*r.y)/1024.,(r.z-128.)/35.,r.w/22.);
  }
  vec2 folded(vec3 d){
    vec3 n=d/(abs(d.x)+abs(d.y)+abs(d.z));
    vec2 uv=n.z<0.?(1.-abs(n.yx))*mix(vec2(-1.),vec2(1.),step(vec2(0.),n.xy)):n.xy;
    return .5+.5*uv;
  }
  vec2 glossUV(vec2 corner,vec2 uv,int k){
    vec3 m=k==0?vec3(0.,0.,112.):k==1?vec3(114.,0.,56.):k==2?vec3(114.,58.,28.)
          :k==3?vec3(114.,88.,14.):vec3(114.,104.,7.);
    return (corner+m.xy+1.+m.z*uv)*glossDimensions.xy;
  }
  vec4 captureRay(int center,vec3 p,vec3 d){
    int cols=int(glossDimensions.z);
    vec2 start=vec2(172*(center%cols),114*(center/cols));
    vec3 eye=captureEye(center);
    vec3 shift=p-eye;
    vec2 uv=folded(d);
    // Reproject the reflected ray through a radial distance field. Keep a
    // shallow correction when the nearest obstacle is just a seat back.
    float distanceCode=textureLod(cabinGloss,glossUV(start,uv,1),0.).a;
    float depth=max(.22,exp2((distanceCode*1020.+1.5)/54.)-1.);
    vec3 lateral=shift-d*dot(shift,d);
    vec3 dir=d+lateral*(glossResponse.y/max(depth,.85*length(lateral)));
    return vec4(start,folded(dir));
  }
  float glossLevel(float r){
    return clamp(r<.2?(r-.075)*8.:(r-.2)/.14+1.,0.,3.999);
  }
  vec3 captureAt(vec4 ray,float level){
    vec2 start=ray.xy,uv=ray.zw;
    int k=int(floor(level));
    vec3 a=textureLod(cabinGloss,glossUV(start,uv,k),0.).rgb;
    vec3 b=textureLod(cabinGloss,glossUV(start,uv,k+1),0.).rgb;
    return (mix(exp2(14.*a),exp2(14.*b),fract(level))-1.)/512.;
  }
  vec4 hardwareGloss(vec3 p,vec3 d,float r,float metal){
    if(closeField.x<1.||glossOrigin.w<.001||metal<.85||r>.4)return vec4(0.);
    ivec3 cell=ivec3(clamp(floor((p-glossOrigin.xyz)*glossOrigin.w+.5),vec3(0.),glossShape.xyz-1.));
    int offset=cell.x+int(glossShape.x)*(cell.y+int(glossShape.y)*cell.z);
    int column=offset>>2,stride=int(glossDimensions.w);
    vec4 codes=texelFetch(cabinGloss,ivec2(column%stride,column/stride+int(closeField.y)),0);
    int room=int(round(255.*codes[offset&3]));
    if(room==0)return vec4(0.);
    int site=int(closeField.x)+2*(room-1);
    vec3 a=captureEye(site),b=captureEye(site+1);
    float da=length(p-a),db=length(p-b);
    float gain=1.-smoothstep(.19,.317,min(da,db));
    if(gain<=0.)return vec4(0.);
    float k=smoothstep(-.18,.18,da-db);
    float level=glossLevel(r);
    vec3 light=mix(captureAt(captureRay(site,p,d),level),captureAt(captureRay(site+1,p,d),level),k);
    return vec4(light,closeField.z*gain);
  }
  ivec3 glossPair(int offset){
    int stride=int(glossDimensions.w);
    vec4 tile=texelFetch(cabinGloss,ivec2(offset%stride,offset/stride+int(glossShape.w)+1),0);
    ivec4 code=ivec4(round(tile*255.));
    return ivec3(code.x+256*(code.z%4),code.y+256*(code.z/4),code.w);
  }
  vec3 localGloss(vec3 p,vec3 n,vec3 d,float rough,vec3 fallback,float cr,out vec3 coat){
    coat=fallback;
    if(glossOrigin.w<.001||min(rough,cr)>=.78)return fallback;
    float level=glossLevel(rough),clearLevel=glossLevel(cr);
    // Each grid entry is a pair of capture IDs and a visibility weight.
    // Reconstruct radiance at the actual surface, never interpolate IDs.
    vec3 q=clamp((p-glossOrigin.xyz)*glossOrigin.w+.5*n,vec3(0.),glossShape.xyz-1.);
    vec3 base=min(floor(q),glossShape.xyz-2.);
    vec3 f=q-base;
    vec3 strides=vec3(1.,glossShape.x,glossShape.x*glossShape.y);
    int index=int(dot(base,strides));
    // Four corners of the containing tetrahedron suffice. Break ties in
    // XYZ order so equal fractions always give distinct high and low axes.
    vec3 order=step(f.yzx,f);
    order.z=1.-step(f.z,f.x);
    vec3 hi=order*(1.-order.zxy);
    vec3 lo=(1.-order)*order.zxy;
    vec3 smoothF=smoothstep(vec3(0.),vec3(1.),f);
    vec3 h=vec3(dot(hi,smoothF),dot(1.-hi-lo,smoothF),dot(lo,smoothF));
    vec4 weights=vec4(1.-h.x,h.x-h.y,h.y-h.z,h.z);
    // The sample point is half a cell in front of the receiver. Fade out
    // neighbours as they slip behind it, e.g. across a thin cabin wall.
    float normalSum=dot(n,vec3(1.));
    vec4 height=(.5-dot(f,n))+vec4(0.,dot(hi,n),normalSum-dot(lo,n),normalSum);
    weights*=smoothstep(vec4(0.),vec4(.35),height);
    weights/=dot(weights,vec4(1.));
    int opposite=index+int(dot(strides,vec3(1.)));
    ivec3 a=glossPair(index),b=glossPair(index+int(dot(hi,strides)));
    ivec3 c=glossPair(opposite-int(dot(lo,strides))),e=glossPair(opposite);
    ivec4 first=ivec4(a.x,b.x,c.x,e.x),second=ivec4(a.y,b.y,c.y,e.y);
    vec4 v=weights*vec4(a.z,b.z,c.z,e.z)/255.,u=weights-v;
    vec3 light=vec3(0.),varnish=vec3(0.);
    // Neighbours often list the same pair in reverse. Sum each capture's
    // weights once and reuse its parallax correction for both coatings.
    for(int i=0;i<8;i++){
      int j=i&3;
      float amount=i<4?u[j]:v[j];
      if(amount<=0.)continue;
      int id=i<4?first[j]:second[j];
      vec4 ua=u*vec4(equal(first,ivec4(id))),va=v*vec4(equal(second,ivec4(id)));
      u-=ua;v-=va;
      float w=dot(ua+va,vec4(1.));
      vec4 ray=captureRay(id,p,d);
      if(rough<.78)light+=w*captureAt(ray,level);
      if(cr<.78)varnish+=w*captureAt(ray,clearLevel);
    }
    coat=mix(fallback,varnish,glossResponse.x*(1.-smoothstep(.48,.78,cr)));
    return mix(fallback,light,glossResponse.x*(1.-smoothstep(.48,.78,rough)));
  }
`

export function glossUniforms(){
  return {
    closeField:{value:new T.Vector4()},cabinGloss:{value:null},
    glossOrigin:{value:new T.Vector4(0,0,0,0)},
    glossShape:{value:new T.Vector4()},
    glossDimensions:{value:new T.Vector4()},
    glossResponse:{value:new T.Vector2(options.gloss??1,options.parallax??.72)}
  }
}
async function pixels(raw,w,h,height){
  // Read unassociated bytes from an opaque local WebP. No colour management
  // is applied to the radiance codes after decoding.
  const link=URL.createObjectURL(new Blob([raw],{type:'image/webp'}))
  const im=new Image()
  im.src=link
  try{
    await im.decode()
    if(im.naturalWidth!==w||im.naturalHeight!==h)throw new Error('Bad capture dimensions')
    const canvas=document.createElement('canvas')
    canvas.width=w;canvas.height=height
    const ctx=canvas.getContext('2d',{willReadFrequently:true})
    ctx.drawImage(im,0,0)
    const result=ctx.getImageData(0,0,w,height).data
    canvas.width=canvas.height=1
    return new Uint8Array(result.buffer)
  }finally{URL.revokeObjectURL(link)}
}
// Place two local capture tiles per washroom after the ordinary rows.
// The spatial table addresses them only near the real hardware. All the
// existing colour and depth samples stay at their original coordinates.
async function appendFittings(key,cfg,detail,bytes,h){
  const {w,n,tiles}=detail,{shape,origin,step}=cfg
  const raw=unbase64(await block('cabin-fittings-'+key))
  const size=new DataView(raw.buffer,raw.byteOffset,4).getUint32(0,true)
  const field=inflate(raw.subarray(4,size+4))
  const base=h*tiles/114
  if(field.length!==(4+58*58)*n||n%2||base+n>=1024||w!==cfg.w)throw Error('Bad hardware field')
  const rows=await pixels(raw.subarray(size+4),w,detail.h,detail.h)
  bytes.set(rows,4*w*h)
  let next=n*4
  h+=detail.h
  bytes.set(field.subarray(0,next),4*(h*w+base))
  const [nx,ny,nz]=shape
  const table=4*w*(h+1+Math.ceil(nx*ny*nz/w))
  for(let i=0;i<n;i++){
    const corner=(i%tiles)*172+114+Math.floor(i/tiles)*114*w
    for(let j=0;j<58;j++){
      let m=(corner+j*w)*4+3
      for(let k=0;k<58;k++,m+=4)bytes[m]=field[next++]
    }
    const a=4*i
    const site=[(field[a]+field[a+1]*256)/1024,(field[a+2]-128)/35,field[a+3]/22]
    const [x,y,z]=site.map((s,j)=>Math.round((s-origin[j])/step))
    const part=1+(i>>1)
    for(let k=Math.max(0,z-3);k<=Math.min(z+3,nz-1);k++){
      for(let j=Math.max(0,y-3);j<=Math.min(y+3,ny-1);j++){
        for(let l=Math.max(0,x-3);l<=Math.min(x+3,nx-1);l++){
          if((origin[2]+k*step-site[2])**2+(origin[1]+j*step-site[1])**2+
              (origin[0]+l*step-site[0])**2>.50**2)continue
          bytes[table+l+nx*(j+ny*k)]=part
        }
      }
    }
  }
  return base
}
export async function readGloss(key,meta,stage){
  const cfg=meta?.[key]
  if(!cfg||!options.gloss&&options.gloss!=null)return
  const {w,tiles,n,shape}=cfg
  const extra=options.fittings===false?null:stage.radiance.meta.fittings?.[key]
  const h=cfg.h+(extra?.h??0)
  const count=shape[0]*shape[1]*shape[2]
  const table=h+1+Math.ceil(count/w)
  const height=table+(extra?Math.ceil(count/(4*w)):0)
  if(stage.renderer.capabilities.maxTextureSize<Math.max(height,w))return
  const raw=unbase64(await block('cabin-reflect-'+key))
  const size=new DataView(raw.buffer,raw.byteOffset,4).getUint32(0,true)
  const decoding=pixels(raw.subarray(size+4),w,cfg.h,height)
  const field=inflate(raw.subarray(4,size+4))
  const bytes=await decoding
  if(field.length!==4*(n+count)+58*58*n)throw new Error('Bad gloss field')
  bytes.set(field.subarray(0,n*4),4*h*w)
  let next=n*4
  for(let i=0,m=4*w*(h+1);i<count;i++){
    bytes[m++]=field[next+i]
    bytes[m++]=field[next+i+count]
    bytes[m++]=field[next+i+count*2]
    bytes[m++]=field[next+i+count*3]
  }
  next+=4*count
  for(let i=0;i<n;i++){
    const corner=(i%tiles)*172+114+Math.floor(i/tiles)*114*w
    for(let j=0;j<58;j++){
      let m=(corner+j*w)*4+3
      for(let k=0;k<58;k++,m+=4)bytes[m]=field[next++]
    }
  }
  const first=extra?await appendFittings(key,cfg,extra,bytes,cfg.h):0
  const texture=new T.DataTexture(bytes,w,height)
  texture.magFilter=texture.minFilter=T.LinearFilter
  texture.needsUpdate=true
  return u=>{
    u.closeField.value.set(first,table,options.trimMetal??1,options.trimResolve??.5)
    u.glossOrigin.value.set(...cfg.origin,1/cfg.step)
    u.glossShape.value.set(...shape,h)
    u.glossDimensions.value.set(1/w,1/height,tiles,w)
    u.cabinGloss.value=texture
  }
}
