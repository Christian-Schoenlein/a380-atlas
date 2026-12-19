// Hold back one ground layer past the aircraft and clock, exactly like a
// cold refresh or a day-to-night slider scrub on a slower connection.
import assert from 'node:assert/strict'
import {test,home} from '../qa.mjs'

await test(async({page})=>{
  const visit=async clock=>{
    await page.goto(home+'?clock='+clock+'#flight/'+clock,{waitUntil:'domcontentloaded'})
    await page.waitForFunction(()=>window.flightQA?.player?.stage)
  }
  await page.addInitScript(()=>{
    window.changes=[]
    function record(){
      const player=window.flightQA?.player
      const u=player?.stage?.subject?.parent?.children.find(o=>o.renderOrder===9999)?.material.uniforms
      if(document.body?.dataset.ready==='flight'&&!document.body.hasAttribute('aria-busy')){
        const visible=[u?.climate?.value.x,u?.survey?.value.y,u?.localMaps?.value.y,u?.climate?.value.z]
        const id=visible.join(' ')
        if(window.last!==id){window.changes.push(visible);window.last=id}
      }
      requestAnimationFrame(record)
    }
    requestAnimationFrame(record)
  })
  let release
  const pause=pattern=>{
    const wait=new Promise(resolve=>{release=resolve})
    const asked=page.waitForRequest(pattern,{timeout:15000})
    return {asked,intercept:async route=>{await wait;await route.fallback()}}
  }
  const visible=night=>page.waitForFunction(night=>window.changes.some(
    ([active,weight,local,dark])=>active===1&&weight===1&&local===(night?-1:1)&&+night===dark),night)
  for(const [clock,field] of [['2359','streets'],['1342','canopy']]){
    const night=clock==='2359'
    const {asked,intercept}=pause('**/'+field+'.webp')
    await page.route('**/'+field+'.webp',intercept)
    await visit(clock)
    await asked
    await page.waitForTimeout(night?4550:1320)
    release()
    await visible(night)
    const changes=await page.evaluate(()=>window.changes)
    console.log(clock,'first view',changes[0],'distinct states',changes.length)
    assert.deepEqual(changes[0],[1,1,night?-1:1,+night])
    await page.unroute('**/'+field+'.webp',intercept)
  }
  const {asked,intercept}=pause('**/porches.webp')
  await page.route('**/porches.webp',intercept)
  await page.click('#sky')
  const scrub=minutes=>page.locator('#skySlider').evaluate((slider,value)=>{
    slider.value=value
    slider.dispatchEvent(new Event('input',{bubbles:true}))
  },minutes)
  await scrub(1439)
  await asked
  await page.waitForTimeout(450)
  // Reversing the scrub must cancel a pending night, without cancelling
  // a download the next scrub will reuse.
  await scrub(800)
  release()
  await page.waitForTimeout(800)
  const day=await page.evaluate(()=>window.changes.at(-1))
  assert.deepEqual(day,[1,1,1,0])
  await scrub(1400)
  await visible(true)
  const broken=await page.evaluate(()=>window.changes.filter(([a,w,d,n])=>!w||n===1&&d!==-1))
  assert.equal(broken.length,0,'Displayed a partial district')
  console.log('Day-to-night scrub, cancellation and reuse passed')
})
