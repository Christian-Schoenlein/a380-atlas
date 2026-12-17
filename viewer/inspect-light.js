// Per-surface refinement of the directional field. Positions, radiance,
// source coverage and angular moments all refer to the unposed assembly.
import * as T from 'three'
import {unpackAsync} from './transfer.js'
import {block} from './library.js'
import {casingField,applyCasing,emptyIndex} from './casing.js'
import {scatterMap} from './scatter.js'
import {unbase64} from './decode.js'

const none=new T.Vector4(0,0,0,0)

export async function inspectField(stage,key,meta,sky=false){
  const limit=stage.renderer.capabilities.maxTextureSize
  const w=Math.min(limit,4096)
  const {grid,origin,rate,n,sources}=meta
  if(!sources)return null
  const [x,y,z]=grid
  const columns=y*z+z*x+x*y
  const rows=Math.ceil((columns+Math.ceil((18+2*sources)/8)*n)/w)
  if(rows>limit)return null
  const [pixels,casing,scatter]=await Promise.all([
    block('exhibit-detail-'+key).then(encoded=>unpackAsync(unbase64(encoded),0,'study',[columns,n,w,sources,meta.countBytes||1])),
    sky?casingField(stage,key,meta):null,
    sky?scatterMap(stage,key):null
  ])
  const texture=new T.DataTexture(pixels,w,rows,T.RGBAIntegerFormat,T.UnsignedShortType)
  texture.internalFormat='RGBA16UI'
  texture.magFilter=texture.minFilter=T.NearestFilter
  texture.needsUpdate=true
  return {texture,casing,scatter,start:new T.Vector4(...origin,rate),grid:new T.Vector4(...grid,n),dispose(){texture.dispose();casing?.dispose();scatter?.dispose()}}
}

// The static inspections and the moving landing gear use the same
// projection grid and test against the same tangent plane.
export const surfaceGrid=`
  uniform highp usampler2D studyMap;
  uniform vec4 studyOrigin;
  uniform ivec4 studyGrid;
  uvec4 studyRow(int idx){
    int w=textureSize(studyMap,0).x;
    return texelFetch(studyMap,ivec2(idx%w,idx/w),0);
  }
  vec4 studyBytes(uvec2 pair){
    return vec4(pair.x&255u,pair.x>>8u,pair.y&255u,pair.y>>8u);
  }
  vec4 studyFlux(uvec2 pair){
    vec4 code=studyBytes(pair);
    return vec4((exp2(code.rgb*(15./255.))-1.)/2048.,code.a/255.);
  }
`
export const surfaceTaps=`
    vec3 pos=(p-studyOrigin.xyz)*studyOrigin.w;
    vec3 n=face;
    vec3 ab=abs(face);
    ivec3 size=studyGrid.xyz;
    int col=size.y*size.z+size.z*size.x;
    if(ab.x>max(ab.y,ab.z)){
      pos=pos.yzx;n=face.yzx;size=size.yzx;col=0;
    }else if(ab.y>ab.z){
      col=size.y*size.z;
      pos=pos.zxy;n=face.zxy;size=size.zxy;
    }
    ivec2 ij=ivec2(floor(pos.xy-.5));
    if(any(lessThan(ij,ivec2(0)))||any(greaterThanEqual(ij,size.xy-1)))return result;
    vec2 frac=fract(pos.xy-.5);
    col+=ij.x+size.x*ij.y;
    float factor=float(size.z)/65535.;
    for(int k=0;k<4;k++){
      ivec2 stepIJ=ivec2(k&1,k>>1);
      vec2 off=vec2(stepIJ)-frac;
      vec2 blend=1.-abs(off);
      float weight=blend.x*blend.y;
      if(weight<.0005)continue;
      uvec4 row=studyRow(col+stepIJ.x+stepIJ.y*size.x);
      int count=int(n.z<0.?row.z:row.w);
      if(count==0)continue;
      int begin=int(row.x+(row.y<<16u))+(n.z<0.?0:int(row.z));
      int end=begin+count;
      float target=(pos.z-dot(n.xy,off)/n.z)/factor;
      int lo=begin,hi=end;
      for(int j=0;j<16;j++){
        if(lo>=hi)break;
        int mid=(lo+hi)>>1;
        if(float(studyRow(mid).x)<target)lo=mid+1;
        else hi=mid;
      }
      int index=min(lo,end-1);
      uvec4 hit=studyRow(index);
      if(lo>begin&&lo<end){
        uvec4 alt=studyRow(lo-1);
        if(target-float(alt.x)<float(hit.x)-target){hit=alt;index=lo-1;}
      }
      vec2 xy=(vec2(hit.y&255u,hit.y>>8u)-128.)/147.;
      vec3 normalHit=vec3(xy,sign(n.z)*sqrt(max(0.,1.-dot(xy,xy))));
      vec3 delta=vec3(off,float(hit.x)*factor-pos.z);
      weight*=smoothstep(.655,.945,dot(n,normalHit))*(1.-smoothstep(.074,.455,abs(dot(normalHit,delta))));
      if(weight<.0005)continue;
`

export const detailShader=surfaceGrid+`
  uniform vec4 studyControls,studyResponse,studyGloss;
  struct Detail {
    vec4 irradiance;
    vec4 incoming;
    vec4 moments;
    vec4 boxes[6];
    float escape;
    float reach;
  };
  vec4 sectors(uint mask){
    return vec4(mask&15u,(mask>>4u)&15u,(mask>>8u)&15u,mask>>12u);
  }
  Detail readStudy(vec3 p,vec3 face){
    Detail result;
    result.irradiance=result.incoming=result.moments=vec4(0.);
    result.escape=result.reach=0.;
    for(int i=0;i<6;i++)result.boxes[i]=vec4(0.);
    ${surfaceTaps}
      uvec4 moments=studyRow(index+studyGrid.w);
      uvec4 boxes=studyRow(index+2*studyGrid.w);
      result.irradiance+=studyFlux(hit.zw)*weight;
      result.incoming+=studyFlux(moments.xy)*weight;
      result.moments+=studyBytes(moments.zw)*weight;
      result.escape+=float(boxes.x&255u)*weight;
      result.boxes[0]+=sectors(boxes.y)*weight;
      result.boxes[1]+=sectors(boxes.z)*weight;
      result.boxes[2]+=sectors(boxes.w)*weight;
      #if NUM_RECT_AREA_LIGHTS > 3 || defined(BAY_FINE)
      #ifdef BAY_FINE
      if(bayLimit.y>3.){
      #endif
        uvec4 more=studyRow(index+3*studyGrid.w);
        result.boxes[3]+=sectors(more.x)*weight;
        result.boxes[4]+=sectors(more.y)*weight;
        result.boxes[5]+=sectors(more.z)*weight;
      #ifdef BAY_FINE
      }
      #endif
      #endif
      result.reach+=weight;
    }
    float inv=1./max(.0001,result.reach);
    result.irradiance*=inv;
    result.incoming*=inv;
    result.incoming.w=(result.incoming.w*255.-128.)/55.;
    result.moments=(result.moments*inv-128.)/55.;
    result.escape*=inv/255.;
    for(int i=0;i<6;i++)result.boxes[i]*=inv/15.;
    result.reach=smoothstep(.02,.84,result.reach)*studyControls.x;
    return result;
  }
  vec3 localLobe(Detail s,vec3 n,vec3 wi,float r){
    vec3 t=normalize(cross(n,abs(n.z)<.87?vec3(0,0,1):vec3(0,1,0)));
    vec2 p=vec2(dot(t,wi),dot(cross(n,t),wi));
    vec2 second=vec2(sqrt(12.)*(dot(p,p)-.5),sqrt(6.)*(p.x*p.x-p.y*p.y));
    float l1=dot(2.*p,s.moments.xy);
    float l2=dot(second,s.moments.zw)+2.*sqrt(6.)*p.x*p.y*s.incoming.w;
    float spread=1.-smoothstep(.075,.895,r);
    return s.incoming.rgb*clamp(1.+studyControls.w*spread*(l1+l2*spread),.055,5.);
  }
`

export function studyBindings(exhibit){
  return {
    studyMap:{get value(){return exhibit.detail?.texture??emptyIndex}},
    studyOrigin:{get value(){return exhibit.detail?.start??none}},
    studyGrid:{get value(){return exhibit.detail?.grid??none}}
  }
}

export function installStudy(shader,exhibit,sky=false){
  const t=window.LIGHT_TUNE||{}
  Object.assign(shader.uniforms,{
    ...studyBindings(exhibit),
    studyGloss:{value:new T.Vector4(t.inspectScale??.84,t.inspectFloor??.83,t.inspectEdge??1,t.inspectDirect??1)},
    studyControls:{value:new T.Vector4(t.inspect??1,t.inspectDiffuse??1,t.inspectGloss??.5,t.inspectAngular??.48)},
    studyResponse:{value:new T.Vector4(t.inspectLamp??1,t.inspectEta??1.19,t.inspectSky??.75,t.inspectMicro??.21)}
  })
  shader.fragmentShader=detailShader+shader.fragmentShader
    .replace('#include <lights_physical_pars_fragment>','#include <lights_physical_pars_fragment>\n'+lobe)
    .replace('#include <lights_physical_fragment>',`
      #include <lights_physical_fragment>
      material.roughness=clamp(material.roughness-geometryRoughness*(1.-studyGloss.z),.0525,1.);`)
    .replace('Exhibit exhibit=exhibitRead',`
      vec3 studyFace=normalize(cross(dFdx(vSurface),dFdy(vSurface)));
      Detail detail=readStudy(vSurface,studyFace);
      mat3 studyMatrix=studyTransform(normal,isOrthographic?vec3(0.,0.,1.):normalize(vViewPosition),material.roughness);
      Exhibit exhibit=exhibitRead`)
    .replace('exhibit.sixth.w,exhibit.weight*exhibitResponse.w',
      'mix(exhibit.sixth.w,detail.irradiance.w,detail.reach),exhibit.weight*exhibitResponse.w')
    .replace('pow(clamp(exhibitLamp(exhibit,UNROLLED_LOOP_INDEX),0.,1.),exhibitResponse.z),exhibit.weight',
      `mix(pow(clamp(exhibitLamp(exhibit,UNROLLED_LOOP_INDEX),0.,1.),exhibitResponse.z),
          pow(clamp(studyCoverage(detail.boxes[UNROLLED_LOOP_INDEX],rectAreaLight,geometryPosition,studyMatrix),0.,1.),studyResponse.y),detail.reach*studyResponse.x),exhibit.weight`)
    .replace('if(exhibitMode==37.&&metalnessFactor',`
      if(detail.reach>0.){
        float measured=detail.reach*studyControls.y;
        reflectedLight.directDiffuse*=1.-measured;
        reflectedLight.indirectDiffuse=mix(reflectedLight.indirectDiffuse,
            detail.irradiance.rgb*material.diffuseColor,measured);
        vec3 local=localLobe(detail,studyFace,wi,r)*brdf;
        float escape=fresh*smoothstep(.04,.91,detail.escape);
        vec3 incoming=mix(local*studyGloss.x,ambientReflection,studyResponse.z*escape);
        incoming*=mix(1.,specularAccess,studyResponse.w);
        incoming*=mix(studyGloss.y,1.,detail.escape);
        reflectedLight.directSpecular*=mix(1.,studyGloss.w,detail.reach);
        reflectedLight.indirectSpecular=mix(reflectedLight.indirectSpecular,incoming,detail.reach*studyControls.z);
      }
      if(exhibitMode==37.&&metalnessFactor`)
  if(sky)applyCasing(shader,exhibit)
}

// For every finite softbox, integrate its four independently shadowed
// portions against the GGX lobe from the current eye. Fine pipes often
// occlude a highlight while leaving the rest of the source unobstructed.
export const lobe=`
  mat3 studyTransform(vec3 n,vec3 eye,float r){
    vec2 uv=LTC_Uv(n,eye,r);
    vec4 shape=texture2D(ltc_1,uv);
    vec3 t=eye-n*dot(n,eye);
    if(dot(t,t)<1.e-10)t=cross(n,abs(n.z)<.87?vec3(0,0,1):vec3(0,1,0));
    t=normalize(t);
    mat3 fit=mat3(vec3(shape.x,0.,shape.y),vec3(0.,1.,0.),vec3(shape.z,0.,shape.w));
    return fit*transpose(mat3(t,-cross(n,t),n));
  }
  float studyCoverage(vec4 visibility,RectAreaLight box,vec3 p,mat3 transform){
    float mean=dot(visibility,vec4(.25));
    if(mean<=.0001||mean>=.9999)return mean;
    vec3 c=box.position-p,u=box.halfWidth,v=box.halfHeight;
    float ratio=dot(u,u)/dot(v,v);
    vec2 tiles=ratio>4.84?vec2(4,1):(ratio<1./4.84?vec2(1,4):vec2(2));
    vec3 d=transform*c;
    u=transform*u/tiles.x;v=transform*v/tiles.y;
    vec4 energy;
    for(int i=0;i<4;i++){
      vec2 ij=vec2(mod(float(i),tiles.x),floor(float(i)/tiles.x));
      vec2 stepUV=2.*ij+1.-tiles;
      vec3 centre=d+stepUV.x*u+stepUV.y*v;
      vec3 a=normalize(centre+u-v),b=normalize(centre-u-v);
      vec3 e=normalize(centre-u+v),f=normalize(centre+u+v);
      vec3 solid=LTC_EdgeVectorFormFactor(a,b)+LTC_EdgeVectorFormFactor(b,e)+
        LTC_EdgeVectorFormFactor(e,f)+LTC_EdgeVectorFormFactor(f,a);
      energy[i]=LTC_ClippedSphereFormFactor(solid);
    }
    float total=dot(energy,vec4(1.));
    return total<.000001?mean:dot(visibility,energy)/total;
  }
`
