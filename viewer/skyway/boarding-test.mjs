// Deliberately hold the first batch of geometry. Verify navigation, layout
// and the hand-off from the waiting state even on a slow connection.
import {test,home,out} from './qa.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
import assert from 'node:assert/strict'
const {LIST='50-01,25-15,37-01,45-01',WAIT='1100',BYPASS,START,PROBE}=process.env
await test(async({page,shot,width,height})=>{
  let gate, release, hit=0
  if(!BYPASS)await page.route(/\/(?:view-|mesh-)[\da-f]+\.bin/,async route=>{
    hit++
    await gate
    await route.fallback().catch(()=>{})
  })
  for(const id of LIST.split(',')){
    hit=0
    gate=new Promise(r=>release=r)
    await page.goto(home+'#'+(id.includes('/')?id:'model/'+id))
    await page.waitForFunction(()=>document.querySelector('iframe')?.contentDocument?.querySelector('#aircraft'),null,{timeout:15000})
    const frame=page.frames().find(f=>f.url().includes('model.html'))
    await page.waitForFunction(()=>!!document.body.dataset.ready,null,{timeout:14000})
    const name=id.replaceAll('/','-')
    if(!BYPASS){
      await page.waitForTimeout(+WAIT)
      await shot('boarding-'+name)
      const pending=await frame.evaluate(()=>[document.body.className,document.querySelector('#status').hidden,document.querySelector('#loadtrack').hidden])
      console.log(name,hit,pending)
      assert.ok(hit>0||id.startsWith('walk'))
      if(/^\d\d-\d\d$/.test(id)){
        assert.ok(pending[0].includes('tracing'),'No guide for '+id)
        const mask=await frame.locator('#study>div').evaluate(el=>getComputedStyle(el).maskImage)
        assert.ok(mask.includes('/line/'+id+'.webp'),'Wrong camera '+mask)
      }
      if(START){
        await page.locator('#back').click({timeout:4000})
        release()
        await page.waitForFunction(()=>document.body.dataset.ready==='home')
        await page.waitForTimeout(1100)
        assert.equal(await page.locator('iframe').count(),0)
        continue
      }
    }
    release()
    await frame.waitForFunction(()=>!document.body.hasAttribute('aria-busy')&&document.querySelector('#aircraft').dataset.stream==='complete',null,{timeout:40000})
    await page.waitForTimeout(545)
    await shot('inside-'+name)
    assert.equal(await frame.evaluate(()=>document.body.classList.contains('tracing')),false,'Stale guide '+id)
    if(PROBE&&id===LIST.split(',')[0]) {
      const survey = await frame.evaluate(async()=>{
        const {shots}=modelQA
        const title=document.getElementById('shot')
        const bar=title.closest('button')
        const n=document.querySelector('#navigation .line')
        const old=title.dataset.full||title.innerText, dry=[]
        for(const [id,shot] of Object.entries(shots)){
          if(window.shotQA)shotQA(shot)
          else title.innerText=shot.label
          const line=title.getBoundingClientRect()
          const clip=title.scrollWidth>title.clientWidth+1||line.height>40||n.scrollWidth>n.clientWidth+1
          dry.push({id,title:title.innerText,full:shot.label,width:Math.round(line.width),height:Math.round(line.height),
            available:bar.clientWidth,clip,scroll:title.scrollWidth})
        }
        if(window.shotQA)shotQA({label:old})
        else title.innerText=old
        return dry
      })
      const over=survey.filter(a=>a.clip)
      await fs.writeFile(path.join(out,'labels-'+width+'x'+height+'.json'),JSON.stringify(survey))
      console.log('labels',survey.length,'overflow',over.length,over.slice(0,4))
      assert.equal(over.length,0,'Clipped caption')
    }
  }
})
