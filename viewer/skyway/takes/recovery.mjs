// Exercise a real loss, restoration, and replacement with the film player.
// The same two selections and scrub position must survive each path.
import assert from 'node:assert/strict'
import {home,test,WEBKIT} from '../qa.mjs'

await test(async({page,shot,width,height})=>{
  const address=home+'takes.html?take=0&with=3&focus=1'
  await page.goto(address)
  const mode=key=>page.waitForSelector('#stage[data-mode="'+key+'"]',{timeout:35000})
  const seconds=()=>page.inputValue('#seek')
  const still=async()=>{
    assert.equal(await page.getAttribute('#play','aria-label'),'Play')
    assert.equal(await seconds(),'2220')
    assert.equal(await page.getAttribute('#watch','href'),'./?take=3#tour')
    assert.equal(await page.getAttribute('#left','aria-pressed'),'false')
    assert.equal(await page.getAttribute('#right','aria-pressed'),'true')
  }
  await mode('live')
  await page.waitForTimeout(475)
  await still()
  await shot('reduced')
  const original=await page.locator('#stage').boundingBox()
  await page.setViewportSize({width:height,height:width})
  await page.waitForTimeout(355)
  await still()
  assert.notEqual((await page.locator('#stage').boundingBox()).width,original.width)
  await shot('rotated')
  await page.setViewportSize({width,height})
  await page.waitForTimeout(220)
  if(!WEBKIT){
    const lose=async()=>{
      await page.evaluate(()=>{
        window.testLoss=document.querySelector('#sky').getContext('webgl2').getExtension('WEBGL_lose_context')
        window.testLoss.loseContext()
      })
      await page.waitForSelector('#status:not([hidden])')
      await still()
    }
    await lose()
    await page.evaluate(()=>window.testLoss.restoreContext())
    await page.waitForSelector('#status[hidden]',{state:'attached',timeout:3300})
    await mode('live')
    await page.waitForTimeout(440)
    await shot('restored')
    await still()
    await lose()
    await mode('film')
    await still()
  }
  const checkFilm=async()=>{
    await mode('film')
    await page.waitForFunction(()=>document.querySelectorAll('video').length===2&&
      [...document.querySelectorAll('video')].every(v=>v.paused&&!v.seeking&&v.readyState>=2&&Math.abs(v.currentTime-2.22)<.015))
    await still()
    await page.click('#play')
    await page.waitForFunction(()=>[...document.querySelectorAll('video')].every(v=>!v.paused&&v.currentTime>2.65))
    await page.click('#play')
    await page.waitForFunction(()=>[...document.querySelectorAll('video')].every(v=>
      v.paused&&!v.seeking&&Math.abs(v.currentTime-document.querySelector('#seek').value/1000)<.015))
  }
  if(!WEBKIT)await checkFilm()
  await page.addInitScript(()=>Object.defineProperty(window,'WebGL2RenderingContext',{value:undefined}))
  await page.goto(address)
  await checkFilm()
  await shot('film')
  console.log('Reduced motion, resize, '+(WEBKIT?'':'WebGL recovery, ')+ 'fallback timing and playback passed')
},{reducedMotion:'reduce'})
