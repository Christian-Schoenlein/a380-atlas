import * as T from 'three'
import ground from './coast-common.glsl'
import facades from './skyline.glsl'

// One draw for all the towers. The binary holds east, north, width, depth,
// bottom, top, bearing and a packed taper / crown code per section.
export async function skyline({base,signal,uniforms,link,scene}){
  const limit=AbortSignal.any?AbortSignal.any([signal,AbortSignal.timeout(24000)]):signal
  const response=await fetch(base+'skyline.bin',{signal:limit})
  if(!response.ok)throw Error('Missing skyline')
  const bytes=await response.arrayBuffer()
  if(!bytes.byteLength||bytes.byteLength%16||bytes.byteLength>512000)throw Error('Invalid skyline')
  signal.throwIfAborted()
  const records=new T.InstancedInterleavedBuffer(new Int16Array(bytes),8)
  const geometry=new T.InstancedBufferGeometry().copy(new T.BoxGeometry())
  geometry.instanceCount=records.count
  geometry.setAttribute('parcel',new T.InterleavedBufferAttribute(records,4,0))
  geometry.setAttribute('section',new T.InterleavedBufferAttribute(records,4,4))
  const varyings=`
    varying vec3 ray,face;
    varying vec2 parcelXY;
    varying vec3 glazing;
    varying vec4 signature;
    varying vec2 bounds;
    varying vec3 screen;
  `
  const vertexShader=varyings+`
    uniform vec4 chart;
    uniform vec3 survey;
    attribute vec4 parcel,section;
    void main(){
      float a=section.z*.001;
      mat2 building=mat2(cos(a),sin(a),-sin(a),cos(a));
      mat2 bearing=mat2(chart.z,-chart.w,chart.w,chart.z);
      float t=position.z+.5;
      float z=mix(section.x,section.y,t);
      vec2 extent=parcel.zw*mix(1.,mod(section.w,512.)/256.,t);
      parcelXY=(parcel.xy+building*(position.xy*extent))*.001;
      vec2 relative=bearing*(parcelXY-chart.xy);
      ray=vec3(relative,z*.001-survey.x-dot(relative,relative)/12742.)-.001*cameraPosition;
      // Stable, per-lot material variation shared by every setback.
      float tag=mod(dot(parcel.xy,vec2(23.,71.)),1237.);
      float slope=dot(abs(normal.xy),parcel.zw)*.5*(1.-mod(section.w,512.)/256.);
      face=normalize(vec3(bearing*building*normal.xy,normal.z+slope/(section.y-section.x)));
      glazing=vec3(position.xy*parcel.zw,z);
      bounds=.5*parcel.zw;
      signature=vec4(tag,floor(section.w/512.),t,section.y);
      gl_Position=projectionMatrix*vec4(mat3(viewMatrix)*ray,1.);
      screen=gl_Position.xyw;
      // Reserve precision beyond the aircraft even with the much closer
      // window camera. Avoid coplanar facades when looking along an avenue.
      gl_Position.z=gl_Position.w-.002*max(2.4,survey.z);
    }`
  const material=new T.ShaderMaterial({uniforms,vertexShader,
    blending:T.CustomBlending,blendSrc:T.SrcAlphaFactor,blendDst:T.OneMinusSrcAlphaFactor,
    fragmentShader:varyings+`
      const float tau=6.28318530718;
      uniform float time,dusk;
      uniform vec4 climate,solar,bank;
      uniform vec3 sun,skies;
      uniform sampler2D bankView,transport;
    `+ground+facades})
  const towers=new T.Mesh(geometry,material)
  towers.name='Harbour skyline'
  towers.frustumCulled=false
  towers.renderOrder=10002
  towers.visible=false
  function dispose(){
    scene.remove(towers)
    geometry.dispose()
    material.dispose()
  }
  try{
    const scratch=new T.Scene()
    scratch.children=[towers]
    await link(scratch)
    signal.throwIfAborted()
    scene.add(towers)
  }catch(error){dispose();throw error}
  return {dispose,update(){
    towers.visible=uniforms.survey.value.y*uniforms.climate.value.x>.0001
  }}
}
