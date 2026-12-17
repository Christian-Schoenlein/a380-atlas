import * as T from 'three'
import { paving,slabBindings,slabLight,slabResponse } from './pavement.js'
import { block } from './library.js'
import { solarShadow } from './underbody.js'
import { inflate, unbase64 } from './decode.js'

// Camera-mapped photos cannot follow the viewer around the aircraft. Keep
// the Blender mesh for the whole airfield, including the hills at 2.7 km.
function airfield(group, encoded) {
  const b=inflate(unbase64(encoded))
  let offset=b.byteOffset
  function read(Type,count){
    const data=new Type(b.buffer,offset,count)
    offset+=data.byteLength
    return data
  }
  const [layers,terrain,skyline]=read(Int32Array,3)
  function table(w,h,format,size){
    const texture=new T.DataTexture(read(Float32Array,w*h*size),w,h,format,T.FloatType)
    texture.needsUpdate=true
    return texture
  }
  const batches=table(54,48,T.RedFormat,1)
  const markings=table(layers*90,74,T.RGBAFormat,4)
  for(const count of [terrain,skyline]){
    const horizontal=count===terrain
    const geom=new T.BufferGeometry()
    geom.setAttribute('position',new T.BufferAttribute(read(Float32Array,count*3),3))
    geom.setAttribute('pigment',new T.BufferAttribute(read(Uint8Array,count*4),4,true))
    const material=new T.MeshStandardMaterial({
      flatShading:true,side:T.DoubleSide,roughness:.72,metalness:.03,
      depthFunc:horizontal?T.AlwaysDepth:T.LessEqualDepth
    })
    material.onBeforeCompile=s=>{
      const io='varying vec4 fieldColour; varying vec2 fieldPosition;\n'
      s.vertexShader=io+'attribute vec4 pigment;\n'+s.vertexShader.replace(
        '#include <begin_vertex>','#include <begin_vertex>\nfieldColour=pigment;fieldPosition=position.xy;')
      s.fragmentShader=io+s.fragmentShader.replace('#include <color_fragment>',`
        diffuseColor.rgb=fieldColour.rgb*vec3(.90,.92,.98);
        totalEmissiveRadiance=vec3(.605,.696,.79)*fieldColour.a;
        // The runway edge paint at y=314 m is only 38 cm wide. Estimate
        // footprint coverage on the asphalt instead of drawing broken dots.
        vec2 f=max(fwidth(fieldPosition),vec2(.001));
        float y=abs(abs(fieldPosition.y)-314.);
        if(y<28. && fieldColour.a<.05 && fieldColour.r<.10){
          float x=fieldPosition.x;
          float d=abs(mod(x+15.24,60.96)-30.48);
          float dashed=clamp((15.24-d)/f.x+.5,0.,1.)*float(abs(x-15.24)<1295.4);
          vec2 offset=vec2(abs(y-26.5),y);
          vec2 width=vec2(.19,.56);
          vec2 a=clamp((width-offset)/f.y+.5,0.,1.)-clamp((-width-offset)/f.y+.5,0.,1.);
          float stripe=a.x*float(abs(x+50.)<2250.)+a.y*dashed;
          diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.66539,.67244,.64448),stripe);
        }`)
    }
    const mesh=new T.Mesh(geom,material)
    // The survey planes for grass, runways and paint overlap by millimetres
    // at a kilometre's distance. Paint those triangles in source order.
    mesh.renderOrder=horizontal?-50:-49
    group.add(mesh)
  }
  return {batches,markings}
}

async function texture(name,small,suffix='') {
  const img=new Image()
  img.src='data:image/jpeg;base64,'+await block('apron-'+name+suffix)
  await img.decode()
  let pixels=img
  if(small&&img.width>1536){
    pixels=document.createElement('canvas')
    pixels.width=pixels.height=img.width/2
    pixels.getContext('2d').drawImage(img,0,0,pixels.width,pixels.height)
  }
  const result=new T.Texture(pixels)
  if(name!=='light')result.format=T.RedFormat
  if(name==='noise')result.wrapS=result.wrapT=T.MirroredRepeatWrapping
  result.anisotropy=small?2:4
  result.needsUpdate=true
  return result
}

const surface=`
  varying vec2 ground;
  uniform highp sampler2D batches, markings, rubber, skyLight, stone, sunshine;
  uniform vec4 sunBlend;
  vec3 concrete(vec2 p, inout float r, inout float m, out float grain){
    vec2 footprint=max(fwidth(p),vec2(.0001));
    float low=texture2D(stone,(p-vec2(33.,0.))/336.+.5).r;
    float mid=texture2D(stone,(p*(2.77/.148)-vec2(33.,0.))/336.+.5).r;
    grain=texture2D(stone,(p*(101./.148)-vec2(33.,0.))/336.+.5).r;
    float noise=mix(mix(low,mid,.415),grain,.425);
    float t=clamp((noise-.287)/.455,0.,1.);
    vec3 base=mix(vec3(.12214,.12214,.13014),vec3(.36625,.35153,.31855),t);
    vec2 grid=(p-vec2(33.,-.61575))/6.125+vec2(27.,24.);
    vec2 cover=abs(fract(grid+.5)-.5)*6.125;
    vec2 joints=clamp((.0085-cover)/footprint+.5,0.,1.)-
                clamp((-.0085-cover)/footprint+.5,0.,1.);
    float joint=1.-(1.-joints.x)*(1.-joints.y);
    float wear=texture2D(rubber,(p-vec2(33.,0.))/139.+.5).r;
    if(all(greaterThanEqual(grid,vec2(0.))) && all(lessThan(grid,vec2(54.,48.)))){
      float batch=texelFetch(batches,ivec2(grid),0).r;
      base*=mix(vec3(1.),batch*vec3(1.,1.,.994),.73)*mix(1.,wear,.93);
      base=mix(base,vec3(.04092,.04374,.05127),joint);
    }else{
      base=vec3(.21223,.21223,.20508)*(1.+.533*(low-.5));
      r=.73; m=.03;
    }

    // Sample all source strips that can cross this pixel. Integrate their
    // coverage even when an entire centreline is narrower than one pixel.
    ivec2 cell=ivec2(floor((p+148.)*.25));
    int layers=textureSize(markings,0).x/90;
    if(all(greaterThanEqual(cell,ivec2(0))) && all(lessThan(cell,ivec2(90,74)))){
      for(int i=0;i<layers;i++){
        vec4 mark=texelFetch(markings,ivec2(cell.x*layers+i,cell.y),0);
        if(mark.z==0.)break;
        vec2 d=abs(p-mark.xy), halfSize=abs(mark.zw);
        vec2 a=clamp((halfSize-d)/footprint+.5,0.,1.)-
               clamp((-halfSize-d)/footprint+.5,0.,1.);
        float c=a.x*a.y;
        vec3 pigment;
        if(mark.w>0.){
          pigment=mark.z>0.?vec3(.03434,.03689,.03955):vec3(.76815,.41789,.02029);
        }else{
          pigment=mark.z>0.?vec3(.55834,.56471,.52100):vec3(.47353,.06480,.03820);
        }
        base=mix(base,pigment*(1.+1.2*(grain-.5)),c);
        r=mix(r,mark.w>0.?.60:.64,c);
        m=mix(m,.04,c);
      }
    }
    return base;
  }
`

function pavement(group,maps,shadowPhase) {
  const material=new T.MeshStandardMaterial({roughness:.67,metalness:.077})
  material.onBeforeCompile=s=>{
    Object.assign(s.uniforms,maps)
    s.uniforms.shadowPhase=shadowPhase
    s.vertexShader='varying vec2 ground;\n'+s.vertexShader.replace(
      '#include <begin_vertex>','#include <begin_vertex>\nground=position.xy;')
    // Interpolate direct visibility, never the lit result. Keep the area
    // reflection separate so its baked diffuse term isn't counted twice.
    const direct=T.ShaderChunk.lights_fragment_begin
      .replace(/getShadow\( directionalShadowMap([^;]+?vDirectionalShadowCoord\[ i \]) \)/,
        '(useBake>.999?1.:sunDisc( directionalShadowMap$1,vec3(0.,0.,1.)))')
      .replace(/(getDirectionalLightInfo[^;]+;[\s\S]*?)RE_Direct\(/,`
        $1
        directLight.color=mix(directLight.color,directionalLight.color*sunlight,useBake);
        RE_Direct(`)
      .replace(/(RE_Direct_RectArea\([^;]*)reflectedLight/, '$1area')
    s.fragmentShader=slabLight+surface+s.fragmentShader
      .replace('#include <shadowmap_pars_fragment>',chunk=>chunk+'\nuniform float sunRadius;\n'+solarShadow)
      .replace('#include <metalnessmap_fragment>',`
        #include <metalnessmap_fragment>
        float grain;
        diffuseColor.rgb=concrete(ground,roughnessFactor,metalnessFactor,grain);`)
      .replace('#include <normal_fragment_maps>',`
        vec2 dx=dFdx(ground), dy=dFdy(ground);
        float det=dx.x*dy.y-dx.y*dy.x;
        vec2 slope=dFdx(grain)*vec2(dy.y,-dy.x)+dFdy(grain)*vec2(-dx.y,dx.x);
        slope*=abs(det)>1.e-10?.0036*.4/det:0.;
        normal=normalize(normal-mat3(viewMatrix)*vec3(slope,0.));`)
      .replace('#include <lights_fragment_begin>',`
        // Cycles already integrated both area lights into the light map.
        ReflectedLight area=ReflectedLight(vec3(0.),vec3(0.),vec3(0.),vec3(0.));
        float sunlight=texture2D(sunshine,(ground-vec2(41.,0.))/96.+.5).r;
        float useBake=sunBlend.w;
        if(sunBlend.z>0.)useBake*=smoothstep(.7*sunBlend.z,sunBlend.z,distance(ground,sunBlend.xy));
        ${direct}`)
      .replace('#include <aomap_fragment>',`
        vec2 q=(ground-vec2(36.,0.))/160.;
        vec3 light=texture2D(skyLight,q+.5).rgb*2.;
        light=mix(light,vec3(.433,.490,.662),smoothstep(.46,.60,max(abs(q.x),abs(q.y))));
        reflectedLight.directDiffuse*=.94;
        reflectedLight.indirectDiffuse=material.diffuseColor*light*.94;
        reflectedLight.indirectSpecular+=area.directSpecular*smoothstep(.22,.62,light.y);
        reflectedLight.indirectSpecular*=min(1.,light.y*1.95);
        ${slabResponse}`)
  }
  const geo=new T.PlaneGeometry(441,342)
  geo.translate(29.5,0,-.0005)
  const plane=new T.Mesh(geo,material)
  plane.receiveShadow=true
  plane.renderOrder=-51
  group.add(plane)
  return plane
}

export function apron(stage){
  const group=new T.Group()
  const sunBlend=new T.Vector4(0,0,0,0)
  const small=matchMedia('(pointer:coarse)').matches
  let loading,plane
  const maps={...slabBindings(),sunBlend:{value:sunBlend},sunRadius:{value:0},skyLight:{value:null},sunshine:{value:null}}
  group.userData.reflection={boardingAmbient:maps.skyLight,boardingSun:maps.sunshine}
  const captures=new Map()
  const shadows=()=>{if(plane)plane.receiveShadow=sunBlend.w<1||sunBlend.z>0}
  // A local shadow camera follows the inspected part. Project its centre
  // along the sun to locate the transition to the full parked-aircraft map.
  group.userData.shadowBlend=(amount=0,liveRadius=0)=>{
    const target=stage.sun.target.position, sun=stage.sun.position
    const ratio=target.z/(sun.z-target.z||1)
    sunBlend.set(target.x-ratio*(sun.x-target.x),target.y-ratio*(sun.y-target.y),liveRadius,amount)
    shadows()
  }
  // Bind the matched indirect and direct textures only when the view wins
  // the scene transition. An earlier load can finish after a later choice.
  group.userData.load=async (id,available,charts)=>{
    const pose=available?.includes(id)?id:'01'
    if(!loading)loading=Promise.all([block('apron-field'),texture('stand',small),texture('noise',small)])
      .then(([data,rubber,stone])=>{
        for(const [k,value] of Object.entries({...airfield(group,data),rubber,stone}))maps[k]={value}
        plane=pavement(group,maps,stage.finish?.u.stratum??{value:0})
        shadows()
      })
    if(!captures.has(pose)){
      const suffix=pose==='01'?'':'-'+pose
      captures.set(pose,Promise.all([texture('light',small,suffix),texture('sun',small,suffix),paving(charts?.[pose],suffix)]))
    }
    const [,[sky,sun,signal]]=await Promise.all([loading,captures.get(pose)])
    return angle=>{
      maps.sunRadius.value=Math.tan(angle/2)
      maps.skyLight.value=sky
      maps.sunshine.value=sun
      maps.slabFit.value.x=0
      maps.slabFinish.value=maps.slabBasis.value=maps.slabSite.value=null
      signal?.apply(maps)
      for(const [key,asset] of captures)if(key!==pose&&key!=='01'){
        captures.delete(key)
        asset.then(pair=>pair.forEach(tex=>tex?.dispose()))
      }
    }
  }
  return group
}
