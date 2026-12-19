import * as T from 'three'
import {landBlend} from './land-blend.js'
import ground from './coast-common.glsl'
import facades from './skyline.glsl'
import parcel from './parcel.glsl'
import {river,shadow} from './river.js'
import {ferries} from './ferries.js'
import {landmarks} from './landmarks.js'

// One draw for all the towers. The binary holds east, north, width, depth,
// bottom, top, bearing and a packed taper / crown code per section.
export async function skyline({base,signal,uniforms,link,scene,renderer,camera,touch}){
  const limit=AbortSignal.any?AbortSignal.any([signal,AbortSignal.timeout(24000)]):signal
  const response=await fetch(base+'skyline.bin',{signal:limit})
  if(!response.ok)throw Error('Missing skyline')
  const bytes=await response.arrayBuffer()
  if(!bytes.byteLength||bytes.byteLength%16||bytes.byteLength>512000)throw Error('Invalid skyline')
  signal.throwIfAborted()
  // The survey encloses the pedestal and part of Fort Wood in one
  // rectangular building. The island has its own star-shaped footprint.
  const source=new Int16Array(bytes)
  let end=0
  for(let i=0;i<source.length;i+=8){
    if(Math.hypot(source[i]+4264,source[i+1]+3299)<24)continue
    if(i!==end)source.copyWithin(end,i,i+8)
    end+=8
  }
  const records=new T.InstancedInterleavedBuffer(source.subarray(0,end),8)
  const geometry=new T.InstancedBufferGeometry().copy(new T.BoxGeometry())
  geometry.instanceCount=records.count
  geometry.setAttribute('parcel',new T.InterleavedBufferAttribute(records,4,0))
  geometry.setAttribute('section',new T.InterleavedBufferAttribute(records,4,4))
  const pixelHeight={value:new T.Vector2()}
  const varyings=`
    varying float footprint;
    varying vec2 station;
    varying vec3 ray,face;
    varying vec2 parcelXY;
    varying vec3 glazing;
    varying vec4 signature;
    varying vec2 bounds,castRoof;
    varying vec3 screen;
  `
  const vertexShader=varyings+parcel+`
    uniform vec2 pixelHeight,castShift;
    uniform vec4 chart;
    uniform vec3 survey;
    void main(){
      mat2 building;
      float t;
      vec2 wall;
      vec3 part=block(building,t,wall);
      mat2 bearing=mat2(chart.z,-chart.w,chart.w,chart.z);
      parcelXY=part.xy;
      vec2 relative=bearing*(parcelXY-chart.xy);
      ray=vec3(relative,part.z-survey.x-dot(relative,relative)/12742.)-.001*cameraPosition;
      // Stable, per-lot material variation shared by every setback.
      float tag=mod(dot(parcel.xy,vec2(23.,71.)),1237.);
      float slope=dot(abs(normal.xy),parcel.zw)*.5*(1.-mod(section.w,512.)/256.);
      face=normalize(vec3(bearing*building*normal.xy,normal.z+slope/(section.y-section.x)));
      glazing=vec3(wall,part.z*1000.);
      bounds=.5*parcel.zw;
      castRoof=castShift*building;
      // Unroll rooms around the perimeter. Adjacent walls must not
      // mirror the same occupants or form a seam through the corner.
      float u=wall.x+bounds.x,v=wall.y+bounds.y;
      float side=normal.x>.5?parcel.z+v:normal.x<-.5?2.*(parcel.z+parcel.w)-v:
        normal.y>.5?2.*parcel.z+parcel.w-u:u;
      station=vec2(side,faceted()?1.:0.);
      signature=vec4(tag,floor(section.w/512.),t,section.y);
      gl_Position=projectionMatrix*vec4(mat3(viewMatrix)*ray,1.);
      screen=gl_Position.xyw;
      footprint=2000.*gl_Position.w/(pixelHeight.y*projectionMatrix[1].y);
      // Reserve precision beyond the aircraft even with the much closer
      // window camera. Avoid coplanar facades when looking along an avenue.
      gl_Position.z=gl_Position.w-.002*max(2.4,survey.z);
    }`
  const harbour=river({renderer,touch,camera,geometry,uniforms})
  const boats=ferries(uniforms),spans=landmarks(uniforms)
  const material=new T.ShaderMaterial({uniforms:{...harbour.maps,pixelHeight},vertexShader,
    ...landBlend,
    fragmentShader:varyings+`
      const float tau=6.28318530718;
      uniform float time,dusk;
      uniform vec4 climate,solar,bank;
      uniform vec3 sun,skies;
      uniform sampler2D bankView,transport;
    `+ground+shadow+facades})
  const towers=new T.Mesh(geometry,material)
  towers.name='Harbour skyline'
  towers.frustumCulled=false
  towers.renderOrder=10002
  towers.visible=false
  function dispose(){
    spans.removeFromParent()
    spans.geometry.dispose()
    spans.material.dispose()
    boats.removeFromParent()
    boats.userData.release()
    harbour.dispose()
    scene.remove(towers)
    geometry.dispose()
    material.dispose()
  }
  try{
    const scratch=new T.Scene()
    scratch.children=[towers,harbour.mesh,boats,spans,...harbour.stamps.children]
    await link(scratch)
    signal.throwIfAborted()
    scene.add(towers,harbour.mesh,boats,spans)
  }catch(error){dispose();throw error}
  return {dispose,restore:harbour.restore,update(){
    towers.visible=uniforms.survey.value.y*uniforms.climate.value.x>.0001
    if(towers.visible)renderer.getDrawingBufferSize(pixelHeight.value)
    harbour.update(towers.visible)
    boats.visible=spans.visible=towers.visible
  }}
}
