// Run the production bundle with FOLDER=build/flight7. Repeat with
// WEBKIT=1 MOBILE=1 DPR=2 GERMAN=1 for the touch controls and German copy.
import assert from 'node:assert/strict'
import {test,home,MOBILE,REMOTE} from '../qa.mjs'

const de=!!process.env.GERMAN
const base=home+'?lang='+(de?'de':'en')
const ready=(page,name)=>page.waitForFunction(view=>document.body.dataset.ready===view&&
  !document.body.hasAttribute('aria-busy'),name,{timeout:35000})
const loaded=page=>page.waitForSelector('#skyPanel[aria-busy=false]',{state:'attached',timeout:30000})
const click=(page,selector)=>page.locator(selector)[MOBILE?'tap':'click']({timeout:9500})

await test(async({page,shot,width,height})=>{
  const assets=[]
  page.on('request',r=>{
    const file=new URL(r.url()).pathname
    if(/\/air\/(sky|clouds|midnight|storm)\.webp$/.test(file))assets.push(file)
  })
  // Intercept the outgoing share action before it reaches the system.
  await page.addInitScript(()=>{
    Object.defineProperty(navigator,'share',{value:async({url})=>window.shared=url})
    Object.defineProperty(navigator,'clipboard',{value:{writeText:async url=>window.shared=url}})
    const start=AudioBufferSourceNode.prototype.start
    window.skyClips=[]
    AudioBufferSourceNode.prototype.start=function(...args){
      window.skyClips.push(this)
      return start.apply(this,args)
    }
  })
  const hit=selector=>click(page,selector)
  const attr=(sel,prop)=>page.locator(sel).getAttribute('aria-'+prop)
  const minute=async()=>Number(await page.locator('#skySlider').inputValue())
  const hash=()=>new URL(page.url()).hash
  await page.emulateMedia({reducedMotion:'reduce'})
  await page.goto(base,{waitUntil:'domcontentloaded'})
  await ready(page,'home')
  await hit('#explore')
  await ready(page,'flight')
  assert.equal(assets.length,0,'Sky art should stay off the opening path')
  await hit('#sky')
  await loaded(page)
  assert.equal(new Set(assets).size,4)
  assert.equal(await attr('#sky','expanded'),'true')
  assert.equal(await attr('#sky','label'),de?'Himmel':'Sky')
  assert.equal(await page.locator('#stormLabel').innerText(),de?'Gewitter':'Thunderstorm')
  assert.equal(await minute(),1035)
  for(const [preset,value] of Object.entries({sunrise:360,day:720,sunset:1080,night:1320})){
    await hit('[data-sky='+preset+']')
    assert.equal(hash(),'#flight/'+preset)
    assert.equal(await minute(),value)
    assert.equal(await attr('[data-sky='+preset+']','pressed'),'true')
    await shot(preset)
  }
  await hit('#stormLabel')
  assert.equal(await attr('#storm','checked'),'true')
  assert.equal(await attr('#stormSound','pressed'),'false')
  assert.equal(hash(),'#flight/night/storm')
  for(const view of ['cutaway','assembly','flight']){
    await hit('#modes [data-go='+view+']')
    await ready(page,view)
    assert.equal(hash(),'#'+view+'/night/storm')
    assert.equal(await attr('#sky','expanded'),'true')
    if(view!=='flight'){
      // In landscape the separation slider moves to the left of the panel.
      await page.setViewportSize({width:568,height:320})
      await page.waitForFunction(()=>{
        const rect=sel=>document.querySelector(sel).getBoundingClientRect()
        const p=rect('#skyPanel')
        return ['#slider','.actions','#wind','#back'].every(selector=>{
          const b=rect(selector)
          return b.right<=p.left||b.left>=p.right||b.bottom<=p.top||b.top>=p.bottom
        })
      })
      await shot(view+'-landscape')
      await page.setViewportSize({width,height})
    }
  }
  await page.keyboard.press('Escape')
  assert.equal(await attr('#sky','expanded'),'false')
  await hit('#menu')
  await hit('#share')
  await page.waitForFunction(()=>window.shared)
  const link=await page.evaluate(()=>window.shared)
  assert.equal(new URL(link).hash,'#flight/night/storm')
  // Sharing via the native sheet leaves the sender's menu on the stack.
  // Enter the link as a fresh navigation, as it would reach the recipient.
  await page.goto('about:blank')
  await page.goto(link,{waitUntil:'domcontentloaded'})
  await ready(page,'flight')
  await loaded(page)
  await hit('#sky')
  assert.equal(await minute(),1320)
  assert.equal(await attr('#storm','checked'),'true')
  assert.equal(await page.evaluate(()=>skyClips.length),0)
  await hit('#stormSound')
  await page.waitForFunction(()=>skyClips.some(clip=>clip.loop&&clip.context.state==='running'))
  await hit('#wind')
  await page.waitForFunction(()=>skyClips[0].context.state==='suspended')
  await hit('#storm')
  assert.equal(await page.locator('#stormSound').isVisible(),false)
  await hit('#skyNow')
  assert.equal(await attr('#skyNow','pressed'),'true')
  assert.ok(await page.evaluate(()=>{
    const d=new Date(),elapsed=d.getHours()*60+d.getMinutes()
    return (elapsed-document.querySelector('#skySlider').valueAsNumber+1440)%1440<=1
  }))
  const slider=page.locator('#skySlider')
  // At local 23:59 the live clock is already at End, so pressing it
  // alone cannot raise an input event. Exercise an actual edit every time.
  if(await minute()===1439)await slider.press('ArrowLeft')
  await slider.press('End')
  assert.equal(await minute(),1439)
  assert.equal(hash(),'#flight/2359')
  assert.equal(await attr('#skyNow','pressed'),'false')
  await hit('#skyPlay')
  await page.waitForFunction(()=>document.querySelector('#skySlider').valueAsNumber<60)
  await hit('#skyPlay')
  const at=await minute()
  await page.waitForTimeout(295)
  assert.equal(await minute(),at)
  await hit('#skyReset')
  assert.equal(hash(),'#flight')
  assert.equal(await minute(),1035)
  assert.equal(await page.locator('#skyReset').isVisible(),false)
  await hit('#back')
  await ready(page,'home')
  assert.equal(await page.locator('#sky').isVisible(),false)
  console.log('Sky passed',de?'DE':'EN',width,height,'presets, modes, share, sound, local time, midnight and reset')
})

// Simulate a single failed texture without taking down the rest of the site.
if(!REMOTE)await test(async({page})=>{
  await page.addInitScript(()=>{
    const get=window.fetch
    window.attempts=0
    window.fetch=(url,...args)=>{
      if(String(url).endsWith('/midnight.webp')&&++window.attempts===1)
        return Promise.reject(Error('offline'))
      return get(url,...args)
    }
  })
  await page.goto(base+'#cutaway/0830/storm',{waitUntil:'domcontentloaded'})
  await ready(page,'cutaway')
  await click(page,'#skyRetry')
  await loaded(page)
  assert.equal(await page.locator('#skyRetry').isVisible(),false)
  assert.equal(await page.evaluate(()=>window.attempts),2)
  assert.equal(await page.locator('#skyTime').innerText(),'08:30')
  assert.equal(await page.locator('#storm').getAttribute('aria-checked'),'true')
  console.log('Optional texture recovered without a flight reload')
})
