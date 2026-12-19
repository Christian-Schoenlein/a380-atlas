import * as T from 'three'
import ground from './coast-common.glsl'
import carriageway from './carriageway.glsl'
import vehicles from './traffic.glsl'

// Each route has equally spaced samples (30 m). Store the positions and
// their tangents once. One point per car, with no per-frame CPU uploads.
function lanes(bytes){
  if(!bytes.byteLength||bytes.byteLength%4||bytes.byteLength>250000)throw Error('Invalid traffic')
  const road=new Int16Array(bytes)
  const rows=Math.ceil(road.length/512)
  const route=new Float32Array(256*rows*4)
  const paths=[],cars=[],pairs=[],faces=[]
  let seed=9380421
  function random(){
    seed^=seed<<13;seed^=seed>>>17;seed^=seed<<5
    return (seed>>>0)/4294967296
  }
  for(let i=0;i<road.length;){
    const type=road[i++],n=road[i++],start=i/2
    if(![1,-1,2,-2,3].includes(type)||n<2||i+2*n>road.length)throw Error('Invalid route')
    for(let j=0;j<n;j++,i+=2){
      const offset=2*i
      const a=j?i-2:i,b=j===n-1?i:i+2
      route[offset]=road[i]
      route[offset+1]=road[i+1]
      route[offset+2]=(road[b]-road[a])*.5
      route[offset+3]=(road[b+1]-road[a+1])*.5
    }
    const half=type===3?3.9:Math.abs(type)===1?8.2:5.7
    for(let j=0;j<n;j++){
      const left=pairs.length/3
      pairs.push(start+j,-half,j,start+j,half,j)
      if(j<n-1)faces.push(left,left+1,left+2,left+1,left+3,left+2)
    }
    if(type===3)continue
    const express=Math.abs(type)===1
    // Each lane shares a speed, so a group stays together through bends.
    // The sign marks undivided roads requiring a second, opposing stream.
    for(const side of type<0?[1,-1]:[1]){
      const speed=(express ? .73+.25*random() : .34+.20*random())*side
      const slots=Math.max(1,Math.round((n-1)/(express?2.54:6.25)))
      for(let j=0;j<slots;j++){
        if(random()>.42)continue
        paths.push(start,n-1,(j+.75*random())*(n-1)/slots)
        cars.push(speed,type<0?2.8:0,.51+.61*random())
      }
    }
  }
  const routeMap=new T.DataTexture(route,256,rows,T.RGBAFormat,T.FloatType)
  routeMap.needsUpdate=true
  const geometry=new T.BufferGeometry()
  geometry.setAttribute('position',new T.Float32BufferAttribute(paths,3))
  geometry.setAttribute('car',new T.Float32BufferAttribute(cars,3))
  const strips=new T.BufferGeometry()
  strips.setAttribute('position',new T.Float32BufferAttribute(pairs,3))
  strips.setIndex(faces)
  return {routeMap,geometry,strips}
}

export async function traffic({base,signal,uniforms,link,scene,renderer}){
  const limit=AbortSignal.any?AbortSignal.any([signal,AbortSignal.timeout(24000)]):signal
  const response=await fetch(base+'traffic.bin',{signal:limit})
  if(!response.ok)throw Error('Missing traffic')
  const bytes=await response.arrayBuffer()
  signal.throwIfAborted()
  const {routeMap,geometry,strips}=lanes(bytes)
  const screenSize=new T.Vector2()
  const common=`
    const float tau=6.28318530718;
    uniform float time,dusk;
    uniform vec4 climate,solar,bank;
    uniform vec3 sun,skies;
    uniform vec2 screenSize;
    uniform sampler2D bankView,transport;
  `+ground
  const maps={...uniforms,routeMap:{value:routeMap},screenSize:{value:screenSize}}
  const road=new T.Mesh(strips,new T.ShaderMaterial({
    uniforms:maps,
    depthWrite:false,blending:T.CustomBlending,blendSrc:T.SrcAlphaFactor,blendDst:T.OneMinusSrcAlphaFactor,
    vertexShader:'#define ROAD_VERTEX\n'+common+carriageway,
    fragmentShader:common+carriageway
  }))
  road.name='Approach roads'
  road.frustumCulled=road.visible=false
  road.renderOrder=10003
  const shared=`
    varying vec4 printSize;
    varying vec2 emission,body;
  `
  const material=new T.ShaderMaterial({
    uniforms:maps,
    depthWrite:false,blending:T.CustomBlending,blendSrc:T.OneFactor,blendDst:T.OneMinusSrcAlphaFactor,
    vertexShader:shared+common+vehicles,
    fragmentShader:shared+`
      // A subpixel core under a broader, dim tail keeps the lights
      // steady as the aircraft crosses a pixel boundary.
      float lamp(vec2 delta){
        float r=dot(delta,delta);
        return .857*exp(-1.01*r)+.143*exp(-.24*r);
      }
      void main(){
        vec2 p=(gl_PointCoord-.5)*vec2(1.,-1.)*printSize.z;
        vec2 axis=printSize.xy;
        float head=lamp((p-axis)*printSize.w)*emission.x;
        float tail=lamp((p+.68*axis)*printSize.w)*emission.y;
        vec3 color=vec3(.728,.872,1.)*head+vec3(1.,.092,.031)*tail;
        float alpha=0.;
        if(body.x>.0){
          float size=length(axis);
          vec2 dir=axis/max(.001,size);
          vec2 metric=abs(vec2(dot(dir,p),dot(vec2(dir.y,-dir.x),p)));
          float sd=max(metric.x-.57*size,metric.y-.239*size);
          alpha=(1.-smoothstep(-.51,.64,sd))*body.x;
          color+=vec3(.951,.969,1.)*body.y*alpha;
        }
        gl_FragColor=vec4(color,alpha);
      }`
  })
  const stream=new T.Points(geometry,material)
  stream.name='Highway traffic'
  stream.frustumCulled=false
  stream.renderOrder=10005
  stream.visible=false
  function dispose(){
    scene.remove(road,stream)
    road.material.dispose()
    strips.dispose()
    routeMap.dispose()
    geometry.dispose()
    material.dispose()
  }
  try{
    const scratch=new T.Scene()
    scratch.children=[road,stream]
    await link(scratch)
    signal.throwIfAborted()
    scene.add(road,stream)
  }catch(error){dispose();throw error}
  return {dispose,update(){
    const sun=uniforms.sun.value.z
    const active=uniforms.survey.value.y*uniforms.climate.value.x>.0001
    road.visible=active&&sun>.032&&uniforms.localMaps.value.y>0
    stream.visible=road.visible||active&&sun<.028&&uniforms.localMaps.value.x>0
    if(stream.visible)renderer.getDrawingBufferSize(screenSize)
  }}
}
