// The volume contains visibility, never a camera image. Read the actual
// emitter rectangle at each point and integrate its reflected solid angle.
import * as T from 'three'
import {block} from './library.js'
import {unbase64} from './decode.js'
import {unpackAsync} from './transfer.js'
const options=window.LIGHT_TUNE||{}

export const stripsDecl=`
  uniform highp sampler3D strips;
  uniform vec4 stripsOrigin;
  uniform vec3 stripsResponse;
  uniform vec4 trimShape;
  vec3 coordinates(ivec3 cell){
    return round(texelFetch(strips,cell,0).rgb*255.)+
           256.*round(texelFetch(strips,cell+ivec3(1,0,0),0).rgb*255.);
  }
  vec3 strip(int source,int row,float coverage,vec3 p,vec3 n,mat3 ltc,vec2 closeIDs,float measured){
    if(source<1||coverage<.001)return vec3(0.);
    int id=source-1;
    ivec3 cell=ivec3((id&31)*8,id>>5,row);
    float current=stripsResponse.y>.5?round(255.*texelFetch(strips,cell,0).w):float(source);
    if(closeIDs.x==current||closeIDs.y==current)coverage*=1.-measured;
    if(coverage<.001)return vec3(0.);
    vec3 c=coordinates(cell)/1024.-vec3(0.,5.,0.)-p;
    vec3 u=(coordinates(cell+ivec3(2,0,0))-32768.)/8192.;
    vec3 v=(coordinates(cell+ivec3(4,0,0))-32768.)/8192.;
    if(dot(c,cross(u,v))<=0.||dot(n,c)<-abs(dot(n,u))-abs(dot(n,v)))return vec3(0.);
    vec3 rgb=texelFetch(strips,cell+ivec3(6+int(stripsResponse.y),0,0),0).rgb;
    vec3 emission=(exp2(rgb*16.)-1.)/64.;
    c=ltc*c;u=ltc*u;v=ltc*v;
    vec3 a=normalize(c+u-v),b=normalize(c-u-v),d=normalize(c-u+v),e=normalize(c+u+v);
    vec3 omega=LTC_EdgeVectorFormFactor(a,b)+LTC_EdgeVectorFormFactor(b,d)+
               LTC_EdgeVectorFormFactor(d,e)+LTC_EdgeVectorFormFactor(e,a);
    return emission*(coverage*LTC_ClippedSphereFormFactor(omega));
  }
  vec3 linearEmitter(int source,int row,float coverage,vec3 p,vec3 n,mat3 ltc){
    if(source<1||coverage<.001)return vec3(0.);
    int id=source-1;
    ivec3 cell=ivec3((id&31)*8,8+(id>>5),row);
    vec3 c=coordinates(cell)/1024.-vec3(0.,5.,0.)-p;
    vec3 u=(coordinates(cell+ivec3(2,0,0))-32768.)/8192.;
    vec3 axis=cross(c,u);
    float axial=length(axis);
    if(axial<.000002)return vec3(0.);
    vec3 radial=axis/axial;
    vec3 v=(coordinates(cell+ivec3(4,0,0))-32768.)/8192.;
    float depth=texelFetch(strips,cell,0).w*(255./2048.);
    float size=abs(dot(v,radial))+depth*abs(dot(normalize(cross(u,v)),radial));
    v=radial*size;
    if(dot(n,c)<-abs(dot(n,u))-abs(dot(n,v)))return vec3(0.);
    vec3 offset=c-u*clamp(dot(c,u)/dot(u,u),-1.,1.);
    float dist=length(offset);
    coverage*=smoothstep(.007,.032,dist)*(1.-smoothstep(.53*trimShape.w,trimShape.w,dist));
    if(coverage<.001)return vec3(0.);
    vec3 value=texelFetch(strips,cell+ivec3(6+int(stripsResponse.y),0,0),0).rgb;
    vec3 emission=(exp2(value*16.)-1.)/64.;
    c=ltc*c;u=ltc*u;v=ltc*v;
    vec3 a=normalize(c+u-v),b=normalize(c-u-v),d=normalize(c-u+v),e=normalize(c+u+v);
    vec3 omega=LTC_EdgeVectorFormFactor(a,b)+LTC_EdgeVectorFormFactor(b,d)+
               LTC_EdgeVectorFormFactor(d,e)+LTC_EdgeVectorFormFactor(e,a);
    return emission*(coverage*LTC_ClippedSphereFormFactor(omega));
  }
  vec3 localStrips(vec3 p,vec3 n,vec3 eye,float r,vec3 color,vec4 nearLamps,float measured){
    if(stripsOrigin.w<=0.||stripsResponse.x<=0.)return vec3(0.);
    ivec3 size=textureSize(strips,0);
    int slices=int(trimShape.x);
    vec3 pt=(p+stripsResponse.z*n-stripsOrigin.xyz)*stripsOrigin.w;
    vec3 last=vec3(size.xy,slices)-1.;
    if(any(lessThan(pt,vec3(-.5)))||any(greaterThan(pt,last+.5)))return vec3(0.);
    pt=clamp(pt,vec3(0.),last);
    ivec4 ids=ivec4(round(255.*texelFetch(strips,ivec3(pt+.5),0)));
    vec4 coverage=texture(strips,(pt+vec3(.5,.5,.5+float(slices)))/vec3(size));
    coverage*=coverage;
    // The finer surface solve supplied two directly measured lamp terms.
    // Replace those taps only, keeping the other visible lights at any range.
    coverage*=1.-measured*.08;
    vec3 fill=vec3(0.);
    ivec3 profile=ivec3(0);
    if(trimShape.y>.0&&r<.79){
      // Coverage and emitter identity use separate fields so the glow
      // fades into the shadow without ever blending fixture numbers.
      vec3 uvw=(pt+vec3(.5,.5,.5+3.*float(slices)))/vec3(size);
      fill=texture(strips,uvw).rgb;
      fill*=fill*trimShape.y*(1.-smoothstep(trimShape.z,.79,r));
      ivec4 label=ivec4(round(255.*texelFetch(strips,ivec3(pt+.5)+ivec3(0,0,slices*2),0)));
      profile=label.xyz+256*((ivec3(label.w)>>ivec3(0,2,4))&3);
    }
    if(max(max(max(fill.r,fill.g),fill.b),max(max(coverage.x,coverage.y),max(coverage.z,coverage.w)))<.001)return vec3(0.);
    vec2 uv=LTC_Uv(n,eye,max(.085,r));
    vec4 a=texture2D(ltcCabinA,uv);
    vec2 b=texture2D(ltcCabinB,uv).xy;
    mat3 M=mat3(vec3(a.x,0,a.y),vec3(0,1,0),vec3(a.z,0,a.w));
    vec3 axis=eye-n*dot(n,eye);
    if(dot(axis,axis)<1.e-8)axis=cross(n,abs(n.x)<.8?vec3(1.,0.,0.):vec3(0.,1.,0.));
    axis=normalize(axis);
    mat3 ltc=M*transposeMat3(mat3(axis,-cross(n,axis),n));
    // The aft stair and the upper aisle share the blue channel. At the
    // nickel lip of the upper deck, switching between the two rectangles
    // at a nearest-cell boundary cut square bites out of their reflection.
    // In this overlap, including its one-cell rim, the two occupied codes
    // are a binary mask. Filter that mask, never an index into the lamp
    // table. Both highlights then follow the camera independently.
    const int aisle=90,well=140;
    float overlap=0.;
    if(coverage.b>.001&&(ids.b==aisle||ids.b==well)&&stripsOrigin.z<3.&&
        p.x>55.01&&p.x<57.18&&p.y> -2.&&p.y<.54&&p.z>7.5&&p.z<8.66){
      float code=255.*textureLod(strips,(pt+.5)/vec3(size),0.).b;
      float share=clamp((code-float(aisle))/float(well-aisle),0.,1.);
      float join=smoothstep(55.01,55.27,p.x)*(1.-smoothstep(.14,.54,p.y));
      overlap=coverage.b*join*(ids.b==well?1.-share:share);
      coverage.b-=overlap;
    }
    vec3 sum=vec3(0.);
    for(int i=0;i<4;i++)sum+=strip(ids[i],size.z-1,coverage[i],p,n,ltc,nearLamps.xz,measured);
    if(overlap>.001)sum+=strip(aisle+well-ids.b,size.z-1,overlap,p,n,ltc,nearLamps.xz,measured);
    vec3 bright=vec3(0.);
    for(int i=0;i<3;i++)bright+=linearEmitter(profile[i],size.z-1,fill[i],p,n,ltc);
    return min(sum+bright,vec3(64.))*(color*b.x+(1.-color)*b.y)*stripsResponse.x;
  }
`

export function stripUniforms(){
  return {
    strips:{value:null},
    trimShape:{value:new T.Vector4()},
    stripsOrigin:{value:new T.Vector4(0,0,0,0)},
    stripsResponse:{value:new T.Vector3(options.strips??1,0,options.stripBias??.075)}
  }
}
export async function readStrips(key,meta,stage){
  const part=key==='19'?'boarding':['46','47','bed24','bed25'].includes(key)?'beds':'cabin'
  const f=meta?.[part]
  if(!f||options.strips===0)return
  const [x,y,z]=f.size
  const depth=(f.diffusers?4:2)*z+1
  if(stage.renderer.getContext().getParameter(stage.renderer.getContext().MAX_3D_TEXTURE_SIZE)<Math.max(x,y,depth))return
  const buf=await unpackAsync(unbase64(await block('cabin-strips-'+part)))
  if(buf.length!==4*depth*x*y)throw Error('Missing cabin lighting data')
  return u=>{
    const t=new T.Data3DTexture(buf,x,y,depth)
    u.trimShape.value.set(z,f.diffusers?options.trimFlux??1:0,options.trimBlur??.39,options.trimDistance??2.12)
    t.magFilter=t.minFilter=T.LinearFilter
    t.needsUpdate=true
    u.strips.value=t
    u.stripsOrigin.value.set(...f.origin,1/f.step)
    u.stripsResponse.value.y=key==='27'||key==='47'?1:0
  }
}
