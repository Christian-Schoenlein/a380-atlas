// Hold just the first catalogue, then just geometry. Sample the guide
// in both phases and enforce alignment with the final physical camera.
import {test,home,out} from './qa.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
import assert from 'node:assert/strict'
const {LIST='model/25-15,sit/71A,walk,bed/1A/27-01,model/02-01',BEFORE,BACK}=process.env
await test(async({page,shot})=>{
  let block,handoff
  const report=[]
  await page.route(/\/catalogue\.bin\b/,async r=>{
    await block
    await r.fallback().catch(()=>{})
  })
  await page.route(/\/(?:view-|mesh-|seat-)[a-f0-9]+\.bin$/,async r=>{
    await handoff
    await r.fallback().catch(()=>{})
  })
  for(const id of LIST.split(',')){
    await page.goto('about:blank')
    let open,send
    block=new Promise(r=>open=r)
    handoff=new Promise(r=>send=r)
    const name=id.replaceAll('/','-')
    await page.goto(home+'#'+id,{waitUntil:'domcontentloaded'})
    await page.waitForFunction(()=>document.querySelector('iframe')?.contentDocument?.querySelector('#aircraft'),null,{timeout:15000})
    const frame=page.frames().find(f=>f.url().includes('model.html'))
    const gate=()=>frame.evaluate(()=>{
      const layer=document.querySelector('#study>div')
      if(!layer||!document.body.classList.contains('tracing'))return null
      const {x,y,width,height}=layer.getBoundingClientRect()
      return {box:[x,y,width,height],mask:getComputedStyle(layer).maskImage.split('/').pop()}
    })
    await page.waitForTimeout(980)
    await shot('first-'+name)
    const early=await gate()
    if(BACK){
      await page.locator('#back').click({timeout:4000})
      open();send()
      await page.waitForFunction(()=>document.body.dataset.ready==='home')
      assert.equal(await page.locator('iframe').count(),0)
      continue
    }
    open()
    await page.waitForFunction(()=>!!document.body.dataset.ready,null,{timeout:17000})
    await page.waitForTimeout(940)
    const final=await gate()
    await shot('second-'+name)
    send()
    await frame.waitForFunction(()=>!document.body.hasAttribute('aria-busy')&&document.querySelector('#aircraft').dataset.stream==='complete',null,{timeout:40000})
    await page.waitForTimeout(530)
    await shot('view-'+name)
    assert.equal(await gate(),null)
    let diff
    if(early&&final)diff=Math.max(...early.box.map((v,i)=>Math.abs(v-final.box[i])))
    console.log(name,early?.mask,final?.mask,diff)
    report.push({id,early,final,diff})
    if(!BEFORE){
      assert.ok(early&&final,'No line study during entry '+id)
      assert.equal(early.mask,final.mask)
      assert.ok(diff<.12,'Visible move at handoff '+id+' '+diff)
    }
  }
  await fs.writeFile(path.join(out,'arrival.json'),JSON.stringify(report))
})
