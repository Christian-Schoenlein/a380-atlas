// A visitor arriving through Inside never gives the canvas focus manually.
// Exercise that route and the return to a loading sill on a release build.
import assert from 'node:assert/strict'
import {test,home,aircraftFrame,MOBILE} from '../qa.mjs'

const url=home+'?lang='+(process.env.GERMAN?'de':'en')+'#'
await test(async({page,shot,width,height})=>{
  const click=item=>item[MOBILE?'tap':'click']({timeout:16000})
  const control=selector=>aircraftFrame(page).locator(selector)
  const hit=selector=>click(control(selector))
  const ready=async id=>{
    await page.waitForFunction(id=>location.hash==='#model/'+id&&
      document.querySelector('iframe')?.contentDocument?.querySelector('#aircraft')?.dataset.stream==='complete',
      id,{timeout:60000})
    await aircraftFrame(page).waitForFunction(()=>!document.body.hasAttribute('aria-busy'))
  }
  // The blueprint can still be fading out when a very fast tap lands.
  // Keep the tap immediate, but save and inspect only the actual deck.
  const exposed=()=>aircraftFrame(page).waitForFunction(()=>getComputedStyle(
    document.getElementById('study')).visibility==='hidden'&&
    document.getElementById('aircraft').dataset.stream==='complete'&&!document.body.hasAttribute('aria-busy'))
  const inBay=async n=>{
    await control('.holdBays button:nth-child('+n+')[aria-pressed=true]').waitFor()
    const [x,,z]=await control('#aircraft').evaluate(c=>c.dataset.position.split(',').map(Number))
    assert.ok(z<4.95&&z>3.9,'Moved to passenger deck')
    assert.ok(n===1?x<16.4:n===2?x>31.7&&x<49.6:x>=49.6)
    const b=await control('.holdDock').boundingBox()
    assert.ok(b.x>=0&&b.y>=0&&b.x+b.width<=width&&b.y+b.height<=height)
  }
  async function leave(){
    if(MOBILE)await hit('#leaveWalk')
    else await page.keyboard.press('Escape')
    await control('.walkHold').waitFor({state:'visible'})
    assert.equal(await control('.holdDock').count(),0)
  }
  await page.goto(url+'flight',{waitUntil:'domcontentloaded'})
  await click(page.locator('#inside'))
  await click(page.locator('a.card[data-view="model/01-61"]'))
  await ready('01-61')
  assert.equal(await aircraftFrame(page).evaluate(()=>!!window.modelQA),false)
  await control('.walkHold').waitFor({state:'visible'})
  if(MOBILE)await hit('.walkHold')
  else await page.keyboard.press('w')
  const load='.holdDock > button'
  for(const n of [1,2,3]){
    if(n>1){
      await hit('.holdBays button:nth-child('+n+')')
      await ready('01-6'+n)
    }
    if(n===3)await hit('.walkHold')
    await inBay(n)
    const before=await control(load).textContent()
    await hit(load)
    if(n===3){
      await control('.walkHold').waitFor({state:'visible'})
      await hit('.walkHold')
      await inBay(3)
    }else{
      assert.notEqual(await control(load).textContent(),before)
      await exposed()
      await shot('unloaded-'+n)
      await hit(load)
      assert.equal(await control(load).textContent(),before)
    }
  }
  await leave()
  // Going back reuses a shadow material after the sign atlas is evicted.
  // qa.mjs treats any WebKit texture upload error as a test failure.
  await page.goto(url+'model/19-08',{waitUntil:'domcontentloaded'})
  await ready('19-08')
  await hit('.walkHold')
  await inBay(1)
  await leave()
  await ready('19-08')
  await exposed()
  await shot('sill')
  console.log('Inside, all three cargo bays, reload and return to the loading sill passed')
})
