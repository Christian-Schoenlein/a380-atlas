// Production bundle, using the same public controls as a visitor. Run with
// FOLDER=build/flight7 and repeat with WEBKIT=1 MOBILE=1 DPR=2 GERMAN=1.
import assert from 'node:assert/strict'
import {PerspectiveCamera,Vector3} from 'three'
import {test,home,MOBILE} from '../qa.mjs'
import {flying,pose} from './director.js'

const de=!!process.env.GERMAN
const url=home+'?lang='+(de?'de':'en')
await test(async({page,shot,width,height,device})=>{
  const ready=name=>page.waitForFunction(view=>document.body.dataset.ready===view&&
    !document.body.hasAttribute('aria-busy'),name,{timeout:35000})
  const hit=selector=>page.locator(selector)[MOBILE?'tap':'click']({timeout:9500})
  const mode=async view=>{
    const button='[data-go='+view+']'
    await hit(button)
    await ready(view)
    assert.equal(await page.locator(button).getAttribute('aria-pressed'),'true')
  }
  const hash=()=>new URL(page.url()).hash
  const settle=()=>page.waitForSelector('#skyPanel[aria-busy=false]',{state:'attached',timeout:30000})
  const checked=()=>page.locator('#weather [aria-checked=true]').evaluateAll(list=>list.map(x=>x.id))
  const art=[]
  page.on('request',req=>{
    if(/\/air\/[^/]+-card\.webp$/.test(req.url()))art.push(req.url())
  })
  await page.addInitScript(()=>{
    Object.defineProperty(navigator,'share',{value:async({url})=>window.shared=url})
    Object.defineProperty(navigator,'clipboard',{value:{writeText:async url=>window.shared=url}})
  })
  await page.emulateMedia({reducedMotion:'reduce'})
  await page.goto(url+'#flight',{waitUntil:'domcontentloaded'})
  await ready('flight')
  await device()
  assert.equal(art.length,0)
  assert.equal(await page.locator('[data-go=window]').innerText(),de?'Fenster':'Window')
  await mode('window')
  await settle()
  assert.equal(hash(),'#window/sunset/w167')
  await shot('wing')
  await mode('flight')
  assert.equal(hash(),'#flight/sunset')
  // Project a real lower-deck pane into the initial passenger-side view.
  // This catches accidentally hitting the upper deck or the far skin.
  const camera=new PerspectiveCamera(50,width/height)
  pose(camera,{...flying(camera.aspect),alt:.098})
  const p=new Vector3(26.4899,3.5491,6.187).project(camera)
  await page[MOBILE?'touchscreen':'mouse'][MOBILE?'tap':'click']((p.x+1)*width/2,(1-p.y)*height/2)
  await ready('window')
  assert.equal(hash(),'#window/sunset/w123')
  await page.keyboard.press('ArrowUp')
  await page.keyboard.press('=')
  assert.ok(await page.locator('#reset').isVisible())
  await hit('#reset')
  assert.ok(await page.locator('#reset').isHidden())
  await hit('#sky')
  assert.deepEqual(await page.locator('#weather button').allInnerTexts(),
    de?['Wolkenflug','Polarnacht','Gewitter','Alpenglühen','Sonnenregen','Sonnenfinsternis']:
      ['Cloud break','Polar night','Thunderstorm','Alpenglow','Sunshower','Total eclipse'])
  await hit('#clouds')
  assert.equal(hash(),'#window/sunset/clouds/w123')
  assert.deepEqual(await checked(),['clouds'])
  await shot('window-clouds')
  await hit('#polar')
  assert.equal(hash(),'#window/night/polar/w123')
  assert.deepEqual(await checked(),['polar'])
  assert.ok(await page.locator('#stormSound').isHidden())
  await shot('window-polar')
  for(const view of ['flight','window','cutaway','assembly','flight']){
    await mode(view)
    assert.equal(hash(),'#'+view+'/night/polar'+(view==='window'?'/w123':''))
    assert.ok(await page.locator('#skyPanel').isVisible())
    if(view==='flight')await shot('polar')
  }
  await hit('[data-sky=day]')
  assert.deepEqual(await checked(),[])
  await hit('#clouds')
  assert.equal(hash(),'#flight/day/clouds')
  await hit('#clouds')
  assert.equal(hash(),'#flight/day')
  await hit('#storm')
  assert.deepEqual(await checked(),['storm'])
  assert.ok(await page.locator('#stormSound').isVisible())
  await hit('#polar')
  assert.ok(await page.locator('#stormSound').isHidden())
  await hit('#clouds')
  assert.equal(hash(),'#flight/sunset/clouds')
  await shot('cloud-break')
  await mode('window')
  await hit('#menu')
  await hit('#share')
  await page.waitForFunction(()=>window.shared)
  const link=await page.evaluate(()=>window.shared)
  assert.equal(new URL(link).hash,'#window/sunset/clouds/w123')
  await page.goto('about:blank')
  await page.goto(link,{waitUntil:'domcontentloaded'})
  await ready('window')
  await settle()
  await hit('#sky')
  assert.deepEqual(await checked(),['clouds'])
  assert.equal(await page.locator('#skySlider').inputValue(),'1080')
  await hit('#skyReset')
  assert.equal(hash(),'#window/original/w123')
  assert.deepEqual(await checked(),[])
  await page.evaluate(()=>location.hash='window/night/polar/w0')
  await page.waitForSelector('#polar[aria-checked=true]')
  await ready('window')
  await page.goBack()
  await ready('window')
  assert.equal(hash(),'#window/original/w123')
  assert.deepEqual(await checked(),[])
  await mode('flight')
  assert.equal(hash(),'#flight')
  await hit('#back')
  await ready('home')
  assert.ok(await page.locator('#sky').isHidden())
  assert.equal(await page.evaluate(()=>document.querySelector('#flight').getContext('webgl2').getError()),0)
  console.log('Weather passed',de?'DE':'EN',width,height,'window tap, reset, weather, sharing, history')
})
