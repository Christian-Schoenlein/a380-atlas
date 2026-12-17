// The rough glossy lobe under the aircraft sees a different portion of the
// airframe, clouds and lamps in every direction. Decode a low-rank angular
// field from aircraft space. The surface markings and sunlight stay live.
import * as T from 'three'
import {unpackAsync} from './transfer.js'
import {unbase64} from './decode.js'
import {block} from './library.js'

const options=window.LIGHT_TUNE||{}

export function slabBindings(){
  return {
    slabBasis:{value:null},slabSite:{value:null},slabFinish:{value:null},
    slabFit:{value:new T.Vector4(0,options.slabGloss??1,options.slabPigment??1,options.slabSlope??.32)}
  }
}
function tile(data,width,height,layers,bytes=false){
  const t=new T.DataArrayTexture(data,width,height,layers)
  t.format=T.RGBAFormat
  t.type=bytes?T.UnsignedByteType:T.HalfFloatType
  t.minFilter=t.magFilter=T.LinearFilter
  t.needsUpdate=true
  return t
}
export async function paving(meta,suffix){
  if(!meta||options.slab===false)return null
  const {side,azimuths:az,levels=4}=meta
  const raw=await unpackAsync(unbase64(await block('apron-gloss'+suffix)),0,'pavement',[side,az,levels])
  let start=raw.byteOffset
  const [dimension,columns]=new Uint32Array(raw.buffer,start,2)
  if(dimension!==side||columns!==az)throw Error('Incorrect apron sampling grid')
  start+=8
  const read=(w,h,d)=>{
    const span=w*h*d*4
    const values=new Uint16Array(raw.buffer,start,span)
    start+=values.byteLength
    return tile(values,w,h,d)
  }
  const finish=read(80,5,2)
  const basis=read(az,levels,9)
  basis.wrapS=T.RepeatWrapping
  const sites=tile(new Uint8Array(raw.buffer,start,side*side*12),side,side,3,true)
  sites.generateMipmaps=true
  sites.minFilter=T.LinearMipmapLinearFilter
  return {apply(maps){
    maps.slabFinish.value=finish
    maps.slabSite.value=sites
    maps.slabBasis.value=basis
    maps.slabFit.value.x=1/az
  },dispose(){
    finish.dispose();sites.dispose();basis.dispose()
  }}
}

export const slabLight=`
  uniform highp sampler2DArray slabBasis,slabSite,slabFinish;
  uniform vec4 slabFit;
  vec3 slabGloss(vec2 uv,vec2 angle){
    vec4 x=texture(slabSite,vec3(uv,0.));
    vec4 y=texture(slabSite,vec3(uv,1.));
    vec4 z=texture(slabSite,vec3(uv,2.));
    vec3 gain;
    for(int k=0;k<3;k++){
      float layer=float(3*k);
      gain[k]=dot(x,texture(slabBasis,vec3(angle,layer)))+
              dot(y,texture(slabBasis,vec3(angle,layer+1.)))+
              dot(z,texture(slabBasis,vec3(angle,layer+2.)));
    }
    gain=max(gain,vec3(0.));
    return gain*gain;
  }
`

export const slabResponse=`
  if(slabFit.x>0.){
    vec2 uv=vec2((ground.x-36.)/96.,asinh(ground.y/9.)/(2.*asinh(48./9.)))+.5;
    float margin=max(abs(uv.x-.5),abs(uv.y-.5));
    float reach=1.-smoothstep(.42,.495,margin);
    vec3 eye=isOrthographic?vec3(viewMatrix[0][2],viewMatrix[1][2],viewMatrix[2][2]):
             normalize(cameraPosition-vec3(ground,0.));
    float nv=saturate(mix(eye.z,dot(geometryNormal,geometryViewDir),slabFit.w));
    float az=dot(eye.xy,eye.xy)>1.e-10?atan(eye.y,eye.x)/6.28318530718:0.;
    float level=nv<.11111111?saturate((nv-.0125)/(.11111111-.0125)):sqrt(nv)*3.;
    float levels=float(textureSize(slabBasis,0).y);
    if(levels>4.5&&nv>.44444444){
      level=nv<.81915204?2.+(nv-.44444444)/(.81915204-.44444444):
                        4.-acos(min(nv,1.))/.61086524;
    }
    vec2 coord=vec2(az+.5*slabFit.x,(level+.5)/levels);
    vec3 incoming=slabGloss(uv,coord);
    float idx=roughnessFactor<.62?1.:roughnessFactor<.655?2.:roughnessFactor>.70?4.:0.;
    vec2 along=vec2(nv,(idx+.5)/5.);
    vec4 response=texture(slabFinish,vec3(along,0.));
    float end=texture(slabFinish,vec3(along,1.)).x;
    vec3 pigment=diffuseColor.rgb;
    vec3 gloss=mix(vec3(response.x),vec3(response.z),pigment)
              +pigment*(1.-pigment)*(4.*response.y-2.*(response.x+response.z));
    vec3 body=mix(vec3(response.w),vec3(end),pigment);
    reflectedLight.indirectSpecular=mix(reflectedLight.indirectSpecular,gloss*incoming,reach*slabFit.y);
    reflectedLight.indirectDiffuse=mix(reflectedLight.indirectDiffuse,body*light,reach*slabFit.z);
  }
`
