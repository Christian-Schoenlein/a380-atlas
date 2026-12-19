import * as T from 'three'
import density from './condensate.glsl'
import scattering from './scattering.glsl'

const vertexShader=`
  varying vec2 corner;
  void main(){
    corner=position.xy;
    gl_Position=vec4(corner,0.,1.);
  }`

// Precompute the expensive light paths through the 3D noise just once.
// The open sky needs many more pixels than the aircraft, so its smooth
// scattering term is integrated at reduced resolution. Keep the sky,
// silhouette and airframe's own depth-dependent view at native resolution.
export function cloudBank({renderer,uniforms,skin,touch}){
  const layers=touch?48:64,size=touch?112:160
  const volume=new T.WebGL3DRenderTarget(size,size,layers,{
    depthBuffer:false,magFilter:T.LinearFilter,minFilter:T.LinearFilter})
  const view=new T.WebGLRenderTarget(1,1,{depthBuffer:false})
  const geometry=new T.PlaneGeometry(2,2)
  const height={value:0}
  const create=(source,inputs)=>new T.ShaderMaterial({
    depthTest:false,depthWrite:false,uniforms:inputs,vertexShader,fragmentShader:source})
  const bake=create(density,{height,vapor:uniforms.vapor})
  const aerial=create(`
    #define BANK_STEPS ${touch?48:72}
    uniform vec4 phenomena;
    uniform mat4 sensor;
    uniform mat3 axes;
    uniform vec3 origin,sunDirection;
    varying vec2 corner;
    ${scattering}
    void main(){
      vec3 ray=normalize(axes*(sensor*vec4(corner,0.,1.)).xyz);
      vec4 fog=integrateBank(origin,ray,sunDirection,900.);
      gl_FragColor=vec4(sqrt(clamp(fog.rgb*.5,.0,1.)),fog.a);
    }`,{...skin,sensor:uniforms.sensor,axes:uniforms.axes,origin:uniforms.origin})
  const scene=new T.Scene(),quad=new T.Mesh(geometry,bake),camera=new T.Camera()
  quad.frustumCulled=false
  scene.add(quad)
  skin.moisture.value=volume.texture
  const plane=renderer.domElement
  let baked=false
  function render(){
    uniforms.bankView.value=view.texture
    const saved=renderer.getRenderTarget()
    try{
      if(!baked){
        quad.material=bake
        for(let i=0;i<layers;i++){
          height.value=(i+.5)*74/layers-54
          renderer.setRenderTarget(volume,i)
          renderer.render(scene,camera)
        }
        baked=true
      }
      const scale=Math.min(.57,Math.sqrt((touch?142000:334000)/(plane.width*plane.height)))
      view.setSize(Math.ceil(plane.width*scale),Math.ceil(plane.height*scale))
      quad.material=aerial
      renderer.setRenderTarget(view)
      renderer.render(scene,camera)
    }finally{renderer.setRenderTarget(saved)}
  }
  function dispose(){
    volume.dispose()
    view.dispose()
    geometry.dispose()
    bake.dispose()
    aerial.dispose()
    skin.moisture.value=uniforms.bankView.value=null
  }
  return {render,dispose,restore(){baked=false}}
}
