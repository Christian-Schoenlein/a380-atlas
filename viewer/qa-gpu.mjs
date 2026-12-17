// Run the same offline viewer and shaders on Metal or headless Vulkan.
// Only the test browser needs these switches. Readers open a plain local file.
export const gpuFlags=process.platform==='linux'?
  ['--enable-gpu','--use-gl=angle','--use-angle=vulkan','--disable-vulkan-surface','--enable-features=Vulkan','--ozone-platform=headless']:
  process.platform==='darwin'?['--enable-gpu','--use-angle=metal']:['--enable-gpu']

export async function device(page,canvasId=null){
  const info=await page.evaluate(target=>{
    const canvas=target?document.getElementById(target):document.createElement('canvas')
    const gl=canvas?.getContext('webgl2')
    if(!gl)return null
    const id=gl.getExtension('WEBGL_debug_renderer_info')
    const result={renderer:id?gl.getParameter(id.UNMASKED_RENDERER_WEBGL):gl.getParameter(gl.RENDERER),
      hdr:!!gl.getExtension('EXT_color_buffer_float'),textures:gl.getParameter(gl.MAX_TEXTURE_IMAGE_UNITS)}
    if(!target)gl.getExtension('WEBGL_lose_context')?.loseContext()
    return result
  },canvasId)
  if(!info)throw new Error('No WebGL 2 context')
  if(process.env.REQUIRE_GPU&&(!info.hdr||!info.renderer.includes(process.env.REQUIRE_GPU)))
    throw new Error('Unexpected graphics path '+JSON.stringify(info))
  console.log('Graphics',info.renderer,info.hdr?'HDR':'SDR')
  return info
}
