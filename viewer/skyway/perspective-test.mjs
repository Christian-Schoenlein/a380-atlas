// Real pointer events can turn an interior camera right around. The camera
// must stay at the same eye, with neither a network stall nor a dropped zoom.
import {test,home,out,MOBILE,WEBKIT} from './qa.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
import assert from 'node:assert/strict'
const {LIST='25-15 01-42',TUNE,MISSING}=process.env
await test(async({page,shot,width,height,requests})=>{
  if(TUNE)await page.addInitScript(o=>window.LIGHT_TUNE=o,JSON.parse(TUNE))
  if(MISSING)await page.route('**/dawn/rooms.bin',route=>route.fulfill({status:404}))
  const shots=LIST.split(' ')
  await page.goto(home+'#model/'+shots[0])
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA)
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  const check=fn=>frame.evaluate(fn)
  const wait=dt=>page.waitForTimeout(dt)
  const click=key=>frame.locator(key).first().click({timeout:4500})
  const pose=()=>check(()=>{
    const s=modelQA.plane,c=s.live
    return {eye:c.position.toArray(),face:c.quaternion.toArray(),zoom:c.zoom,lock:s.eyeline?.active,
      reserve:s.eyeline?.reserve?.size,rev:s.revision,view:s.activeShot.id,look:s.orbit.rotateSpeed,
      stage:s.canvas.dataset.stream,stats:window.turnStats}
  })
  const settle=k=>frame.waitForFunction(k=>{
    const s=modelQA.plane
    return !document.body.hasAttribute('aria-busy')&&s?.activeShot?.id===k&&s.canvas.dataset.stream==='complete'&&
      +s.canvas.dataset.samples>=s.finish.count
  },k,{timeout:40000})
  const distance=(v,w)=>Math.hypot(...v.map((x,i)=>x-w[i]))
  async function drag(){
    const y=height*.47
    await page.mouse.move(width*.21,y)
    await page.mouse.down()
    await page.mouse.move(width*.79,y+height*.015,{steps:22})
    await page.mouse.up()
    await wait(240)
  }
  async function tools(active){
    await click('.commands')
    await wait(235)
    if(active==null)return assert(!await frame.locator('.vantage').isVisible())
    const info=await check(()=>{
      const pal=document.getElementById('palette')
      const a=pal.getBoundingClientRect()
      const items=[...pal.querySelectorAll('.cameraButton,.toolHeader .icon')].map(b=>{
        const {left,right,top,bottom}=b.getBoundingClientRect()
        const on=b.getAttribute('aria-pressed')
        return {on,inside:left>=a.left&&top>=a.top&&right<=a.right&&bottom<=a.bottom,width:right-left,height:bottom-top}
      })
      return {items,diff:pal.scrollWidth-pal.clientWidth}
    })
    assert.deepEqual(info.items.slice(0,2).map(b=>b.on),[String(active),String(!active)])
    assert(info.items.every(b=>b.inside&&b.width>=36&&b.height>=30)&&info.diff<2,JSON.stringify(info))
  }
  const metrics={}
  try{
    for(const k of shots){
      if(k!==shots[0])await page.evaluate(key=>flightQA.bookmark.to('model/'+key),k)
      await settle(k)
      await wait(420)
      const start=await pose()
      assert.equal(start.lock,true,k)
      await shot(k+'-initial')
      await check(()=>{
        const stats=window.turnStats={waits:0,spinner:0}
        new MutationObserver(()=>{
          if(document.body.hasAttribute('aria-busy'))stats.waits++
          if(document.getElementById('status').classList.contains('show'))stats.spinner++
        }).observe(document.body,{attributes:true,attributeFilter:['aria-busy','class']})
      })
      const before=requests.length
      const records=[]
      for(let i=0;i<Math.max(2,Math.ceil(height/(.58*width*.46)));i++){
        await drag()
        const s=await pose()
        assert(s.lock&&distance(start.eye,s.eye)<1e-8,JSON.stringify(s))
        assert(distance(s.face,records.at(-1)?.face||start.face)>.1,'Camera did not turn')
        records.push(s)
        if(i===0||i===Math.floor(height/(1.16*width*.46))-1)await shot(k+'-turn-'+i)
      }
      if(MOBILE&&!WEBKIT){
        const cdp=await page.context().newCDPSession(page)
        const pinch=(type,scale)=>cdp.send('Input.dispatchTouchEvent',{type,touchPoints:scale?[1,-1].map((sign,i)=>({
          x:width*.5+sign*width*scale,y:height*.46,id:3+i})):[]})
        await pinch('touchStart',.1)
        for(let i=11;i<=16;i++)await pinch('touchMove',i/100)
        await pinch('touchEnd',0)
        await cdp.detach()
      }else if(!MOBILE)await page.mouse.wheel(0,-95)
      await wait(300)
      if(MOBILE&&WEBKIT){
        await frame.locator('#aircraft').dispatchEvent('wheel',{deltaY:-95})
        await wait(225)
      }
      const magnified=await pose(),extra=requests.slice(before)
      assert(magnified.zoom>1&&distance(start.eye,magnified.eye)<1e-8,JSON.stringify(magnified))
      console.log(k,'reserve',magnified.reserve,'turns',records.length,'requests',extra.length,'waits',magnified.stats)
      if(start.reserve&&!MISSING){
        assert.equal(magnified.stats.waits,0)
        assert.equal(magnified.rev,start.rev)
        // A quiet cabin visit can reserve a few packets for the first
        // step. Turning the camera must never demand any new geometry.
        // Each declared idle request is allowed once, including on touch.
        const reserved=new Set(await check(()=>Array.from(
          modelQA.plane.eyeline?.approach?.files.keys()||[],key=>'Atlas/stream/'+key+'.bin')))
        const unexpected=extra.filter(e=>e.name.includes('mesh')&&!reserved.delete(e.name))
        assert.deepEqual(unexpected,[])
      }
      await tools(true)
      await shot(k+'-tools')
      await click('.vantage .cameraButton:nth-child(2)')
      await frame.waitForFunction(()=>!modelQA.plane.eyeline?.active&&
        !modelQA.plane.eyeline?.compact&&!modelQA.plane.eyeline?.pending,null,{timeout:24000})
      assert.equal((await pose()).lock,false)
      await drag()
      assert(distance(start.eye,(await pose()).eye)>.03)
      await tools(false)
      await click('.vantage .cameraButton:first-child')
      await wait(420)
      await settle(k)
      const back=await pose()
      assert(back.lock&&distance(start.eye,back.eye)<1e-8&&distance(start.face,back.face)<1e-7&&back.zoom===1,JSON.stringify([start,back]))
      await drag()
      await tools(true)
      await click('#reset')
      await wait(430)
      await settle(k)
      const reset=await pose()
      assert(reset.lock&&distance(start.eye,reset.eye)<1e-8&&distance(start.face,reset.face)<1e-7)
      await tools(true)
      await click('#help')
      await wait(360)
      assert.match(await frame.locator('#panel').innerText(),/Look around/)
      await shot(k+'-help')
      await click('#dismiss')
      metrics[k]={start,records,magnified,back,reset,extra}
    }
    await page.evaluate(()=>flightQA.bookmark.to('model/02-01'))
    await settle('02-01')
    await tools(null)
    await fs.writeFile(path.join(out,'turns.json'),JSON.stringify(metrics,null,2))
    console.log('Passed')
  }catch(e){
    console.log('State',await pose())
    await shot('error')
    throw e
  }
})
