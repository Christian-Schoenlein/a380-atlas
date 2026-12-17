// Cross the boundary between the compact cabin and an unrestricted camera.
// Artificially block new geometry to exercise menu changes during the swap.
import {test,home} from './qa.mjs'
import assert from 'node:assert/strict'
const {MISS,TUNE}=process.env
await test(async({page,shot,width,height,errors})=>{
  if(TUNE)await page.addInitScript(options=>{window.LIGHT_TUNE=options},JSON.parse(TUNE))
  const ground=MISS==='ground'||MISS==='reflection'
  const camera=ground?'01-42':'25-15'
  let wholeGround=0
  if(ground)page.on('response',r=>{if(r.url().endsWith('/apron-gloss.bin')&&r.ok())wholeGround++})
  let hold=null,hits=0,broken=0
  if(MISS){
    const target=MISS==='tiles'?'volumes/index':MISS==='data'?'views/seat-*':MISS==='table'?'views/'+camera:'eyes/'+camera
    const set={chunk:'volumes',shine:'shine',contact:'contacts',reflection:'ground'}[MISS]
    const match=MISS==='ground'?'**/dawn/ground/index.json':MISS==='contacts'?'**/dawn/contacts/index.json':
      set?new RegExp('/dawn/'+set+'/[a-f0-9]{16}\\.bin$'):('**/dawn/'+target+'.bin')
    await page.route(match,route=>{
      broken++
      if(MISS==='table')return route.fulfill({status:404})
      return route.fulfill({status:200,body:'<!doctype html>File not found. Try the home page.'})
    })
  }
  await page.route('**/Atlas/stream/mesh-*.bin*',async route=>{
    if(hold){
      hits++
      await hold
    }
    return route.fallback()
  })
  await page.goto(home+'#model/'+camera)
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA)
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  const status=()=>frame.evaluate(()=>{
    const s=modelQA.plane
    const l=s.radiance.cabin
    const dims=t=>t?[t.image.width,t.image.height,t.image.depth]:[]
    return {samples:l.surface.u.nearParameters.value.y,region:l.reflectionEye||null,reflection:l.u.cabinGloss.value?.image.height,grid:dims(l.u.cabinGrid.value),strips:dims(l.u.strips.value),key:s.activeShot.id,eye:s.live.position.toArray(),locked:s.eyeline?.active,
      queued:!!s.eyeline?.pending,compact:s.eyeline?.compact,coverage:!!s.eyeline?.coverage,
      failed:!!s.eyeline?.fallback,clip:!!s.clip,n:s.model.children.length,busy:document.body.hasAttribute('aria-busy')}
  })
  const settle=k=>frame.waitForFunction(id=>{
    const s=modelQA.plane
    return !document.body.hasAttribute('aria-busy')&&s?.activeShot?.id===id&&s.canvas.dataset.stream==='complete'&&
      +s.canvas.dataset.samples>=s.finish.count
  },k,{timeout:35000})
  const choose=async name=>{
    await frame.locator('.commands').click()
    await frame.locator(name).first().click()
  }
  const drag=async()=>{
    await page.mouse.move(width*.34,height*.4)
    await page.mouse.down()
    await page.mouse.move(width*.67,height*.4,{steps:10})
    await page.mouse.up()
    await page.waitForTimeout(140)
  }
  const turn=k=>page.evaluate(k=>flightQA.bookmark.to('model/'+k),k)
  await settle(camera)
  const ready=await status()
  console.log(ready,broken)
  assert(ready.locked&&ready.n>10)
  if(MISS){
    assert(broken)
    if(ground)assert(wholeGround>0&&ready.compact)
    if(MISS==='table'||MISS==='data')assert(!ready.compact&&ready.failed)
    if(MISS==='mask')assert(!ready.coverage)
    if(MISS==='contacts'||MISS==='contact')assert.equal(ready.samples,190372+634584)
    if(MISS==='shine'){
      assert(ready.compact&&ready.region===null)
      assert.equal(ready.reflection,3926)
    }
    if(MISS==='tiles'||MISS==='chunk'){
      assert(ready.compact)
      assert(ready.samples>190372&&ready.samples<190372+450000)
      assert.deepEqual(ready.grid,[576,216,85])
      assert.deepEqual(ready.strips,[576,72,341])
    }
    await drag()
    await settle(camera)
    assert.deepEqual((await status()).eye,ready.eye)
    await shot('recovered')
    // An intentionally missing index may be logged by the browser.
    for(let i=errors.length-1;i>=0;i--)if(MISS==='table'&&/404/.test(errors[i]))errors.splice(i,1)
    return
  }
  assert(ready.compact)
  assert(ready.samples>190372&&ready.samples<190372+450000)
  assert(ready.grid[0]<256&&ready.strips[0]<576)
  assert(ready.region===camera&&ready.reflection<1500)
  let resume
  hold=new Promise(r=>resume=r)
  try{
    await choose('.cameraButton:nth-child(2)')
    await frame.waitForFunction(()=>modelQA.plane.eyeline?.pending)
    await drag()
    const during=await status()
    assert(during.queued&&during.busy&&during.locked&&during.compact&&hits>0,JSON.stringify({during,hits}))
    assert.deepEqual(during.eye,ready.eye)
    await shot('turn-while-loading')
  }finally{hold=null;resume()}
  await settle(camera)
  const free=await status()
  assert(!free.compact&&!free.queued&&!free.locked)
  assert(free.region===null&&free.reflection===3926)
  assert(free.samples>=190372+634584)
  assert.deepEqual(free.grid,[576,216,85])
  assert.deepEqual(free.strips,[576,72,341])
  await drag()
  assert.notDeepEqual((await status()).eye,ready.eye)
  await choose('.cameraButton:first-child')
  await settle(camera)
  await page.waitForTimeout(260)
  const reset=await status()
  assert(reset.locked&&reset.compact)
  await choose('#clip')
  await frame.waitForFunction(()=>!!modelQA.plane.clip)
  await settle(camera)
  const clipped=await status()
  assert(clipped.clip&&!clipped.compact&&!clipped.locked)
  await shot('cut-open')
  await turn('01-42')
  await settle('01-42')
  const aisle=await status()
  await page.mouse.move(width*.52,height*.48)
  await page.keyboard.down('Shift')
  await page.mouse.dblclick(width*.52,height*.48)
  await page.keyboard.up('Shift')
  await frame.waitForFunction(()=>modelQA.plane.eyeline?.active===false)
  await settle('01-42')
  const focus=await status()
  assert(!focus.compact&&!focus.locked&&!focus.queued)
  assert.notDeepEqual(aisle.eye,focus.eye)
  console.log('Passed. Deferred',hits,'requests. Free camera, return, section and new pivot.')
})
