import skyShader from './sky.glsl'
import solar from './solar.glsl'
import ground from './coast-common.glsl'
import coast from './coast.glsl'
import aurora from './aurora.glsl'
import alpenglow from './alpenglow.glsl'
import sunshower from './sunshower.glsl'
import eclipse from './eclipse.glsl'
import * as T from 'three'
import {artwork} from './print.js'
import {picture} from './air.js'

export function skyMaterial(uniforms={},clock=false){
  return new T.ShaderMaterial({
    uniforms,depthWrite:false,toneMapped:false,
    vertexShader:`
      varying vec2 corner;
      void main(){corner=position.xy;gl_Position=vec4(corner,1.,1.);}`,
    fragmentShader:clock?'#define SKY_CLOCK\n'+skyShader.replace('// SOLAR',solar.replace('// COAST',ground+coast).replace('// SCENES',aurora+alpenglow+sunshower+eclipse)):skyShader})
}

// Linking alone leaves Metal's first draw to compile the render pipeline.
// Prime the multisampled sky alongside the other studies while the aircraft
// streams. Blank samplers keep the weather images entirely on demand.
export function previewSky(){
  const blank={value:null}
  const keys=['earth','closer','sky1','sky2','sky3','vapor','scattered','transport','midnight',
    'anvil','leaders','bankView','harbour','streetChart','approach','overcast']
  const params=Object.fromEntries(keys.map(name=>[name,blank]))
  params.probe={value:true}
  params.climate={value:new T.Vector4(1,1,1,0)}
  return new T.Mesh(new T.PlaneGeometry(2,2),skyMaterial(params,true))
}

export async function atmosphere(base,signal){
  const [far,hi] = await Promise.all(['world','horizon'].map(key=>picture(base+key+'.webp',signal,true)))
  far.wrapS=T.RepeatWrapping
  const rest=[null,null,null]
  const arrival=new T.Vector3(),since=[0,0,0]
  const uniforms={
    earth:{value:far},closer:{value:hi},
    sky1:{value:hi},sky2:{value:hi},sky3:{value:hi},arrival:{value:arrival},
    sensor:{value:new T.Matrix4()},axes:{value:new T.Matrix3()},
    vapor:{value:null},density:{value:0},origin:{value:new T.Vector3()},
    time:{value:0},dusk:{value:0}
  }
  const sky=new T.Mesh(new T.PlaneGeometry(2,2),skyMaterial(uniforms))
  sky.frustumCulled=false
  // With the quad at the far plane, early depth testing can skip cloud
  // integration behind the airframe. Glass and vapour still follow the sky.
  sky.renderOrder=9999
  function update(camera,time=0,dusk=0){
    camera.updateMatrixWorld(true)
    uniforms.sensor.value.copy(camera.projectionMatrixInverse)
    uniforms.axes.value.setFromMatrix4(camera.matrixWorld)
    uniforms.origin.value.copy(camera.position)
    uniforms.time.value=time
    uniforms.dusk.value=dusk
    const now=performance.now()
    for(let i=0;i<3;i++)if(since[i]){
      const mix=T.MathUtils.smoothstep(now-since[i],0,580)
      arrival.setComponent(i,mix)
      if(mix>=1)since[i]=0
    }
  }
  async function segment(i,renderer,fade=false){
    if(rest[i-1])return
    const res=await fetch(base+'sky-'+i+'.webp',{signal})
    if(!res.ok)throw Error('Cloud sector unavailable ('+res.status+')')
    const high=await artwork(await res.blob(),signal,0)
    if(signal.aborted){high.dispose();return}
    // Keep the new sector to one quarter the size of RGBA. Decode
    // first, then spread the three optional GPU uploads over frames.
    try{renderer.initTexture(high)}
    catch(e){high.dispose();throw e}
    rest[i-1]=high
    uniforms['sky'+i].value=high
    if(fade)since[i-1]=performance.now()
    else arrival.setComponent(i-1,1)
  }
  function dispose(){
    rest.forEach(t=>t?.dispose())
    far.dispose();hi.dispose()
    sky.removeFromParent()
    sky.geometry.dispose()
    sky.material.dispose()
  }
  return {sky,update,dispose,uniforms,segment}
}
