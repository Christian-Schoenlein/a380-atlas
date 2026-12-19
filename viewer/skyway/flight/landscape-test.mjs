// Run against a local TEST=1 build. See the Flight development guide.
import assert from 'node:assert/strict'
import {test,home} from '../qa.mjs'

const maps=/\/air\/(?:harbour|cloud-deck|canopy|yards|quays|streets|porches|traffic|blocks|boroughs|skyline|alpine|chamonix|bossons|arve)\./
await test(async({page})=>{
  const files=[]
  page.on('request',req=>{
    if(maps.test(req.url()))files.push(new URL(req.url()).pathname.split('/').pop())
  })
  const visit=hash=>page.evaluate(hash=>{location.hash=hash},hash)
  await page.emulateMedia({reducedMotion:'reduce'})
  await page.goto(home+'#flight',{waitUntil:'domcontentloaded'})
  await page.waitForFunction(()=>document.body.dataset.ready==='flight'&&!document.body.hasAttribute('aria-busy'))
  assert.deepEqual(files,[])
  await page.evaluate(()=>{
    window.landscape=()=>{
      const objects=flightQA.player.stage.subject.parent.children
      return {sky:objects.find(o=>o.renderOrder===9999).material.uniforms,
        towers:objects.find(o=>o.name==='Harbour skyline'),
        mountain:objects.find(o=>o.material?.uniforms?.terrain)}
    }
  })
  await visit('flight/night/storm')
  await page.waitForFunction(()=>landscape().sky.climate?.value.y===1)
  assert.deepEqual(files,[])
  await visit('flight/day')
  await page.waitForFunction(()=>{
    const {sky,towers}=landscape()
    return towers?.visible&&sky.survey.value.y===1&&sky.localMaps.value.y===1
  })
  assert.deepEqual(files.slice().sort(),['blocks.bin','boroughs.bin','canopy.webp','cloud-deck.webp','harbour.webp','quays.webp','skyline.bin','traffic.bin'])
  const {count,rgba}=await page.evaluate(()=>{
    const {sky,towers}=landscape()
    const {data,width,height}=sky.harbour.value.image
    const n=(Math.floor(.65*height)*width+Math.floor(.75*width))*4
    return {count:towers.geometry.instanceCount,rgba:Array.from(data.subarray(n,n+4))}
  })
  assert.ok(count>=12000,'Missing the low-rise buildings')
  // Elevation shares a channel with opacity. WebKit used to clip the
  // colour channels while converting these bytes in the image worker.
  for(const [i,target] of [10,70,213,96].entries())
    assert.ok(Math.abs(rgba[i]-target)<20,'Incorrect harbour channels '+rgba)
  await visit('flight/night')
  await page.waitForFunction(()=>{
    const {sky,towers}=landscape()
    return towers.visible&&sky.localMaps.value.x===1&&sky.localMaps.value.y===-1
  })
  assert.deepEqual(files.slice(8).sort(),['porches.webp','streets.webp'])
  await visit('flight/alpenglow')
  await page.waitForFunction(()=>{
    const {mountain,towers}=landscape()
    const u=mountain?.material.uniforms
    return !towers.visible&&mountain?.visible&&u.mapped.value===1&&u.fine.value===1&&u.surveyed.value===1&&u.illuminated.value===1
  })
  assert.deepEqual(files.slice(10).sort(),['alpine.webp','arve.bin','bossons.webp','chamonix.webp'])
  await visit('flight/day')
  await page.waitForFunction(()=>landscape().towers.visible&&!landscape().mountain.visible)
  assert.equal(files.length,14,'Layers should be reused')
  assert.equal(await page.evaluate(()=>flightQA.player.stage.renderer.getContext().getError()),0)
  console.log(count,'building sections, day/night, channel integrity and lazy loading passed')
})

await test(async({page})=>{
  // A broken optional map must leave the original panorama available.
  // Allow the same request to succeed on a later visit to the scene.
  await page.emulateMedia({reducedMotion:'reduce'})
  let visits=0
  await page.route('**/harbour.webp',route=>++visits===1
    ?route.fulfill({contentType:'image/webp',body:'truncated map'}):route.fallback())
  await page.goto(home+'#flight/day',{waitUntil:'domcontentloaded'})
  await page.waitForFunction(()=>{
    const stage=window.flightQA?.player?.stage
    const u=stage?.subject?.parent?.children.find(o=>o.renderOrder===9999)?.material.uniforms
    return u?.localMaps?.value.y===1&&u.climate.value.x===1&&u.survey.value.y===0
  })
  assert.equal(visits,1)
  await page.evaluate(()=>{location.hash='flight/night'})
  await page.waitForFunction(()=>flightQA.player.stage.subject.parent.children.some(
    o=>o.name==='Harbour skyline'&&o.visible&&o.material.uniforms.localMaps.value.y===-1))
  assert.equal(visits,2)
  console.log('Missing chart fallback and retry passed')

  let attempts=0
  await page.route('**/alpine.webp',route=>{
    attempts++
    return route.fulfill({contentType:'image/webp',body:'truncated map'})
  })
  await page.evaluate(()=>{location.hash='flight/alpenglow'})
  await page.waitForFunction(()=>flightQA.player.stage.subject.parent.children.some(
    o=>o.visible&&o.material?.uniforms?.fine?.value===1&&o.material.uniforms.mapped.value===0))
  assert.equal(attempts,1,'Waiting for the height mesh should not retry a failed texture')
  console.log('Alpine fallback passed')
})
