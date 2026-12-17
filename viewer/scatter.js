// Coarse irradiance and source visibility where a tiny bevel or pin falls
// through the projected surface samples. Two sparse address levels keep the
// empty space around the airframe out of video memory.
import * as T from 'three'
import {unpackAsync} from './transfer.js'
import {block} from './library.js'
import {unbase64} from './decode.js'

export async function scatterMap(stage,key){
  const cfg=stage.radiance.meta.scatter?.[key]
  const limit=stage.renderer.capabilities.maxTextureSize
  if(!cfg||window.LIGHT_TUNE?.scatter===false||cfg.length>limit*limit)return null
  const w=Math.min(4096,limit),h=Math.ceil(cfg.length/w)
  const data=await unpackAsync(unbase64(await block('exhibit-scatter-'+key)))
  if(data.length!==4*cfg.length)throw Error('Missing secondary illumination')
  const rgba=new Uint8Array(4*w*h)
  rgba.set(data)
  const map=new T.DataTexture(rgba,w,h)
  map.magFilter=map.minFilter=T.NearestFilter
  map.needsUpdate=true
  return {map,origin:new T.Vector4(...cfg.origin,1/cfg.step),grid:new T.Vector3(...cfg.shape),dispose(){map.dispose()}}
}

const field=`
  uniform highp sampler2D broadMap;
  uniform vec4 broadOrigin;
  uniform ivec3 broadGrid;
  vec4 broadFetch(int index){
    int w=textureSize(broadMap,0).x;
    return texelFetch(broadMap,ivec2(index%w,index/w),0);
  }
  int broadIndex(int offset){
    ivec3 bytes=ivec3(broadFetch(offset).rgb*255.+.5);
    return bytes.x+bytes.y*256+bytes.z*65536;
  }
  bool broadLight(vec3 p,vec3 n,out vec4 radiance,out vec4 access){
    vec3 address=(p-broadOrigin.xyz)*broadOrigin.w;
    ivec3 base=ivec3(floor(address));
    vec3 fraction=fract(address);
    if(any(lessThan(base,ivec3(0)))||any(greaterThanEqual(base+1,broadGrid*4)))return false;
    ivec3 which=ivec3(1,3,5)+ivec3(step(n,vec3(0.)));
    vec3 portion=n*n;
    radiance=vec4(0.);
    access=vec4(0.);
    float weight=0.;
    for(int k=0;k<8;k++){
      ivec3 shift=ivec3(k&1,(k>>1)&1,k>>2);
      ivec3 tile=base+shift,b=tile/4;
      int page=broadIndex(b.x+broadGrid.x*(b.y+broadGrid.y*b.z));
      if(page==0)continue;
      ivec3 cell=tile-4*b;
      int index=broadIndex(page+cell.x+4*cell.y+16*cell.z);
      if(index==0)continue;
      vec3 a=1.-abs(fraction-vec3(shift));
      float w=a.x*a.y*a.z;
      access+=broadFetch(index)*w;
      vec4 intensity=broadFetch(index+which.x)*portion.x+broadFetch(index+which.y)*portion.y+
                     broadFetch(index+which.z)*portion.z;
      radiance+=w*intensity;
      weight+=w;
    }
    if(weight<.002)return false;
    radiance=(exp2(15.*radiance/weight)-1.)/2048.;
    access/=weight;
    return true;
  }
`

const missingOrigin=new T.Vector4(),missingGrid=new T.Vector3()
export function applyScatter(shader,work){
  Object.assign(shader.uniforms,{
    broadMap:{get value(){return work.detail?.scatter?.map??null}},
    broadOrigin:{get value(){return work.detail?.scatter?.origin??missingOrigin}},
    broadGrid:{get value(){return work.detail?.scatter?.grid??missingGrid}}
  })
  shader.fragmentShader=field+shader.fragmentShader
    .replace('mat3 panelFrame=studyTransform',`
      float exactCoverage=panelSample.reach;
      if(exactCoverage<1.){
        vec4 density,open;
        if(broadLight(vSurface,panelFace,density,open)){
          vec3 tone=density.rgb/max(.001,dot(density.rgb,vec3(.2126,.7152,.0722)));
          vec3 low=density.w*mix(vec3(1.),tone,.65);
          panelSample.irradiance=mix(vec4(density.rgb,open.x),panelSample.irradiance,exactCoverage);
          panelSample.incoming.rgb=mix(low,panelSample.incoming.rgb,exactCoverage);
          panelSample.boxes[0]=mix(vec4(open.y),panelSample.boxes[0],exactCoverage);
          panelSample.boxes[1]=mix(vec4(open.z),panelSample.boxes[1],exactCoverage);
          panelSample.boxes[2]=mix(vec4(open.w),panelSample.boxes[2],exactCoverage);
          panelSample.reach=1.;
        }
      }
      mat3 panelFrame=studyTransform`)
    .replace('float measured=platformFit.w*amount;',`
      resolved=mix(broad,resolved,exactCoverage);
      float measured=mix(1.,platformFit.w,exactCoverage)*amount;`)
}
