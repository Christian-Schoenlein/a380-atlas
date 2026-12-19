// The close aerial survey loads on demand under the wings. A malformed
// download must leave a navigable map and allow retry on a subsequent look.
import assert from 'node:assert/strict'
import {test,home} from '../qa.mjs'

await test(async({page,device})=>{
  await page.emulateMedia({reducedMotion:'reduce'})
  let snapshots=0,roads=0
  await page.route('**/air/yards.webp*',route=>++snapshots===1?
    route.fulfill({contentType:'image/webp',body:'truncated'}):route.fallback())
  await page.route('**/air/blocks.bin*',route=>++roads===1?
    route.fulfill({contentType:'application/octet-stream',body:'truncated'}):route.fallback())
  await page.goto(home+'#flight/day',{waitUntil:'domcontentloaded'})
  await page.waitForFunction(()=>document.body.dataset.ready==='flight'&&!document.body.hasAttribute('aria-busy')&&
    window.flightQA?.player?.stage.clock.custom===1)
  await device()
  assert.equal(roads,1)
  assert.equal(snapshots,0)
  await page.evaluate(()=>{
    const p=flightQA.player,scene=p.stage.subject.parent
    window.land=scene.children.find(o=>o.renderOrder===9999).material.uniforms
    window.point=alt=>p.stage.draw({...p.view,view:{...p.view.view,yaw:2.46,alt}},0,{held:true})
  })
  const visit=async hash=>{
    await page.evaluate(hash=>{location.hash=hash},hash)
    await page.waitForFunction(side=>land.localMaps.value.y===side&&!flightQA.player.stage.clock.waiting,hash==='flight/day'?1:-1)
  }
  await visit('flight/night')
  await page.evaluate(()=>point(1.42))
  assert.equal(snapshots,0)
  assert.equal(roads,1)
  await visit('flight/day')
  await page.waitForFunction(()=>flightQA.player.stage.subject.parent.children.some(
    o=>o.name==='Local streets'))
  assert.equal(roads,2)
  await page.evaluate(()=>{point(1.34);point(.18)})
  await page.waitForTimeout(300)
  assert.equal(snapshots,0,'A passing glance triggered a close-up download')
  const reply=page.waitForResponse(r=>r.url().includes('yards.webp'))
  await page.evaluate(()=>point(1.23))
  await reply
  await page.waitForTimeout(380)
  assert.equal(snapshots,1)
  assert.equal(await page.evaluate(()=>land.yardLight.value),0)
  await page.evaluate(()=>{point(.18);point(1.34)})
  await page.waitForFunction(()=>land.yardLight.value===1)
  const details=await page.evaluate(()=>{
    const p=flightQA.player,world=p.stage.subject.parent
    const streets=world.children.find(o=>o.name==='Local streets')
    const trees=world.children.find(o=>o.name==='Garden canopy')
    point(-.75)
    const above=streets.visible||trees.visible
    point(.05)
    const level=trees.geometry.instanceCount
    point(1.36)
    const near=trees.geometry.instanceCount
    const gl=p.stage.renderer.getContext()
    return {above,segments:streets.geometry.instanceCount,total:streets.geometry.attributes.segment.count,level,near,visible:trees.visible,
      size:land.streetChart.value.image.width,error:gl.getError(),bound:land.streetChart.value===land.yards.value}
  })
  assert.equal(details.error,0)
  assert.equal(details.above,false)
  assert.ok(details.bound&&details.size>=2048&&details.total>70000&&details.segments>0&&details.segments<details.total)
  assert.ok(details.visible&&details.near>0)
  await visit('flight/night')
  assert.ok(await page.evaluate(()=>land.streetChart.value===land.streets.value&&land.yardLight.value===0&&
    !flightQA.player.stage.subject.parent.children.some(o=>o.visible&&['Local streets','Garden canopy'].includes(o.name))))
  await visit('flight/day')
  await page.evaluate(()=>point(1.27))
  assert.equal(snapshots,2)
  assert.equal(roads,2)
  console.log('Daylight, night, culling, corrupt layers, retry and cache reuse passed',details)
})
