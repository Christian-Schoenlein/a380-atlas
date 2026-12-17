// TEST=1 inspector. Watch what is actually visible at each animation
// frame, including a change of camera inside the same document.
import {test,home,out,FOLDER} from './qa.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
import assert from 'node:assert/strict'
const {RATE,STALL,LIST='model/01-25,model/37-01,bed/1A/27-01,model/01-43'}=process.env
await test(async({page,shot})=>{
  const results=[]
  await page.addInitScript(()=>{
    if(parent===window)return
    window.framesSeen=[]
    let tracking=false
    const sample=()=>{
      const canvas=document.getElementById('aircraft')
      const phase=canvas.dataset.stream
      const stage=+getComputedStyle(document.getElementById('stage')).opacity
      const guide=+getComputedStyle(document.getElementById('study')).opacity
      const waiting=document.body.matches('.waiting,.refocusing')
      framesSeen.push({phase,stage,guide,waiting,time:performance.now()})
      if(phase==='preview'||waiting)requestAnimationFrame(sample)
      else tracking=false
    }
    addEventListener('skyway:stream',e=>{
      if(!['preview','complete'].includes(e.detail.phase))return
      if(!tracking){tracking=true;requestAnimationFrame(sample)}
    })
  })
  // Playwright's local fulfill bypasses CDP throughput. Charge each
  // intercepted packet to one shared connection before releasing it.
  let free=0
  if(RATE)await page.route(/\.bin(?:\?|$)/,async route=>{
    const url=new URL(route.request().url())
    const {size}=await fs.stat(path.join(FOLDER,url.pathname))
    free=Math.max(free,Date.now())+size/(+RATE*125)
    await page.waitForTimeout(free-Date.now())
    await route.fallback().catch(()=>{})
  })
  // Hold a late light request after geometry and draft light are ready.
  await page.route(/\/(?:dawn\/shine\/|Atlas\/(?:stream|transfer)\/(?:exhibit-detail-|cabin-reflect-))/,async route=>{
    await page.waitForTimeout(STALL?12500:RATE?0:700)
    await route.fallback().catch(()=>{})
  })
  let frame
  for(const id of STALL?['model/37-01']:LIST.split(',')){
    const name=id.replaceAll('/','-')
    if(!frame){
      await page.goto(home+'#'+id,{waitUntil:'domcontentloaded'})
      await page.waitForFunction(()=>document.querySelector('iframe')?.contentDocument?.querySelector('#aircraft'))
      frame=page.frames().find(f=>f.url().includes('model.html'))
    }else{
      await frame.evaluate(()=>framesSeen.length=0)
      await page.evaluate(id=>flightQA.bookmark.to(id),id)
    }
    await frame.waitForFunction(()=>framesSeen.some(f=>f.phase==='preview'&&f.guide>.95),null,{timeout:25000})
    await shot(name+'-pending')
    await frame.waitForFunction(()=>framesSeen.at(-1)?.phase==='complete'&&!document.body.hasAttribute('aria-busy'),null,{timeout:60000})
    const frames=await frame.evaluate(()=>framesSeen)
    const preview=frames.filter(f=>f.phase==='preview')
    const visible=preview.find(f=>f.stage>0)
    const complete=frames.find(f=>f.phase==='complete')
    assert.ok(complete&&!complete.waiting,'No immediate reveal '+id)
    if(STALL){
      assert.ok(visible&&visible.time-preview[0].time>9750,'No stalled lighting fallback')
    }else{
      assert.ok(!visible,'Visible draft '+id)
      assert.ok(preview.every(f=>f.waiting),'Premature handoff '+id)
    }
    const report={id,draftFrames:preview.length,visibleAt:visible?.time,readyAt:complete.time}
    results.push({...report,frames})
    console.log(report)
    await page.waitForTimeout(460)
    await shot(name+'-finished')
  }
  await fs.writeFile(path.join(out,'handoff.json'),JSON.stringify(results))
})
