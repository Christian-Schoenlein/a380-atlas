import {unpackAsync} from './transfer.js'
import * as T from 'three'
import { block } from './library.js'
import { unbase64 } from './decode.js'

// Aircraft-space (Z-up metres) diffuse irradiance divided by pi. Includes
// HDR sky, exterior AREA emitters, apron and airframe diffuse interreflection.
// Direct solar/lunar light, spot lamps, BRDF and exposure belong to the viewer.
const declarations=`
uniform highp sampler3D exteriorVolume;
uniform vec4 exteriorStart, exteriorBounds;
uniform vec4 exteriorRange[5];
vec3 exteriorBounce(vec3 p, vec3 n, vec3 fallbackIrradianceOverPi) {
  if(exteriorBounds.w<.5)return fallbackIrradianceOverPi;
  vec3 q=(p-exteriorStart.xyz)*exteriorStart.w+n*.98;
  q.z=max(q.z,-exteriorStart.z*exteriorStart.w);
  vec3 cell=floor(q*.25);
  if(any(lessThan(cell,vec3(0.)))||any(greaterThanEqual(cell,exteriorBounds.xyz)))return fallbackIrradianceOverPi;
  vec4 tile=texelFetch(exteriorVolume,ivec3(cell),0);
  if(tile.a<.5)return fallbackIrradianceOverPi;
  vec3 size=vec3(textureSize(exteriorVolume,0));
  vec3 at=round(tile.xyz*255.)*vec3(5.,5.,25.)+vec3(0.,0.,exteriorBounds.z)+q-cell*4.+.5;
  vec4 m=texture(exteriorVolume,at/size)*exteriorRange[0];
  vec4 x=texture(exteriorVolume,(at+vec3(0.,0., 5.))/size);
  vec4 y=texture(exteriorVolume,(at+vec3(0.,0.,10.))/size);
  vec4 z=texture(exteriorVolume,(at+vec3(0.,0.,15.))/size);
  vec4 a=texture(exteriorVolume,(at+vec3(0.,0.,20.))/size);
  x=(x*255.-128.)*(exteriorRange[1]/127.);
  y=(y*255.-128.)*(exteriorRange[2]/127.);
  z=(z*255.-128.)*(exteriorRange[3]/127.);
  a.xy=(a.xy*255.-128.)*(exteriorRange[4].xy/127.);
  float l2=dot(vec3(x.a,y.a,z.a),n.xyz*n.yzx)+dot(a.xy,vec2(n.x*n.x-n.y*n.y,3.*n.z*n.z-1.));
  vec3 colour=m.rgb/max(dot(m.rgb,vec3(.2126,.7152,.0722)),.00001);
  vec3 e=(m.rgb+n.x*x.rgb+n.y*y.rgb+n.z*z.rgb+colour*l2)/max(.05,a.w);
  // A low order SH expansion can undershoot in deep cavities. Preserve a
  // small fraction of the open-field lighting for unresolved secondary paths.
  e=max(.065*fallbackIrradianceOverPi,e);
  return mix(fallbackIrradianceOverPi,e,smoothstep(.0,.04,a.w));
}
`

function decode(raw){
  const header=new Float32Array(raw.buffer,raw.byteOffset,32)
  const [w,h,d,bz]=header
  const n=w*h*d
  if(![w,h,d].every(x=>Number.isInteger(x)&&x>0&&x<=256)||bz!==header[10]||raw.length!==128+n*4)
    throw new Error('Invalid exterior lighting volume')
  const rgba=new Uint8Array(n*4)
  for(let i=0;i<n;i++){
    rgba[4*i]=raw[128+i]
    rgba[4*i+1]=raw[128+i+n]
    rgba[4*i+2]=raw[128+i+2*n]
    rgba[4*i+3]=raw[128+i+3*n]
  }
  const texture=new T.Data3DTexture(rgba,w,h,d)
  texture.magFilter=texture.minFilter=T.LinearFilter
  texture.needsUpdate=true
  return {texture,start:new T.Vector4(...header.slice(4,7),1/header[7]),
    bounds:new T.Vector4(...header.slice(8,11),1),range:header.slice(12)}
}

export class ExteriorBounce {
  constructor(){
    this.uniforms={
      exteriorVolume:{value:null},
      exteriorStart:{value:new T.Vector4()},
      exteriorBounds:{value:new T.Vector4(0,0,0,0)},
      exteriorRange:{value:new Float32Array(20)}
    }
    this.key=null
    this.task=Promise.resolve()
  }
  install(shader){
    Object.assign(shader.uniforms,this.uniforms)
    shader.fragmentShader=declarations+shader.fragmentShader
  }
  set(key){
    if(!['01','19','22','24','25','27'].includes(key))key=null
    if(key===this.key)return this.task
    this.key=key
    const u=this.uniforms
    u.exteriorBounds.value.w=0
    u.exteriorVolume.value?.dispose()
    u.exteriorVolume.value=null
    if(!key)return this.task=Promise.resolve()
    const task=block('bounce-'+key).then(encoded=>unpackAsync(unbase64(encoded))).then(raw=>{
      if(this.task!==task)return
      const {texture,start,bounds,range}=decode(raw)
      u.exteriorStart.value.copy(start)
      u.exteriorBounds.value.copy(bounds)
      u.exteriorRange.value.set(range)
      u.exteriorVolume.value=texture
    }).catch(error=>{
      if(this.task!==task)return
      this.key=null
      this.task=Promise.resolve()
      throw error
    })
    return this.task=task
  }
}
