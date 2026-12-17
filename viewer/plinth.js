import * as T from 'three'
import { block } from './library.js'

// Each set has a different aircraft silhouette. Its atlas contains radiance
// in world coordinates, so the floor also works between catalogue cameras.
async function image(id){
  const img=new Image()
  img.src='data:image/jpeg;base64,'+await block('plinth-'+id)
  await img.decode()
  let pixels=img
  if(matchMedia('(pointer:coarse)').matches){
    pixels=document.createElement('canvas')
    pixels.width=img.width/2;pixels.height=img.height/2
    pixels.getContext('2d').drawImage(img,0,0,pixels.width,pixels.height)
  }
  const map=new T.Texture(pixels)
  map.anisotropy=2
  map.needsUpdate=true
  return map
}

// Use the very same position and angular transfer in a reflection.
export const platformShader=`
      uniform highp sampler2D platformMap;
      uniform float platformEV;
      uniform vec3 platformBack;
      const vec2 platformSize=vec2(2304.,4096.);
      vec3 platformProbe(float i,vec2 p){
        vec2 tile=vec2(mod(i,9.),floor(i/9.));
        vec2 address=(tile+p/320.+.5)*256.+vec2(0.,2048.);
        return textureLod(platformMap,address/platformSize,0.).rgb;
      }
      vec3 platformArc(float layer,float angle,vec2 p){
        float index=mod(floor(angle),16.);
        vec3 a=platformProbe(index+layer,p);
        vec3 b=platformProbe(mod(index+1.,16.)+layer,p);
        return (mix(a,b,fract(angle))*255.-128.)/48.;
      }
      vec3 platformLight(vec2 p,vec3 ray){
        float angle=mod(atan(ray.y,ray.x+1.e-8)*(8./3.141592654),16.);
        // Cycles has already evaluated the HDR world, the softboxes and
        // the sun. Interpolate the angular change in log radiance only.
        float row=clamp((ray.z-.065)/.19,0.,1.)+
                  clamp((ray.z-.255)/.265,0.,1.)+
                  clamp((ray.z-.52)/.26,0.,1.);
        float first=min(2.,floor(row));
        vec3 delta=mix(platformArc(16.*first,angle,p),platformArc(16.*(first+1.),angle,p),row-first);
        delta*=clamp((1.-ray.z)/.22,0.,1.);
        vec2 local=clamp(p/128.+.5,.01,.99);
        vec3 detail=texture2D(platformMap,local*2048./platformSize).rgb;
        float blend=smoothstep(56.,62.,max(abs(p.x),abs(p.y)));
        vec3 base=mix(detail,platformProbe(64.,p),blend);
        vec3 radiance=max((exp2(base*platformEV+delta)-1.)/64.,vec3(0.));
        // The original 46–154 m smootherstep is in the bake. End exactly
        // on the linear camera background despite JPEG quantization.
        return mix(radiance,platformBack,smoothstep(136.,154.,length(p)));
      }
`

export function plinth(stage){
  const group=new T.Group(),cache=new Map()
  const uniforms={studio:{value:null},stops:{value:0},back:{value:new T.Color()}}
  const shader=new T.ShaderMaterial({
    uniforms:group.userData.reflection={platformMap:uniforms.studio,platformEV:uniforms.stops,platformBack:uniforms.back},
    vertexShader:`
      varying vec3 floorPoint;
      void main(){
        floorPoint=(modelMatrix*vec4(position,1.)).xyz;
        gl_Position=projectionMatrix*viewMatrix*vec4(floorPoint,1.);
      }`,
    fragmentShader:`
      ${platformShader}
      varying vec3 floorPoint;
      void main(){
        vec3 ray=cameraPosition-floorPoint;
        if(isOrthographic)ray=vec3(viewMatrix[0].z,viewMatrix[1].z,viewMatrix[2].z);
        gl_FragColor=vec4(platformLight(floorPoint.xy-vec2(35.,0.),normalize(ray)),1.);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`
  })
  const floor=new T.Mesh(new T.PlaneGeometry(308,308),shader)
  floor.position.set(35,0,-.004);floor.renderOrder=-51
  floor.visible=false
  group.add(floor)
  let current
  group.userData.onView=async(_,id)=>{
    current=id
    if(id!=='02'&&id!=='03')return
    if(!cache.has(id))cache.set(id,image(id))
    const map=await cache.get(id)
    if(current!==id||uniforms.studio.value===map)return
    uniforms.studio.value?.dispose()
    uniforms.studio.value=map
    uniforms.stops.value=id==='02'?5.25:8
    if(id==='02')uniforms.back.value.setRGB(.043,.075,.122)
    else uniforms.back.value.setRGB(.797,.859,.928)
    floor.visible=true
    stage.request()
  }
  return group
}
