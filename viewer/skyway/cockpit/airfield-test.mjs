// Run on a TEST=1 build with the same FOLDER, OUT and device flags as
// browser-test.mjs. Use actual Free play, camera and zoom controls.
import assert from 'node:assert/strict'
import {test,home,MOBILE} from '../qa.mjs'

await test(async({page,shot,width,height})=>{
  const host=page.frameLocator('iframe').locator('#flightDeck')
  const tap=q=>host.locator(q).first()[MOBILE?'tap':'click']({timeout:9500})
  const wait=ms=>page.waitForTimeout(ms)
  await page.goto(home+'?lang=en#cockpit',{waitUntil:'domcontentloaded'})
  await host.locator('#ring[data-target="ext1"]').waitFor({state:'visible',timeout:57000})
  await tap('#mode')
  await tap('[data-option="change"]')
  async function view(name){
    await tap('#section0')
    await tap('[data-option="'+name+'"]')
    await wait(1410)
    assert.equal(await host.getAttribute('data-view'),name)
    assert.equal(await host.getAttribute('data-mode'),'free')
  }
  async function state(){
    const snapshot=await host.evaluate(()=>{
      const {stage,session}=modelQA.cockpit.api
      const {scene,live,renderer}=stage
      const apron=scene.children.find(o=>o.name==='Frankfurt · stand')
      const tug=apron.getObjectByName('Baggage tug')
      const uniforms=apron.children[0].material.uniforms
      const gl=renderer.getContext()
      return {draws:apron.children.length,triangles:apron.children.reduce((n,o)=>n+o.geometry.index.count/3,0),
        error:gl.getError(),lost:gl.isContextLost(),position:live.position.toArray(),zoom:live.zoom,
        orientation:live.quaternion.toArray(),power:session.state.power,y:tug.position.y,
        shadow:uniforms.traffic.value,visible:apron.visible}
    })
    assert.equal(snapshot.error,0)
    assert.ok(!snapshot.lost&&snapshot.visible)
    assert.equal(snapshot.draws,4)
    assert.equal(snapshot.y,snapshot.shadow)
    return snapshot
  }
  async function turn(dx,dy){
    const from=await state()
    const x=width*(dx<0?.69:.29),y=height*.29
    await page.mouse.move(x,y)
    await page.mouse.down()
    await page.mouse.move(x+dx,y+dy,{steps:23})
    await page.mouse.up()
    await wait(160)
    const to=await state()
    assert.ok(from.position.every((x,i)=>Math.abs(x-to.position[i])<1e-6),'Eye stayed in place')
    assert.notDeepEqual(from.orientation,to.orientation)
    assert.equal(from.power,to.power)
    assert.notEqual(from.y,to.y)
  }
  await view('deck')
  await shot('observer')
  const initial=await state()
  await turn(-Math.min(width*.23,height*.208),height*.232)
  if(!MOBILE){
    await page.mouse.wheel(0,-503)
    await wait(275)
    assert.ok((await state()).zoom>2)
  }
  await shot('terminal')
  await view('deck')
  await turn(Math.min(width*.51,height*.913),height*.105)
  await shot('side-window')
  await view('captain')
  await turn(-Math.min(width*.17,height*.162),height*.411)
  if(!MOBILE){
    await page.mouse.wheel(0,-398)
    await wait(275)
    assert.ok((await state()).zoom>2)
  }
  await shot('captain')
  const captain=await state()
  assert.notDeepEqual(captain.position,initial.position)
  console.log('Apron',initial.draws,'draws,',initial.triangles,'triangles, pan and camera controls clear')
})
