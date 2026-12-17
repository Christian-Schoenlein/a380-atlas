// Pinch a known spot on the aircraft, drag it vertically and then release.
// Exercise the same path as an actual touch stream, including pointer capture.
import {test,home,MOBILE} from './qa.mjs'
import assert from 'node:assert/strict'
const {OLD,REDUCE}=process.env
await test(async({page,width,height,shot})=>{
  const cdp=await page.context().newCDPSession(page)
  const wait=dt=>page.waitForTimeout(dt)
  const ready=k=>page.waitForFunction(k=>document.body.dataset.ready===k&&!document.body.hasAttribute('data-boot'),k)
  await page.goto(home+'#flight')
  await ready('flight')
  await wait(860)
  if(!REDUCE)await page.locator('#wind').click()
  const t=(type,...ps)=>cdp.send('Input.dispatchTouchEvent',{type:'touch'+type,touchPoints:ps.map(([x,y],id)=>({x,y,id:id+1}))})
  const at=()=>page.evaluate(()=>{
    const {view:{view:p,spread},stage:{camera:c}}=flightQA.player
    const a=c.position.clone().set(45,0,6.8).project(c)
    return {x:(.5+a.x/2)*innerWidth,y:(.5-a.y/2)*innerHeight,yaw:p.yaw,alt:p.alt,spread,width:p.width}
  })
  const before=await at()
  console.log('before',before)
  await shot('orbit')
  const {x,y}=before
  const w=Math.min(width*.12,72),d=width*.103
  await t('Start',[x-w,y],[x+w,y])
  for(let i=1;i<=21;i++){
    const span=w*(1+1.23*i/21)
    await t('Move',[x-span,y],[x+span,y])
  }
  await wait(90)
  const zoom=await at()
  console.log('zoom',zoom)
  await shot('zoom')
  for(let i=1;i<=16;i++)await t('Move',[x-2.23*w,y+d*i/16],[x+2.23*w,y+d*i/16])
  await t('End')
  await wait(240)
  const pan=await at()
  console.log('pan',pan)
  await shot('pan')
  if(!OLD){
    assert(Math.abs(zoom.x-before.x)<1.8&&Math.abs(zoom.y-before.y)<1.8,'Pinch drift')
    assert(Math.abs(zoom.width*2.23-before.width)<.1,'Incorrect focal length')
    assert(Math.abs(pan.x-before.x)<1.8&&Math.abs(pan.y-y-d)<1.8,'Wrong pan')
  }
  await page.locator('#reset').click()
  await wait(910)
  await page.locator('[data-go="assembly"]').click()
  await ready('assembly')
  await wait(414)
  const a=await at()
  await t('Start',[x,y])
  await t('Move',[x+14,y+3])
  await wait(70)
  const b=await at()
  await t('End')
  console.log('in flight',a,b)
  await shot('turn')
  if(!OLD&&!REDUCE)assert(Math.abs(a.spread-b.spread)<.35,'Skipped camera motion on touch')
  await wait(1570)
  await t('Start',[width*.58,y])
  for(let i=1;i<=7;i++){await t('Move',[width*(.58-.026*i),y]);await wait(9)}
  await t('End')
  const lift=await at()
  await wait(376)
  const coast=await at()
  await wait(340)
  const still=await at(),delta=Math.abs(coast.yaw-lift.yaw)
  console.log('coast',lift.yaw,coast.yaw,still.yaw)
  if(!OLD){
    assert(REDUCE?delta<.002:delta>.015&&delta<.52,'Unexpected coast distance')
    assert(Math.abs(still.yaw-coast.yaw)<.022,'Orbit failed to settle')
  }
  await page.locator('#reset').click()
  await wait(820)
  assert((await at()).spread===1)
  await page.locator('#back').click()
  await ready('home')
},{hasTouch:true,reducedMotion:REDUCE?'reduce':'no-preference'})
