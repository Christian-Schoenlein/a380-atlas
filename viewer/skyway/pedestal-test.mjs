// TEST=1. The Control pedestal shares the departure timeline, but a
// wheel or pinch must widen the lens without leaving the cockpit.
import {test,home,out,MOBILE,WEBKIT} from './qa.mjs'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import path from 'node:path'

await test(async({page,shot,width:w,height:h})=>{
  await page.goto(home+'#model/50-10')
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA)
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  const canvas=frame.locator('#aircraft')
  const wait=ms=>page.waitForTimeout(ms)
  const ready=id=>frame.waitForFunction(id=>{
    const s=modelQA.plane
    return s?.activeShot?.id===id&&!document.body.hasAttribute('aria-busy')&&s.canvas.dataset.stream==='complete'
  },id,{timeout:65000})
  const snap=()=>frame.evaluate(()=>{
    const s=modelQA.plane,c=s.live
    return {id:s.activeShot.id,eye:c.position.toArray(),face:c.quaternion.toArray(),zoom:c.zoom,
      target:s.orbit.target.toArray(),fov:c.getEffectiveFOV(),dolly:s.orbit.enableZoom,frame:s.departure.frame}
  })
  const delta=(a,b)=>Math.hypot(...a.map((v,i)=>v-b[i]))
  const key=async k=>{await canvas.focus();await page.keyboard.press(k)}
  const wheel=async n=>{
    await page.mouse.move(w*.46,h*.56)
    for(let i=0;i<Math.abs(n);i++){
      const deltaY=Math.sign(n)*93
      if(MOBILE&&WEBKIT)await canvas.dispatchEvent('wheel',{deltaY,clientX:w*.46,clientY:h*.56,cancelable:true})
      else await page.mouse.wheel(0,deltaY)
      await wait(38)
    }
    await wait(200)
  }
  async function drag(button){
    await page.mouse.move(w*.4,h*.47)
    await page.mouse.down({button})
    await page.mouse.move(w*.45,h*.48,{steps:8})
    await page.mouse.up({button})
    await wait(200)
  }

  await ready('50-10')
  await wait(420)
  const start=await snap()
  assert.equal(start.dolly,false)
  await wheel(26)
  const wide=await snap()
  assert.ok(wide.zoom<1&&wide.fov<=105.01&&delta(start.eye,wide.eye)<1e-8)
  await shot('wide')
  await wheel(-26)
  const close=await snap()
  assert.ok(close.zoom>1&&delta(start.eye,close.eye)<1e-8)
  await shot('close')
  await key('r')
  await frame.waitForFunction(()=>modelQA.plane.live.zoom===1)
  await ready('50-10')
  assert.ok(delta(start.eye,(await snap()).eye)<1e-8)

  if(MOBILE&&!WEBKIT){
    const cdp=await page.context().newCDPSession(page)
    const pinch=(type,scale)=>cdp.send('Input.dispatchTouchEvent',{type,touchPoints:scale?[1,-1].map((sign,i)=>({
      x:w*.5+sign*w*scale,y:h*.46,id:3+i})):[]})
    await pinch('touchStart',.18)
    for(let i=17;i>=6;i--)await pinch('touchMove',i/100)
    await pinch('touchEnd',0)
    await cdp.detach()
    await wait(220)
    const pinched=await snap()
    assert.ok(pinched.zoom<1&&delta(start.eye,pinched.eye)<.01,JSON.stringify(pinched))
  }
  await drag('left')
  const orbit=await snap()
  assert.ok(delta(start.face,orbit.face)>.01,'Rotation disabled')
  await drag('right')
  const pan=await snap()
  assert.ok(delta(orbit.target,pan.target)>.001,'Pan disabled')
  await frame.locator('#legPosition').fill('120')
  await frame.waitForFunction(()=>modelQA.plane.departure.frame===120)
  await frame.locator('#legPlay').click()
  await frame.waitForFunction(()=>modelQA.plane.departure.frame>122)
  await frame.locator('#legPlay').click()
  assert.ok(await frame.evaluate(()=>!modelQA.plane.departure.running))
  await key('ArrowRight')
  await ready('50-11')
  const exterior=await snap()
  assert.ok(exterior.dolly&&exterior.zoom===1)
  await wheel(2)
  assert.ok(delta(exterior.eye,(await snap()).eye)>.3)
  await key('ArrowLeft')
  await ready('50-10')
  const back=await snap()
  assert.ok(!back.dolly&&back.zoom===1&&delta(start.eye,back.eye)<1e-8)
  const result={start,wide,close,orbit,pan,exterior,back}
  await fs.writeFile(path.join(out,'pedestal.json'),JSON.stringify(result,null,2))
  console.log('Control pedestal',wide.zoom,close.zoom,'orbit, pan, timeline, arrows and reset passed')
})
