// Run against a TEST=1 build. The Sky controls, flight clock and window
// geometry are real. Advance the clock explicitly to sample the same six
// discharges on a desktop and a phone-sized screen.
import assert from 'node:assert/strict'
import {test,home} from '../qa.mjs'

await test(async({page})=>{
  await page.emulateMedia({reducedMotion:'reduce'})
  let attempts=0
  await page.route('**/cells.webp',route=>++attempts===1?
    route.fulfill({contentType:'image/webp',body:'incomplete'}):route.fallback())
  await page.goto(home+'#flight/day',{waitUntil:'domcontentloaded'})
  await page.waitForFunction(()=>window.flightQA?.player?.stage&&document.body.dataset.ready==='flight')
  await page.evaluate(()=>{
    window.stormView=()=>{
      const player=flightQA.player,stage=player.stage,scene=stage.subject.parent
      const u=scene.children.find(o=>o.renderOrder===9999).material.uniforms
      return {player,stage,scene,u}
    }
  })
  await page.waitForFunction(()=>stormView().u.climate?.value.x===1)
  assert.equal(attempts,0)
  await page.evaluate(()=>{location.hash='flight/night/storm'})
  await page.waitForFunction(()=>stormView().u.climate.value.y===1)
  assert.equal(attempts,1)
  assert.deepEqual(await page.evaluate(()=>{
    const {player,stage,u}=stormView()
    stage.clock.advance(2.1,true,true,false)
    stage.draw(player.view,2.1,{held:true})
    return [u.climate.value.w,u.stormDepth.value]
  }),[0,0],'Reduced motion must suppress flashes, even with missing relief')
  await page.evaluate(()=>{location.hash='flight/night/clouds'})
  await page.waitForFunction(()=>stormView().u.bank.value.z>.01)
  assert.ok(await page.evaluate(()=>stormView().u.bankView.value.isRenderTargetTexture))
  await page.evaluate(()=>{location.hash='window/night/storm/w91'})
  await page.waitForFunction(()=>{
    const {player,u}=stormView()
    return document.body.dataset.ready==='window'&&player.view.seat?.index===91&&u.stormDepth.value===1
  })
  assert.equal(attempts,2,'Retry after a failed decode')
  const result=await page.evaluate(()=>{
    const {player,stage,u,scene}=stormView(),{camera,renderer}=stage
    const {view}=player,gl=renderer.getContext(),w=gl.drawingBufferWidth,h=gl.drawingBufferHeight
    const photo=new Uint8Array(w*h*4)
    function bright(){
      renderer.render(scene,camera)
      gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,photo)
      let n=0
      for(let j=0;j<photo.length;j+=4)
        if(photo[j]>192&&photo[j+1]>196&&photo[j+2]>216)n++
      return n
    }
    const frames=[]
    let last=0
    function expose(t){
      stage.clock.advance(t-last,true,true,false,Math.sign(view.seat.y))
      stage.draw(view,t,{held:true})
      last=t
      return u.climate.value.w
    }
    // Only the synchronous test frames ignore the OS preference. The
    // flight remains paused before and after the measurements.
    const proto=MediaQueryList.prototype
    const rule=Object.getOwnPropertyDescriptor(proto,'matches')
    Object.defineProperty(proto,'matches',{get(){return false},configurable:true})
    try{
      let peak=2.1
      for(let i=0;i<6;i++){
        expose(peak-.325)
        const origin=u.strike.value.clone()
        const power=expose(peak)
        const lit=bright()
        const stood=origin.distanceTo(u.strike.value)
        u.climate.value.w=0
        const quiet=bright()
        const tail=expose(peak+.954)
        frames.push({power,stood,lit:lit-quiet,tail})
        peak=last+3.6+3.9*(.5+.5*Math.sin(52.62*(i+1)))
      }
    }finally{
      Object.defineProperty(proto,'matches',rule)
    }
    return {frames,w,h,depth:u.bankView.value===u.cells.value,error:gl.getError()}
  })
  console.log(result)
  assert.ok(result.depth)
  assert.equal(result.error,0)
  for(const sample of result.frames){
    assert.equal(sample.stood,0,'The bolt moved during the discharge')
    assert.ok(sample.power>.9&&sample.power<=1&&sample.tail===0,'Unexpected flash timing')
    assert.ok(sample.lit>8&&sample.lit<result.w*result.h*.1,'Hidden bolt or full-frame flash')
  }
  await page.evaluate(()=>{location.hash='window/night/clouds/w91'})
  await page.waitForFunction(()=>stormView().u.bank.value.z>.01)
  assert.ok(await page.evaluate(()=>stormView().u.bankView.value.isRenderTargetTexture),
    'The bank did not reclaim its texture after the storm')
})
