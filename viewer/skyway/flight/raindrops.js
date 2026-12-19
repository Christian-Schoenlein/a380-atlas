import * as T from 'three'
import fragmentShader from './raindrops.glsl'

// Reuse the curved pressure pane geometry at the outer skin. Depth testing
// against the original cabin pass clips the drops to the visible opening.
export function wetGlass(frame,geometry,weather){
  const scene=new T.Scene()
  const size=new T.Vector2()
  const uniforms={weather,glassSize:{value:size},before:{value:null},vapor:{value:null},
    seconds:{value:0},side:{value:1},amount:{value:0}}
  const material=new T.ShaderMaterial({
    uniforms,depthWrite:false,transparent:true,side:T.DoubleSide,forceSinglePass:true,
    vertexShader:`
      varying vec2 uvLocal;
      void main(){
        uvLocal=position.xz;
        gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
      }`,
    fragmentShader
  })
  const pane=new T.Mesh(geometry,material)
  pane.frustumCulled=pane.matrixAutoUpdate=false
  scene.add(pane)

  function draw(renderer,camera,time,amount,vapor){
    const {width,height}=renderer.domElement
    if(width!==size.x||height!==size.y){
      uniforms.before.value?.dispose()
      size.set(width,height)
      const image=new T.FramebufferTexture(width,height)
      image.minFilter=image.magFilter=T.LinearFilter
      uniforms.before.value=image
    }
    // Three skips the bind if the texture is already on unit 0. Copies
    // still require that unit to be active after a multi-sampler shader.
    renderer.state.activeTexture(renderer.getContext().TEXTURE0)
    renderer.copyFramebufferToTexture(uniforms.before.value)
    pane.matrix.copy(frame.matrixWorld)
    pane.matrixWorldNeedsUpdate=true
    // Local +X always points aft, but projects left on the port side.
    uniforms.side.value=Math.sign(frame.position.y)
    uniforms.vapor.value=vapor
    uniforms.seconds.value=time
    uniforms.amount.value=amount
    const clear=renderer.autoClear,reset=renderer.info.autoReset
    renderer.autoClear=renderer.info.autoReset=false
    try{renderer.render(scene,camera)}
    finally{renderer.autoClear=clear;renderer.info.autoReset=reset}
  }
  function dispose(){
    uniforms.before.value?.dispose()
    material.dispose()
  }
  return {draw,dispose}
}
