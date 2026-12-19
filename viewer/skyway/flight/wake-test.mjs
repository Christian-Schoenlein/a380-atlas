// Cross the axis of each engine from astern, including the moment the
// eye enters its volume. A ray pointing directly down the jet must not
// erase the entire trail. Use TEST=1, with and without WEBKIT=1.
import assert from 'node:assert/strict'
import {test,home} from '../qa.mjs'

await test(async({page})=>{
  await page.emulateMedia({reducedMotion:'reduce'})
  await page.goto(home+'#flight/day',{waitUntil:'domcontentloaded'})
  await page.waitForFunction(()=>window.flightQA?.player?.stage.clock.custom===1&&
    !document.body.hasAttribute('aria-busy'))
  const checks=await page.evaluate(()=>{
    const {renderer:r,subject,camera}=flightQA.player.stage
    const scene=subject.parent
    const trails=scene.children.find(o=>o.getObjectByName('Trail 1'))
    for(const o of scene.children)o.visible=o===trails
    const eye=camera.clone(),gl=r.getContext()
    const w=260,h=158,pixels=new Uint8Array(w*h*4)
    r.setViewport(0,0,w/r.getPixelRatio(),h/r.getPixelRatio())
    r.setClearColor(0,1)
    eye.clearViewOffset()
    eye.fov=36;eye.aspect=w/h;eye.near=7.6;eye.far=540
    eye.updateProjectionMatrix()
    const checks=[]
    for(const trail of trails.children){
      for(const o of trails.children)o.visible=o===trail
      const {basis,outlet}=trail.material.uniforms
      const local=(x,y)=>outlet.value.clone().set(x,y,0).applyMatrix3(basis.value.clone().transpose())
      const energy=[]
      for(let i=-16;i<=16;i++){
        eye.position.copy(outlet.value).add(local(116,i))
        eye.lookAt(outlet.value)
        r.render(scene,eye)
        gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,pixels)
        let sum=0
        for(let j=0;j<pixels.length;j+=4)sum+=pixels[j]+pixels[j+1]+pixels[j+2]
        energy.push(Math.round(sum/255/3))
      }
      const steps=energy.slice(1).map((v,i)=>Math.abs(v-energy[i])/Math.max(1,v,energy[i]))
      checks.push({name:trail.name,energy,step:Math.max(...steps),error:gl.getError()})
    }
    return checks
  })
  console.log(JSON.stringify(checks))
  assert.equal(checks.length,4)
  for(const sample of checks){
    assert.equal(sample.error,0)
    assert.ok(Math.min(...sample.energy)>20,sample.name+' disappeared')
    assert.ok(sample.step<.39,sample.name+' jumped in one metre')
  }
})
