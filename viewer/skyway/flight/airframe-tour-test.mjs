// Run against TEST=1 with the inspector test build, also in WebKit touch mode.
// The tour's small turbines follow its score even when playback is
// scrubbed backwards. The separate engine study keeps manual controls.
import assert from 'node:assert/strict'
import {test,home,MOBILE,aircraftFrame} from '../qa.mjs'

await test(async({page})=>{
  const click=button=>button[MOBILE?'tap':'click']({timeout:15000})
  const ready=name=>page.waitForFunction(mode=>document.body.dataset.ready===mode&&
    !document.body.hasAttribute('aria-busy')&&window.flightQA?.player?.stage,name,{timeout:35000})
  await page.emulateMedia({reducedMotion:'no-preference'})
  await page.goto(home+'?lang=en',{waitUntil:'domcontentloaded'})
  await ready('home')
  await click(page.locator('#explore'))
  await ready('tour')
  await page.evaluate(()=>flightQA.player.pause(true))
  async function sample(){
    const {at,angles,lp}=await page.evaluate(()=>{
      const p=flightQA.player,parts=p.stage.resources.engine.group.children
      return {at:p.playhead,angles:[...new Set(parts.map(m=>m.rotation.x))],lp:p.view.rotorAngle}
    })
    assert(angles.some(x=>Math.abs(x-lp)<1e-6),'Low-pressure fan missed the incoming rotor at '+at)
    for(const velocity of [5*Math.PI/4,-7*Math.PI/4]){
      assert(angles.some(x=>Math.abs(x-velocity*at)<1e-6),'A turbine shaft missed its cue at '+at)
    }
    return angles
  }
  async function seek(at){
    await page.evaluate(at=>flightQA.player.seek(at),at)
    await page.waitForFunction(at=>{
      const p=flightQA.player
      return p.isReady&&p.paused&&p.loaded.includes('engine')&&p.view.shaftTime===at
    },at,{timeout:30000})
    return sample()
  }
  await seek(10.14)
  const first=await seek(12.5)
  assert.notDeepEqual(await seek(13.3),first)
  assert.deepEqual(await seek(12.5),first)
  await page.evaluate(()=>flightQA.player.pause(false))
  await page.waitForFunction(()=>flightQA.player.playhead>12.74)
  await page.evaluate(()=>flightQA.player.pause(true))
  const paused=await sample()
  assert.notDeepEqual(paused,first)
  await page.waitForTimeout(140)
  assert.deepEqual(await sample(),paused)
  assert.deepEqual(await seek(12.5),first)
  console.log('Engine handoff, paused seeks in both directions and resumed play passed')

  await page.evaluate(()=>location.hash='model/37-01')
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA?.plane?.rotor,null,{timeout:45000})
  const frame=aircraftFrame(page)
  const rotate=frame.locator('#rotate')
  await click(rotate)
  await frame.waitForFunction(()=>modelQA.plane.rotor.running&&modelQA.plane.rotor.spin.IP!==0)
  const turning=await frame.evaluate(()=>modelQA.plane.rotor.spin.IP)
  await frame.waitForFunction(before=>modelQA.plane.rotor.spin.IP!==before,turning)
  await click(rotate)
  await frame.waitForFunction(()=>!modelQA.plane.rotor.running)
  console.log('Manual engine start and pause passed after leaving the tour')
})
