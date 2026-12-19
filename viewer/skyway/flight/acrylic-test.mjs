// Window reflections are optional, shared by four cabins, and must never
// hold up a flight or cover the passenger's view on a failed download.
import assert from 'node:assert/strict'
import {test,home} from '../qa.mjs'

await test(async({page})=>{
  await page.emulateMedia({reducedMotion:'reduce'})
  let loads=0
  await page.route('**/air/cabin-glass.webp*',route=>++loads===1?
    route.fulfill({contentType:'image/webp',body:'truncated'}):route.fallback())
  await page.goto(home+'#flight/day',{waitUntil:'domcontentloaded'})
  await page.waitForFunction(()=>window.flightQA?.player?.stage&&document.body.dataset.ready==='flight')
  assert.equal(loads,0)
  async function visit(i){
    await page.evaluate(i=>{location.hash='window/night/w'+i},i)
    await page.waitForFunction(i=>document.body.dataset.ready==='window'&&
      flightQA.player.view.seat?.index===i&&!document.body.hasAttribute('aria-busy'),i)
  }
  await page.evaluate(()=>{
    window.pane=()=>flightQA.player.stage.subject.parent.getObjectByName('Scratch pane').material.uniforms
  })
  const fail=page.waitForResponse(r=>r.url().includes('cabin-glass.webp'))
  await visit(167)
  await fail
  await page.waitForTimeout(300)
  assert.equal(loads,1)
  assert.deepEqual(await page.evaluate(()=>[pane().cabinRow.value,pane().cabinView.value]),[-1,null])
  for(const [index,row] of [[26,0],[104,1],[91,2],[56,3],[157,3],[167,2],[98,0]]){
    await visit(index)
    await page.waitForFunction(row=>pane().cabinRow.value===row&&pane().cabinLight.value===1,row)
    const result=await page.evaluate(()=>{
      const {stage,view}=flightQA.player
      const {renderer}=stage
      const scene=stage.subject.parent
      const scratch=pane(),outer=scene.getObjectByName('Pressure pane').material.uniforms
      const gl=renderer.getContext(),w=gl.drawingBufferWidth,h=gl.drawingBufferHeight
      function draw(amount){
        scratch.cabinLight.value=amount
        renderer.render(scene,stage.camera)
        const pixels=new Uint8Array(w*h*4)
        gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,pixels)
        return pixels
      }
      stage.draw(view,0,{held:true})
      const before=draw(0),after=draw(1)
      let visible=0,strong=0
      for(let i=0;i<after.length;i+=4){
        const change=Math.max(...[0,1,2].map(c=>Math.abs(before[i+c]-after[i+c])))
        if(change>1)visible++
        if(change>64)strong++
      }
      return {layers:[outer.layer.value,scratch.layer.value],shared:scratch.cabinView.value===outer.cabinView.value,
        visible:visible/(w*h),strong:strong/(w*h),error:gl.getError()}
    })
    assert.deepEqual(result.layers,[0,1])
    assert.equal(result.shared,true)
    assert.equal(result.error,0)
    assert.ok(result.visible>.01,'Missing cabin reflections at '+index)
    assert.ok(result.strong<.002,'Reflection obscures the view at '+index)
    console.log(index,row,result.visible,result.strong)
  }
  assert.equal(loads,2)
})
