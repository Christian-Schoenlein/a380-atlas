import {weaveMap} from './cabin-weave.js'
import {DataTexture,RGBAFormat} from 'three'

// The scan holds the fine twill and harness in R and G. Fill the other
// two channels for cabin materials only. One set of mip levels, one
// sampler, regardless of how many seats are in view.
const detailMaps=new WeakMap()
function clothAndMaple(scan){
  if(detailMaps.has(scan))return detailMaps.get(scan)
  const {data}=scan.image
  const rgba=weaveMap(data,2)
  const map=new DataTexture(rgba,256,256,RGBAFormat)
  map.wrapS=scan.wrapS;map.wrapT=scan.wrapT
  map.magFilter=scan.magFilter;map.minFilter=scan.minFilter
  map.generateMipmaps=true
  map.needsUpdate=true
  detailMaps.set(scan,map)
  return map
}

const fabric=`
  {
    int finishID=int(vSubstrate.w+.5);
    bool seatCloth=vRelief.w<0.;
    bool cotton=finishID==126||finishID==142||finishID==151||finishID==233;
    bool leather=finishID==127||finishID==140;
    bool timber=finishID==152||finishID==204||finishID==232;

    // Sample in the original, undeformed coordinates of each cushion.
    // The upper return and the waterfall front share the same yarns.
    // Reuse the derivatives taken before the material branches.
    vec3 surface=vSubstrate.xyz;
    float pixel=max(length(du),length(dv));
    if((seatCloth||cotton||leather||finishID==139||finishID==141)&&pixel<.014){
      float reach=1.-smoothstep(.004,.014,pixel);
      vec3 scale=leather?vec3(57.,54.,82.):vec3(20.,15.,23.);
      vec4 nap=textureGrad(surfaceVolume,surface*scale,du*scale,dv*scale)-.5;
      float fleck=(leather?.5:.31)*nap.a;
      if(!leather&&pixel<.005){
        vec2 pitch=seatCloth?vec2(6.4,6.8):vec2(8.7,9.3);
        vec2 turn=vec2(.15,-.82);
        vec2 uv=surface.yz+turn*surface.x;
        vec2 dx=du.yz+turn*du.x,dy=dv.yz+turn*dv.x;
        float fibre=textureGrad(weaveScan,uv*pitch,dx*pitch*1.14,dy*pitch*1.14).b-.5;
        float width=max(length(dx*pitch),length(dy*pitch))*64.;
        fleck+=.84*fibre*(1.-smoothstep(.36,1.28,width));
      }
      float dye=(cotton?(finishID==151?.29:.48):1.)*reach*fleck;
      diffuseColor.rgb*=1.+dye;
      roughnessFactor=clamp(roughnessFactor+.1*dye,.05,1.);
    }
    if(timber&&pixel<.014){
      // Grain runs along the console, vertically on cabin partitions.
      mat3x2 grain=finishID==152?
        mat3x2(2.4,.15,1.89,.5,0.,4.7):
        mat3x2(.05,5.83,.07,5.,2.15,.12);
      float streak=textureGrad(weaveScan,grain*surface,grain*du,grain*dv).a-.5;
      float detail=streak*(1.-smoothstep(.002,.013,pixel));
      diffuseColor.rgb*=1.+detail*vec3(.55,.74,.85);
      roughnessFactor=clamp(roughnessFactor-.11*detail,.05,1.);
    }
  }
`
export function cabinFabric(shader){
  shader.uniforms.weaveScan={value:clothAndMaple(shader.uniforms.weaveScan.value)}
  shader.fragmentShader=shader.fragmentShader.replace('#include <lights_physical_fragment>',
    fabric+'\n#include <lights_physical_fragment>')
}
