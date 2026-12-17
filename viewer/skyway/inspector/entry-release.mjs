// Follow the same two public room links and use the real controls.
// No debug globals, camera injection or timing changes to the site.
import {test,home,out,MOBILE} from '../qa.mjs'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import path from 'node:path'

const {BASE}=process.env
await test(async({page,shot})=>{
  const results=[]
  for(const id of ['01-25','01-35']){
    await page.goto('about:blank')
    await page.goto(home+'#model/'+id,{waitUntil:'domcontentloaded'})
    await page.waitForFunction(()=>document.querySelector('iframe')?.contentDocument?.querySelector('#aircraft'))
    const frame=page.frames().find(f=>f.url().includes('model.html'))
    await frame.waitForFunction(()=>document.querySelector('#aircraft').dataset.stream==='complete'&&
      !document.body.hasAttribute('aria-busy'),null,{timeout:85000})
    const canvas=frame.locator('#aircraft')
    await canvas.focus()
    await page.waitForTimeout(1450)
    await shot(id+'-still')
    if(MOBILE)await frame.locator('.commands').tap()
    await frame.evaluate(()=>{
      if(window.modelQA)throw Error('Use a release build')
      const canvas=document.getElementById('aircraft')
      const log=window.entryFrames=[]
      function start(){
        const now=performance.now()
        function sample(){
          const covered=document.body.matches('.waiting,.refocusing,.tracing,[aria-busy=true]')||
            !document.querySelector('#status').hidden||canvas.hidden
          const ms=Math.round(performance.now()-now)
          log.push({ms,covered,stream:canvas.dataset.stream,pose:canvas.dataset.position})
          if(ms<5000)requestAnimationFrame(sample)
        }
        requestAnimationFrame(sample)
      }
      document.addEventListener('keydown',start,{once:true,capture:true})
      document.querySelector('[data-mode=walk]').addEventListener('click',start,{once:true,capture:true})
    })
    if(MOBILE)await frame.locator('[data-mode=walk]').tap()
    else{
      await page.keyboard.down('w')
      await page.waitForTimeout(145)
      await page.keyboard.up('w')
    }
    await frame.waitForFunction(()=>entryFrames.at(-1)?.ms>=315)
    await shot(id+'-first')
    await frame.waitForFunction(()=>entryFrames.at(-1)?.ms>=1800&&
      !document.body.hasAttribute('aria-busy')&&document.querySelector('#aircraft').dataset.position&&
      document.querySelector('#aircraft').dataset.stream==='complete',null,{timeout:70000})
    await page.waitForTimeout(290)
    await shot(id+'-settled')
    const row=await frame.evaluate(id=>{
      const first=entryFrames.find(f=>f.pose)
      const last=entryFrames.at(-1)
      return {id,first,covered:entryFrames.filter(f=>f.covered).length,
        blank:entryFrames.filter(f=>f.stream!=='complete').length,last,
        frames:entryFrames.length,hash:location.hash}
    },id)
    console.log(JSON.stringify(row))
    results.push(row)
    if(!BASE){
      assert.equal(row.covered,0)
      assert.equal(row.blank,0)
      assert(row.first?.pose&&row.last.pose)
      if(!MOBILE)assert.notEqual(row.first.pose,row.last.pose)
      assert.match(row.hash,/^#walk\//)
    }
  }
  await fs.writeFile(path.join(out,'entry.json'),JSON.stringify(results,null,2))
})
