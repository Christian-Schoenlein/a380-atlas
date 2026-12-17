import * as T from 'three'

// Link the display and reprojection passes during the first asset transfer.
// On Safari a completed parallel link can still leave hundreds of ms of
// uniform reflection to the first camera gesture. Resolve each layout before
// that gesture. The shader code, HDR formats and AA sampling stay identical.
export function warmDisplay(finish) {
  const r=finish.r
  if(window.LIGHT_TUNE?.warmDisplay===false||!r.extensions.has('KHR_parallel_shader_compile'))return
  const queue=new T.Group(),previous=r.getRenderTarget()
  const shaders=[finish.direct]
  if(finish.count>1){
    if(window.LIGHT_TUNE?.tracking!==false)shaders.push(finish.tracking.post)
    shaders.push(finish.show)
  }
  for(const shader of shaders)queue.add(new T.Mesh(finish.quad.geometry,shader))
  let links
  try{
    r.setRenderTarget(null)
    links=[r.compileAsync(queue,finish.camera,finish.scene)]
    if(finish.count>1){
      r.setRenderTarget(finish.target)
      const add=new T.Mesh(finish.quad.geometry,finish.add)
      links.push(r.compileAsync(add,finish.camera,finish.scene))
      shaders.push(finish.add)
    }
  }finally{r.setRenderTarget(previous)}
  Promise.all(links).then(async()=>{
    const seen=new Set()
    for(const shader of shaders){
      const program=r.properties.get(shader).currentProgram
      if(!program||seen.has(program)||r.getContext().isContextLost())continue
      seen.add(program)
      program.getUniforms()
      await new Promise(resolve=>requestAnimationFrame(resolve))
    }
  }).catch(()=>{}) // A restored context recompiles these on demand.
}
