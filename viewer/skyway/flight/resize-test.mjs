// Sample the image on the exact frame that changes the WebGL drawing buffer.
// Waiting for a screenshot on the following frame can hide a one-frame flash.
import assert from 'node:assert/strict'
import {home,test} from '../qa.mjs'

await test(async({page,width,height})=>{
  await page.addInitScript(()=>{
    // Give the adaptive renderer predictable 30 Hz and 60 Hz frame intervals.
    // Leave the native callbacks and browser paints in place.
    const raf=window.requestAnimationFrame.bind(window)
    let last,clock
    window.hz=30
    window.requestAnimationFrame=fn=>raf(stamp=>{
      if(stamp!==last){
        clock=last===undefined?stamp:clock+1000/window.hz
        last=stamp
      }
      fn(clock)
    })
    window.resizes=[]
    document.addEventListener('DOMContentLoaded',()=>{
      const canvas=document.getElementById('flight')
      const probe=document.createElement('canvas')
      probe.width=probe.height=12
      const ctx=probe.getContext('2d',{willReadFrequently:true})
      new MutationObserver(()=>{
        const view=document.body.dataset.ready
        if(view!=='home'&&view!=='tour')return
        ctx.drawImage(canvas,0,0,12,12)
        const pixels=ctx.getImageData(0,0,12,12).data
        let lit=0
        for(let i=0;i<pixels.length;i+=4)if(pixels[i+1]>60)lit++
        resizes.push({view,width:canvas.width,height:canvas.height,lit})
      }).observe(canvas,{attributes:true,attributeFilter:['width','height']})
    })
  })
  await page.goto(home,{waitUntil:'domcontentloaded'})
  await page.waitForFunction(()=>document.body.dataset.ready==='home')
  const initial=await page.locator('#flight').evaluate(c=>c.width)
  await page.waitForFunction(w=>resizes.some(r=>r.width<w*.75),initial)
  await page.evaluate(()=>window.hz=60)
  await page.waitForFunction(()=>resizes.at(-1).width>resizes.at(-2).width)
  await page.locator('#cruise').click()
  const before=await page.evaluate(()=>resizes.length)
  await page.setViewportSize({width:height,height:width})
  await page.waitForFunction(n=>resizes.length>n,before)
  // The next drop in resolution lands during the opening camera move.
  await page.evaluate(()=>window.hz=30)
  await page.locator('#explore').click()
  await page.waitForFunction(()=>resizes.some(r=>r.view==='tour'))
  const changes=await page.evaluate(()=>resizes)
  const blank=changes.filter(r=>r.lit<=12)
  assert.deepEqual(blank,[],'Empty aircraft frames: '+JSON.stringify(blank))
  console.log('Aircraft visible across',changes.length,'buffer resizes')
})
