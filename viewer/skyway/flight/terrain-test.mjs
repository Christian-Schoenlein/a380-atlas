// Run against a TEST=1 build. For the phone case, use
// WEBKIT=1 MOBILE=1 SIZE=430x716 DPR=3 and set FOLDER to that build.
import assert from 'node:assert/strict'
import {test,home} from '../qa.mjs'

await test(async({page,device})=>{
  await page.emulateMedia({reducedMotion:'reduce'})
  await page.goto(home+'#flight/alpenglow',{waitUntil:'domcontentloaded'})
  await page.waitForFunction(()=>document.body.dataset.ready==='flight'&&
    !document.body.hasAttribute('aria-busy')&&window.flightQA?.player?.stage.clock.views.alpine===1)
  await device()
  const counts=await page.evaluate(async()=>{
    const player=flightQA.player
    const {subject,renderer,camera}=player.stage
    const scene=subject.parent
    const gl=renderer.getContext()
    // Look steeply down into the valley, well inside the terrain boundary.
    // Replace the sky with green so even a single uncovered MSAA sample
    // shows up. Leave the actual terrain geometry and shaders untouched.
    const others=scene.children.filter(o=>!o.material?.uniforms?.terrain)
    const w=gl.drawingBufferWidth,h=Math.floor(gl.drawingBufferHeight*.55)
    const rgba=new Uint8Array(w*h*4)
    const holes=[]
    let yaw=0,alt=0
    for(let i=0;i<32;i++){
      const nextYaw=-.15+i*.193,nextAlt=.67-.084*Math.cos(i*.53)
      player.manipulate((nextYaw-yaw)/4.25,(nextAlt-alt)/3.48)
      yaw=nextYaw;alt=nextAlt
      await new Promise(resolve=>requestAnimationFrame(resolve))
      const shown=others.filter(o=>o.visible)
      for(const object of shown)object.visible=false
      renderer.setClearColor(0x00ff00,1)
      renderer.render(scene,camera)
      gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,rgba)
      for(const object of shown)object.visible=true
      let missed=0
      for(let j=0;j<rgba.length;j+=4)
        if(rgba[j+1]>Math.max(rgba[j],rgba[j+2])+24)missed++
      holes.push(missed)
    }
    return {holes,error:gl.getError()}
  })
  assert.equal(counts.error,0)
  const bad=counts.holes.filter(n=>n>0)
  console.log(counts.holes.length,'angles,',bad.length,'with gaps,',Math.max(...counts.holes),'pixels worst case')
  assert.equal(bad.length,0,'Sky visible through the valley floor')
})
