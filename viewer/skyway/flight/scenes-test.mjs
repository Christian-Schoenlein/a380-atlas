// Public buttons and shared links, without debug globals or renderer hooks.
// Run with FOLDER=build/flight7, then repeat with WEBKIT=1 MOBILE=1 DPR=2 GERMAN=1.
import assert from 'node:assert/strict'
import {test,home,MOBILE,REMOTE} from '../qa.mjs'

const de=!!process.env.GERMAN
const url=home+'?lang='+(de?'de':'en')
const ready=(page,name)=>page.waitForFunction(view=>document.body.dataset.ready===view&&
  !document.body.hasAttribute('aria-busy'),name,{timeout:35000})
const loaded=page=>page.waitForSelector('#skyPanel[aria-busy=false]',{state:'attached',timeout:30000})
const click=(page,selector)=>page.locator(selector)[MOBILE?'tap':'click']({timeout:9500})

await test(async({page,shot,width,height,device})=>{
  const hit=selector=>click(page,selector)
  const slider=page.locator('#skySlider')
  const value=async()=>Number(await slider.inputValue())
  const hash=()=>new URL(page.url()).hash
  const scene=async name=>{
    const checked=await page.locator('#weather [aria-checked=true]').evaluateAll(list=>list.map(x=>x.id))
    assert.deepEqual(checked,name?[name]:[])
  }
  const seek=n=>slider.evaluate((el,n)=>{
    el.value=n
    for(const ev of ['input','change'])el.dispatchEvent(new Event(ev,{bubbles:true}))
  },n)
  const select=async name=>{
    await hit('#'+name)
    await loaded(page)
    await scene(name)
    assert.ok(await page.locator('#skyRetry').isHidden())
  }
  let tiles=0
  page.on('request',req=>{if(req.url().endsWith('/mont-blanc.dem'))tiles++})
  await page.addInitScript(()=>{
    Object.defineProperty(navigator,'share',{value:async({url})=>window.shared=url})
    Object.defineProperty(navigator,'clipboard',{value:{writeText:async url=>window.shared=url}})
  })
  await page.emulateMedia({reducedMotion:'reduce'})
  await page.goto(url+'#flight',{waitUntil:'domcontentloaded'})
  await ready(page,'flight')
  await device()
  await hit('#sky')
  await loaded(page)
  assert.equal(tiles,0)
  await select('sunshower')
  assert.equal(hash(),'#flight/sunshower')
  assert.equal(await value(),950)
  await hit('[data-sky=sunrise]')
  assert.equal(hash(),'#flight/sunrise/sunshower')
  await hit('[data-sky=night]')
  await scene('')
  assert.equal(tiles,0)
  await select('alpenglow')
  assert.equal(tiles,1)
  assert.equal(hash(),'#flight/alpenglow')
  assert.equal(await value(),1093)
  await shot('mountains')
  await hit('[data-sky=night]')
  assert.equal(hash(),'#flight/night/alpenglow')
  await hit('[data-sky=day]')
  assert.equal(hash(),'#flight/day/alpenglow')
  await select('sunshower')
  assert.equal(hash(),'#flight/day/sunshower')
  await hit('[data-go=window]')
  await ready(page,'window')
  assert.equal(hash(),'#window/day/sunshower/w167')
  await shot('shower')
  if(!REMOTE){
    // After context loss the old framebuffer belongs to the lost context.
    // Leaving the wet pane must only release resources from the new one.
    const restored=await page.evaluate(async()=>{
      const canvas=document.getElementById('flight')
      const ext=canvas.getContext('webgl2').getExtension('WEBGL_lose_context')
      if(!ext)return false
      await new Promise((resolve,reject)=>{
        const timeout=setTimeout(()=>reject(Error('WebGL did not recover')),10000)
        canvas.addEventListener('webglcontextrestored',()=>{
          clearTimeout(timeout)
          requestAnimationFrame(()=>requestAnimationFrame(resolve))
        },{once:true})
        canvas.addEventListener('webglcontextlost',()=>setTimeout(()=>ext.restoreContext(),300),{once:true})
        ext.loseContext()
      })
      return true
    })
    if(restored)await shot('wet-glass-restored')
  }
  await select('alpenglow')
  await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))))
  assert.equal(await page.evaluate(()=>document.getElementById('flight').getContext('webgl2').getError()),0)
  assert.equal(tiles,1,'reuse the chart')
  await select('eclipse')
  assert.equal(hash(),'#window/eclipse/p300/w167')
  assert.equal(await value(),300)
  assert.equal(await slider.getAttribute('aria-label'),de?'Phase der Sonnenfinsternis':'Eclipse phase')
  assert.equal(await slider.getAttribute('max'),'1000')
  await seek(500)
  assert.equal(await slider.getAttribute('aria-valuetext'),'50%')
  await shot('totality')
  await hit('#menu')
  await hit('#share')
  await page.waitForFunction(()=>window.shared)
  const link=await page.evaluate(()=>window.shared)
  assert.equal(new URL(link).hash,'#window/eclipse/p500/w167')
  await page.goto('about:blank')
  await page.goto(link,{waitUntil:'domcontentloaded'})
  await ready(page,'window')
  await loaded(page)
  await hit('#sky')
  await scene('eclipse')
  assert.equal(await value(),500)
  // Even a paused flight can call the pause listener while changing seats.
  // Restoring a new pane must not overwrite it with the previous fragment.
  for(const [phase,pane] of [[315,91],[480,0],[610,201],[500,167]]){
    const href='#window/eclipse/p'+phase+'/w'+pane
    await page.evaluate(h=>location.hash=h,href)
    await page.waitForFunction(p=>document.getElementById('skySlider').valueAsNumber===p,phase,{timeout:4000})
    await ready(page,'window')
    assert.equal(hash(),href)
  }
  for(const view of ['cutaway','assembly','flight']){
    await hit('[data-go='+view+']')
    await ready(page,view)
    assert.equal(hash(),'#'+view+'/eclipse/p500')
    await shot('eclipse-'+view)
  }
  await seek(978)
  await hit('#skyPlay')
  // The range rounds to 1000 from 99.95% onwards. The share link is
  // committed when playback actually ends, sometimes one frame later.
  const replay=de?'Sonnenfinsternis wiederholen':'Replay eclipse'
  await page.waitForFunction(label=>document.getElementById('skyPlay').getAttribute('aria-label')===label,
    replay,{timeout:4000})
  assert.equal(await value(),1000)
  assert.equal(hash(),'#flight/eclipse/p1000')
  await hit('#skyPlay')
  assert.equal(hash(),'#flight/eclipse')
  await page.waitForFunction(()=>Number(document.getElementById('skySlider').value)<200)
  await hit('#wind')
  const held=await value()
  assert.equal(hash(),'#flight/eclipse/p'+held)
  await page.waitForTimeout(233)
  assert.equal(await value(),held)
  await hit('#wind')
  assert.equal(hash(),'#flight/eclipse')
  await page.waitForFunction(n=>Number(document.getElementById('skySlider').value)>n+5,held)
  await hit('#skyPlay')
  assert.equal(hash(),'#flight/eclipse/p'+await value())
  await hit('[data-sky=sunset]')
  assert.equal(hash(),'#flight/sunset')
  assert.equal(await value(),1080)
  assert.equal(await slider.getAttribute('max'),'1439')
  await scene('')
  await hit('#skyReset')
  assert.equal(hash(),'#flight')
  assert.equal(await value(),1035)
  console.log('Scenes passed',de?'DE':'EN',width,height,'lazy relief, time, modes, links, pane, pause, replay and reset')
})

// Recover from an interrupted chart without reloading the aircraft. A late
// chart must not steal focus or change the weather after the visitor moves on.
if(!REMOTE)await test(async({page})=>{
  await page.emulateMedia({reducedMotion:'reduce'})
  await page.addInitScript(()=>{
    const get=window.fetch
    window.attempts=0
    window.fetch=(url,...args)=>{
      if(!String(url).endsWith('/mont-blanc.dem'))return get(url,...args)
      if(++window.attempts===1)return Promise.reject(Error('offline'))
      if(window.attempts===2)return new Promise(resolve=>window.release=()=>resolve(get(url,...args)))
      return get(url,...args)
    }
  })
  await page.goto(url+'#flight/alpenglow',{waitUntil:'domcontentloaded'})
  await ready(page,'flight')
  await click(page,'#skyRetry')
  await page.waitForFunction(()=>!!window.release)
  await click(page,'#sunshower')
  await loaded(page)
  await page.evaluate(()=>window.release())
  await page.waitForTimeout(710)
  assert.equal(new URL(page.url()).hash,'#flight/sunshower')
  assert.ok(await page.locator('#skyRetry').isHidden())
  await click(page,'#alpenglow')
  await loaded(page)
  assert.equal(await page.evaluate(()=>window.attempts),2)
  assert.ok(await page.locator('#skyRetry').isHidden())
  assert.equal(new URL(page.url()).hash,'#flight/alpenglow')
  console.log('Relief retry, change of mind and cache reuse passed')
})
