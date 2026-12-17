// Hemi-octahedral visibility of the studio panorama. Only cells with a
// partially occluded sky carry masks, in the same order as the irradiance grid.
import * as T from 'three'
import {unpackAsync} from './transfer.js'
import {block} from './library.js'
import {unbase64} from './decode.js'

// A section redraw can still use the closed material while the next
// field streams in. WebGL checks integer samplers even when a shader
// branch skips them. Three's default null binding is a float texture.
export const emptyIndex=new T.DataTexture(new Uint16Array(4),1,1,T.RGBAIntegerFormat,T.UnsignedShortType)
emptyIndex.internalFormat='RGBA16UI'
emptyIndex.needsUpdate=true

export async function casingField(stage,key,study){
  const bank=stage.radiance.meta.casing?.[key]
  if(!bank||window.LIGHT_TUNE?.casing===false)return null
  const limit=stage.renderer.capabilities.maxTextureSize,w=Math.min(4096,limit)
  const {n,count,columns}=bank,[x,y,z]=study.grid
  if(n!==study.n||columns!==x*y+y*z+z*x)throw Error('Incorrect receiver grid')
  const rows=Math.ceil(n/(2*w))
  if(rows>limit||bank.bank!==3)return null
  const data=await unpackAsync(unbase64(await block('exhibit-sky-'+key)),0,'casing',[n,count,w])
  const t=new T.DataTexture(data.subarray(0,rows*w*4),w,rows,T.RGBAIntegerFormat,T.UnsignedIntType)
  t.internalFormat='RGBA32UI'
  t.magFilter=t.minFilter=T.NearestFilter
  t.needsUpdate=true
  const tables=new T.DataTexture(new Uint8Array(data.buffer,rows*w*16),512,1536,T.RGBAFormat,T.UnsignedByteType)
  tables.magFilter=tables.minFilter=T.LinearFilter
  tables.needsUpdate=true
  return {index:t,tables,dispose(){t.dispose();tables.dispose()}}
}

export const maskShader=`
  uniform highp usampler2D metalVisibility;
  uniform vec4 angularSky;
  vec4 metalEye;
  uvec4 metalTexel(int i){
    int w=textureSize(metalVisibility,0).x;
    return texelFetch(metalVisibility,ivec2(i%w,i/w),0);
  }
  // A sensor-independent dictionary is built from this assembly's traced
  // openings. Each of its three levels resolves the previous residual.
  uniform sampler2D angularLobes;
  vec4 lobeAt(uint code,vec2 p){
    vec2 tile=vec2(code&31u,code>>5u);
    return texture2D(angularLobes,(tile*16.+p)/vec2(512.,1536.));
  }
  vec4 directionalMetal(int index,vec3 normalHit){
    uvec4 row=metalTexel(index/2);
    uvec2 data=(index&1)==0?row.xy:row.zw;
    vec3 fill=(exp2(vec3(data.y&255u,(data.y>>8u)&255u,data.y>>16u)*(15./255.))-1.)/2048.;
    if(data.x<=1u)return vec4(fill*(1.-float(data.x)),float(data.x));
    uint code=data.x-2u;
    vec3 t=normalize(cross(normalHit,abs(normalHit.z)<.87?vec3(0,0,1):vec3(0,1,0)));
    vec3 b=cross(normalHit,t);
    vec2 a=vec2(dot(t,metalEye.xyz),dot(b,metalEye.xyz));
    float ndl=max(.025,dot(normalHit,metalEye.xyz));
    vec2 p=clamp(vec2(a.x+a.y,a.x-a.y)*(8./(abs(a.x)+abs(a.y)+ndl))+8.,vec2(.5),vec2(15.5));
    vec4 base=lobeAt(code&1023u,p);
    vec4 a1=lobeAt(1024u+((code>>10u)&1023u),p);
    vec4 a2=lobeAt(2048u+(code>>20u),p);
    vec4 v=base+((a1+a2)*255.-256.)/127.;
    float level=clamp(metalEye.w*angularSky.y/.12-1.,0.,2.99999);
    int slot=int(level);
    float direct=clamp(mix(v[slot],v[slot+1],fract(level)),0.,1.);
    return vec4(fill*(1.-direct),direct);
  }
`

export function measureDirections(shader,exhibit,variable){
  const t=window.LIGHT_TUNE||{}
  // Use the weaker secondary reflection of the dark section studio for its
  // open axial cuts. These materials can survive a switch to an opaque case.
  const response=(fill,sky)=>new T.Vector4(t.vault??.82,t.vaultBlur??.70,t.vaultFill??fill,t.vaultSky??sky)
  const section=response(.48,.95),outer=response(1,1)
  Object.assign(shader.uniforms,{
    metalVisibility:{get value(){return exhibit.detail?.casing?.index??emptyIndex}},
    angularLobes:{get value(){return exhibit.detail?.casing?.tables??null}},
    angularSky:{get value(){return exhibit.key==='37'||exhibit.key==='38'?section:outer}}
  })
  shader.fragmentShader=maskShader+shader.fragmentShader
    .replace('struct Detail {','struct Detail { vec4 metal;')
    .replace('Detail result;','Detail result; result.metal=vec4(0.);')
    .replace('Detail '+variable+'=readStudy',`
      vec3 metalView=isOrthographic?vec3(0,0,1):normalize(vViewPosition);
      vec3 ray=reflect(-metalView,normal);
      metalEye=vec4(normalize(vec3(vec4(ray,0.)*viewMatrix)),material.roughness);
      Detail ${variable}=readStudy`)
    .replace('result.irradiance+=studyFlux',`
      vec3 surfaceN=ab.x>max(ab.y,ab.z)?normalHit.zxy:(ab.y>ab.z?normalHit.yzx:normalHit);
      int columns=studyGrid.y*studyGrid.z+studyGrid.z*studyGrid.x+studyGrid.x*studyGrid.y;
      result.metal+=directionalMetal(index-columns,surfaceN)*weight;
      result.irradiance+=studyFlux`)
    .replace('result.irradiance*=inv;', 'result.metal*=inv; result.irradiance*=inv;')
}

export function applyCasing(shader,exhibit){
  measureDirections(shader,exhibit,'detail')
  shader.fragmentShader=shader.fragmentShader
    .replace('reflectedLight.indirectSpecular=mix(reflectedLight.indirectSpecular,incoming,detail.reach*studyControls.z);',`
      vec3 skyLocal=detail.metal.rgb*brdf*angularSky.z+ambientReflection*(detail.metal.w*angularSky.w);
      float angular=angularSky.x*(1.-smoothstep(.42,.79,r));
      vec3 original=mix(reflectedLight.indirectSpecular,incoming,studyControls.z);
      reflectedLight.indirectSpecular=mix(reflectedLight.indirectSpecular,mix(original,skyLocal,angular),detail.reach);`)
}
