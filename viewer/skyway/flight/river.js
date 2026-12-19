import * as T from 'three'
import {landBlend} from './land-blend.js'
import ground from './coast-common.glsl'
import surface from './river.glsl'
import parcel from './parcel.glsl'

// A local light map shared by the glass, streets and the river. Rasterise
// the same parcels along the sun vector for shade and from a virtual
// eye below sea level for reflections. R stores occluder height and GBA
// reflected height and warm/cool light, using max blending without depth.
const plan=`
  const vec2 quayCenter=vec2(0.,3.);
  const vec2 quaySize=vec2(15.36,23.04);
  vec2 waterfront(vec2 xy){return .5+(xy-quayCenter)/quaySize;}
`
export const shadow=plan+`
  uniform vec2 castShift;
  uniform sampler2D cityLight,roofHeight;
  // Metres above the quay, from the undistorted parcel plan.
  float roofAt(vec2 xy,float lod){
    vec2 uv=waterfront(xy);
    vec2 edge=min(uv,1.-uv);
    return 560.*textureLod(roofHeight,uv,lod).r*smoothstep(.0,.017,min(edge.x,edge.y));
  }
  float shelter(vec2 xy,float height){
    vec2 uv=waterfront(xy+height*castShift);
    float border=min(min(uv.x,1.-uv.x),min(uv.y,1.-uv.y));
    if(border<=.0)return 0.;
    float level=textureLod(cityLight,uv,.0).r*.56;
    // Allow a texel at the light-facing edge, including the coarse
    // shadow field on phones. Heights and UTM coordinates are in km.
    float bias=.008+.009/(.47+length(castShift));
    return smoothstep(bias,bias+.026,level-height)*smoothstep(.0,.046,border);
  }
`
const template=plan+parcel+`
  uniform vec2 castShift,reflectionEye;
  varying vec4 light;
  void main(){
    mat2 building;
    float t;
    vec2 wall;
    vec3 part=block(building,t,wall);
    vec2 xy=part.xy;
    float z=part.z;
#ifdef SHADOW
    xy+=castShift*z;
    light=vec4(z/.56,0.,0.,0.);
#else
    float tag=mod(dot(parcel.xy,vec2(23.,71.)),1237.);
    float cool=smoothstep(.35,.91,fract(tag*.325479));
    float power=(.38+.62*fract(tag*.618034))*(.63+.37*smoothstep(.0,.22,z));
    // Mirror the parcel below the water and intersect its sight line
    // with sea level. The same geometry now gets a second use at dusk.
    xy+=(reflectionEye-xy)*(z/(6.32+z));
    light=vec4(0.,z/.56,power*vec2(1.-cool,cool));
#endif
    gl_Position=vec4(2.*waterfront(xy)-1.,0.,1.);
  }`

export function river({renderer,touch,camera,geometry,uniforms}){
  const n=touch?512:1024
  const chart=new T.WebGLRenderTarget(n,n*1.5,{
    depthBuffer:false,generateMipmaps:true,minFilter:T.LinearMipmapLinearFilter
  })
  const castShift={value:new T.Vector2()},reflectionEye={value:new T.Vector2()}
  // A single-channel roof survey for contact shade and reflections in
  // the glass. It is independent of the sun and needs just one draw.
  const roofs=new T.WebGLRenderTarget(n*1.5,n*2.25,{
    format:T.RedFormat,depthBuffer:false,generateMipmaps:true,minFilter:T.LinearMipmapLinearFilter
  })
  const maps={...uniforms,cityLight:{value:chart.texture},roofHeight:{value:roofs.texture},castShift}
  const stamps=new T.Scene()
  let reflection
  for(const light of [false,true]){
    const source=new T.Mesh(geometry,new T.ShaderMaterial({
      uniforms:{castShift,reflectionEye},
      defines:light?{SHADOW:1}:{},
      depthTest:false,depthWrite:false,
      blending:T.CustomBlending,blendSrc:T.OneFactor,blendDst:T.OneFactor,blendEquation:T.MaxEquation,
      vertexShader:template,
      fragmentShader:'varying vec4 light; void main(){gl_FragColor=light;}'
    }))
    source.frustumCulled=false
    if(!light)reflection=source
    stamps.add(source)
  }
  // Restrict the extra work to this stretch of the coast. Subdivisions
  // curve the chart to the Earth without requiring a second sky pass.
  const mesh=new T.Mesh(new T.PlaneGeometry(1,1,16,24),new T.ShaderMaterial({
    uniforms:maps,
    depthWrite:false,...landBlend,
    vertexShader:plan+`
      uniform vec4 chart;
      uniform vec3 survey;
      varying vec3 ray,screen;
      varying vec2 km;
      void main(){
        km=quayCenter+position.xy*quaySize;
        vec2 delta=mat2(chart.z,-chart.w,chart.w,chart.z)*(km-chart.xy);
        ray=vec3(delta,-survey.x-dot(delta,delta)/12742.)-.001*cameraPosition;
        gl_Position=projectionMatrix*vec4(mat3(viewMatrix)*ray,1.);
        gl_Position.z=gl_Position.w-.002*max(2.4,survey.z);
        screen=gl_Position.xyw;
      }`,
    fragmentShader:`
      const float tau=6.28318530718;
      uniform float time,dusk;
      uniform vec4 climate,solar,bank;
      uniform vec3 sun,skies,structures;
      uniform sampler2D transport,bankView;
    `+ground+shadow+surface
  }))
  mesh.renderOrder=10000
  mesh.name='Hudson waterfront'
  mesh.frustumCulled=mesh.visible=false
  const tint=new T.Color(),direction=new T.Vector2()
  let dirty=true
  function update(active){
    mesh.visible=active
    if(!active)return
    const {x,y,z}=uniforms.sun.value
    const {z:c,w:s}=uniforms.chart.value
    const k=-T.MathUtils.smoothstep(z,.009,.093)/Math.max(z,.137)
    direction.set(k*(c*x-s*y),k*(s*x+c*y))
    const at=uniforms.chart.value
    // Move the virtual lamp plane once the reflected tip of a 500 m
    // tower has moved a fraction of a texel. A paused or orbiting view
    // reuses the map. The night pass casts straight down for contact.
    const delta=Math.hypot(at.x-reflectionEye.value.x,at.y-reflectionEye.value.y)
    if(!dirty&&castShift.value.distanceToSquared(direction)<1e-6&&delta<.054)return
    reflectionEye.value.set(at.x,at.y)
    const previous=renderer.getRenderTarget()
    const alpha=renderer.getClearAlpha()
    renderer.getClearColor(tint)
    try{
      renderer.setClearColor(0,0)
      if(dirty){
        castShift.value.set(0,0)
        renderer.setRenderTarget(roofs)
        reflection.visible=false
        try{renderer.render(stamps,camera)}finally{reflection.visible=true}
      }
      castShift.value.copy(direction)
      renderer.setRenderTarget(chart)
      renderer.render(stamps,camera)
      dirty=false
    }finally{
      renderer.setRenderTarget(previous)
      renderer.setClearColor(tint,alpha)
    }
  }
  function dispose(){
    mesh.removeFromParent()
    mesh.geometry.dispose()
    mesh.material.dispose()
    for(const o of stamps.children)o.material.dispose()
    roofs.dispose()
    chart.dispose()
  }
  return {mesh,maps,stamps,update,dispose,restore(){dirty=true}}
}
