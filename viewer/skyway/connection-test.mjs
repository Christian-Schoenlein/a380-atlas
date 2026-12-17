// Time the actual jump from the intro into a different renderer, including
// the catalogue. Browser caches disabled so any repeat fetch is visible.
import {test,home,out,WEBKIT,MOBILE} from './qa.mjs'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import path from 'node:path'

const {RATE,RTT,CPU,SKIP,SAVE,VIEW='model/25-15'}=process.env
await test(async({page,shot})=>{
  if(!WEBKIT){
    const cdp=await page.context().newCDPSession(page)
    await cdp.send('Network.enable')
    await cdp.send('Network.setCacheDisabled',{cacheDisabled:true})
    if(RATE)await cdp.send('Network.emulateNetworkConditions',{offline:false,latency:+RTT||50,downloadThroughput:+RATE*125000,uploadThroughput:+RATE*31250,connectionType:'cellular4g'})
    if(CPU)await cdp.send('Emulation.setCPUThrottlingRate',{rate:+CPU})
  }
  if(SAVE)await page.addInitScript(()=>Object.defineProperty(navigator,'connection',{value:{saveData:true}}))
  const now=()=>Math.round(performance.now()-start)
  const records=[],start=performance.now()
  page.on('request',req=>{
    const u=new URL(req.url())
    records.push([now(),u.pathname.split('/').pop()])
  })
  const click=selector=>MOBILE?page.tap(selector):page.click(selector)
  const ready=v=>page.waitForFunction(v=>document.body.dataset.ready===v,v,{timeout:85000})
  const index=()=>records.filter(([,path])=>/^(?:catalogue|radiance)\.bin$/.test(path))
  await page.goto(home)
  await ready('home')
  await page.waitForTimeout(475)
  assert.equal(index().length,0)
  const explore=now()
  await click('#explore')
  await ready('tour')
  if(SKIP){
    await click('#flight')
    await click('#skip')
  }
  await ready('flight')
  const orbit=now()
  assert(!records.some(([t,p])=>p==='model.js'||p==='model.html'))
  if(!SKIP)assert.equal(index().length,SAVE?0:2)
  await page.waitForTimeout(410)
  await click('#inside')
  await page.locator('#directory[open]').waitFor()
  await page.waitForTimeout(930)
  const tap=now()
  await click('#cards [data-view="'+VIEW+'"]')
  await ready(VIEW)
  const inner=page.frames().find(f=>f.url().includes('model.html'))
  const stream=()=>document.getElementById('aircraft').dataset.stream
  await inner.waitForFunction(()=>['preview','complete'].includes(document.getElementById('aircraft')?.dataset.stream),null,{timeout:75000})
  const first=now()
  const mode=await inner.evaluate(stream)
  await page.waitForTimeout(560)
  await shot('arrive')
  const summary={explore,orbit,tap,first,delay:first-tap,mode,index:index()}
  console.log(summary)
  await fs.writeFile(path.join(out,'connection.json'),JSON.stringify({summary,records},null,2))
  assert.equal(index().length,2)
  await click('#back')
  await page.locator('#directory[open]').waitFor()
  await click('#cancel')
  await ready('flight')
  await click('#back')
  await ready('home')
})
