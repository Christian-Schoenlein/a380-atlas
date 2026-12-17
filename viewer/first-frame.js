// Some Vulkan drivers replace the very first context just after creation.
// Confirm a real GPU submission before building targets that hold light.
// No blocking finish, readback or extra graphics context is needed.
export function firstFrame(gl){
  return new Promise((resolve,reject)=>{
    const canvas=gl.canvas
    let token,frame,timer
    function close(){
      cancelAnimationFrame(frame)
      clearTimeout(timer)
      canvas.removeEventListener('webglcontextlost',lost)
      canvas.removeEventListener('webglcontextrestored',ready)
    }
    function ready(){
      close()
      resolve()
    }
    function lost(event){
      event.preventDefault()
      cancelAnimationFrame(frame)
      if(!timer)timer=setTimeout(()=>{
        close()
        reject(new Error('WebGL did not restore the drawing buffer.'))
      },6000)
    }
    function confirm(){
      if(gl.isContextLost())return
      if(token&&gl.clientWaitSync(token,0,0)===gl.TIMEOUT_EXPIRED){
        frame=requestAnimationFrame(confirm)
        return
      }
      if(token)gl.deleteSync(token)
      // Let the browser composite the initial canvas before trusting it.
      if(!gl.isContextLost())frame=requestAnimationFrame(()=>{
        if(!gl.isContextLost())ready()
      })
    }
    canvas.addEventListener('webglcontextlost',lost)
    canvas.addEventListener('webglcontextrestored',ready)
    token=gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE,0)
    gl.flush()
    frame=requestAnimationFrame(confirm)
  })
}
