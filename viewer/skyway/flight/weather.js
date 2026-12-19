import * as T from 'three'
import {haloGeometry,haloVertex} from './airframe-lights.js'
import plume from './trail.glsl'
import gustShader from './gust.glsl'

const V=T.Vector3
// Deterministic periodic 3D noise, with hardware interpolation and no download.
function noiseField(){
  const n=48,data=new Uint8Array(n*n*n)
  let a=0xb1120a3
  for(let i=0;i<data.length;i++){
    a^=a<<13; a^=a>>>17; a^=a<<5
    data[i]=(a>>>21)&255
  }
  const tex=new T.Data3DTexture(data,n,n,n)
  tex.format=T.RedFormat
  tex.minFilter=tex.magFilter=T.LinearFilter
  tex.wrapS=tex.wrapT=tex.wrapR=T.RepeatWrapping
  tex.needsUpdate=true
  return tex
}

function volume(){
  const p=[],t=[],count=16
  for(let end=0;end<2;end++){
    const x=end*172
    for(let i=0;i<count;i++){
      const radius=1.56+.079*x
      p.push(x,radius*Math.cos(i*2*Math.PI/count),radius*Math.sin(i*2*Math.PI/count))
      if(end)continue
      const j=(i+1)%count
      t.push(i,j,i+count,i+count,j,j+count)
    }
  }
  for(let i=1;i<count-1;i++)t.push(0,i+1,i,count,count+i,count+i+1)
  const geometry=new T.BufferGeometry()
  geometry.setAttribute('position',new T.Float32BufferAttribute(p,3))
  geometry.setIndex(t)
  return geometry
}

export function trailMaterial(uniforms={}){
  return new T.ShaderMaterial({
    uniforms,
    side:T.BackSide,depthWrite:false,transparent:true,toneMapped:false,
    vertexShader:`
      varying vec3 at;
      flat varying vec2 depth;
      void main(){
        at=position;
        depth=vec2(projectionMatrix[2].z,projectionMatrix[3].z);
        gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
      }`,
    fragmentShader:plume})
}

export function wake(fans,skin){
  const cloud=noiseField()
  const root=new T.Group()
  const cone=volume()
  const materials=[]
  const time={value:0},amount={value:1},lightColor={value:new V(1,1,1)}
  for(let i=1;i<=4;i++){
    const info=fans[i]
    const axis=new V().fromArray(info,3).normalize()
    const origin=new V().fromArray(info).addScaledVector(axis,8.383)
    const jet=new V(1,axis.y*.65,axis.z*.48-.026).normalize()
    const across=new V().crossVectors(new V(0,0,1),jet).normalize()
    const vertical=new V().crossVectors(jet,across)
    const orientation=new T.Matrix4().makeBasis(jet,across,vertical)
    const mat=trailMaterial({frost:{value:cloud},time,amount,lightColor,phase:{value:i*11.351},
        sun:skin.sunDirection,shine:skin.sunlight,
        outlet:{value:origin},basis:{value:new T.Matrix3().setFromMatrix4(orientation).transpose()}})
    const mesh=new T.Mesh(cone,mat)
    mesh.position.copy(origin)
    mesh.quaternion.setFromRotationMatrix(orientation)
    mesh.name='Trail '+i
    materials.push(mat)
    root.add(mesh)
  }
  const update=(t,a,haze,weight=0)=>{
    root.visible=a>.001
    time.value=t
    amount.value=a
    lightColor.value.setScalar(1)
    if(weight)lightColor.value.lerp(haze,weight)
  }
  function dispose(){
    root.removeFromParent()
    cone.dispose()
    materials.forEach(m=>m.dispose())
    cloud.dispose()
  }
  return {root,cloud,dispose,update}
}

export function lamps(){
  // Stations on the flexed wings, beacon lenses and APU fairing.
  const stars=[
    [24.558,-.242,10.863,0],[25.107,.204,10.863,0],[23.553,0,1.859,0],
    [49.259,-39.51,10.014,1],[49.259,39.51,10.014,2],
    [51.109,-39.52,10.039,3],[51.109,39.52,10.039,3],
    [70.499,0,8.847,4]]
  const geometry=haloGeometry(new Float32Array(stars.flatMap(a=>a.slice(0,3))))
  geometry.setAttribute('type',new T.InstancedBufferAttribute(new Float32Array(stars.map(a=>a[3])),1))
  const uniforms={pulse:{value:new V()},gust:{value:new V()},power:{value:1},pixels:{value:1}}
  const mounts=['aerial','wingL','wingR','exh']
  for(const name of mounts)uniforms[name]={value:new T.Matrix4()}
  const shader=new T.ShaderMaterial({
    uniforms,transparent:true,blending:T.AdditiveBlending,depthWrite:false,toneMapped:false,
    vertexShader:`
      ${haloVertex}
      ${gustShader}
      attribute float type;
      uniform float power;
      uniform vec3 pulse;
      uniform mat4 aerial,wingL,wingR,exh;
      varying vec3 radiance;
      varying float footprint;
      void main(){
        mat4 mount=type<.5?aerial:type>3.5?exh:fixture.y<0.?wingL:wingR;
        vec3 emitter=fixture;
        if(gust.z!=0.){
          // A passenger only sees the near wing. The cabin hides the
          // beacons, tail and opposite strobes even on a wide display.
          if(type<.5||type>3.5||fixture.y*gust.z<0.){
            gl_Position=vec4(2.,2.,2.,1.);
            return;
          }
          vec3 n=vec3(0.);
          bendWing(emitter,n,0.);
        }
        vec4 p=viewMatrix*mount*vec4(emitter,1.);
        vec3 light=vec3(.923,.955,1.);
        if(type<.5)light=vec3(1.,.026,.018)*(.031+pulse.x*1.04);
        else if(type<1.5)light=vec3(.94,.038,.016)*.543;
        else if(type<2.5)light=vec3(.014,.835,.485)*.591;
        else if(type<3.5)light*=pulse.y*1.35;
        else light*=.25+.51*pulse.y;
        radiance=light*power;
        float diameter=clamp(2.12*pxPerMetre(p),13.,244.);
        // A 0.75-pixel Gaussian resolves the core at overview scale.
        footprint=.57/(diameter*diameter);
        float bias=type>.5&&type<2.5?.22:.106;
        halo(p,bias,diameter);
      }`,
    fragmentShader:`
      varying vec3 radiance;
      varying vec2 offset;
      varying float footprint;
      void main(){
        float r=dot(offset,offset);
        // Keep the unresolved core's energy steady across pixel centres.
        float variance=.00045+footprint;
        float core=(.00045/variance)*exp(-.5*r/variance);
        float value=1.28*core+.179*exp(-r*164.)+.067*exp(-r*34.);
        gl_FragColor=vec4(radiance*value,1.);
      }`})
  const root=new T.Mesh(geometry,shader)
  root.frustumCulled=false
  root.renderOrder=10
  const burst=(t,width)=>Math.exp(-t*t/(width*width))
  function update(seconds,strength,height,air){
    const t=(seconds+.5)%1.2-.5
    const pulse=uniforms.pulse.value
    pulse.set(burst(t,.064),burst(t-.235,.027)+burst(t-.385,.027),
      air.surface.climate.value.x*Math.min(1,strength))
    air.surface.pulse.value.copy(pulse)
    uniforms.gust.value.copy(air.surface.gust.value)
    for(const name of mounts)uniforms[name].value=air.groups[name].matrixWorld
    uniforms.power.value=strength
    uniforms.pixels.value=height
    root.visible=strength>.001
  }
  return {root,update,dispose(){root.removeFromParent();geometry.dispose();shader.dispose()}}
}
