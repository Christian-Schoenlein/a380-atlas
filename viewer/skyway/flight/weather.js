import * as T from 'three'
import plume from './trail.glsl'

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
      const radius=2.42+.089*x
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
    depthWrite:false,transparent:true,toneMapped:false,
    vertexShader:`
      varying vec3 at;
      void main(){
        at=position;
        gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
      }`,
    fragmentShader:plume})
}

export function wake(fans){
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
  const stars=[
    [24.558,-.242,10.884,0],[25.107,.204,10.884,0],[23.52,0,1.8,0],
    [49.26,-39.51,10.024,1],[49.26,39.51,10.024,2],
    [51.11,-39.52,10.04,3],[51.11,39.52,10.04,3],
    [70.35,0,8.39,4]]
  const geometry=new T.BufferGeometry()
  geometry.setAttribute('position',new T.Float32BufferAttribute(stars.flatMap(a=>a.slice(0,3)),3))
  geometry.setAttribute('type',new T.Float32BufferAttribute(stars.map(a=>a[3]),1))
  const uniforms={time:{value:0},power:{value:1},pixels:{value:1}}
  const shader=new T.ShaderMaterial({
    uniforms,transparent:true,blending:T.AdditiveBlending,depthWrite:false,toneMapped:false,
    vertexShader:`
      attribute float type;
      uniform float time,power,pixels;
      varying vec3 radiance;
      float burst(float t,float width){
        return exp(-t*t/(width*width));
      }
      void main(){
        vec4 p=modelViewMatrix*vec4(position,1.);
        p.z+=.092;
        gl_Position=projectionMatrix*p;
        float clock=mod(time+.5,1.20)-.5;
        float port=burst(clock,.064);
        float strobe=burst(clock-.235,.027)+burst(clock-.385,.027);
        vec3 light=vec3(1.,.976,.84);
        if(type<.5)light=vec3(1.,.045,.076)*(.09+port*1.35);
        else if(type<1.5)light=vec3(.86,.06,.025)*.71;
        else if(type<2.5)light=vec3(.034,.65,.49)*.84;
        else if(type<3.5)light*=strobe*1.75;
        else light*=.17+.77*strobe;
        radiance=light*power;
        float angle=pixels*min(abs(projectionMatrix[1].y),4.)/max(-p.z,3.);
        gl_PointSize=clamp(angle*1.22,5.,74.);
      }`,
    fragmentShader:`
      varying vec3 radiance;
      void main(){
        vec2 v=gl_PointCoord-.5;
        float r=dot(v,v);
        float value=1.34*exp(-r*1698.)+.22*exp(-r*146.)+.073*exp(-r*29.);
        gl_FragColor=vec4(radiance*value,1.);
      }`})
  const root=new T.Points(geometry,shader)
  root.renderOrder=10
  function update(seconds,strength,height) {
    uniforms.time.value=seconds
    uniforms.power.value=strength
    uniforms.pixels.value=height
    root.visible=strength>.001
  }
  return {root,update,dispose(){root.removeFromParent();geometry.dispose();shader.dispose()}}
}
