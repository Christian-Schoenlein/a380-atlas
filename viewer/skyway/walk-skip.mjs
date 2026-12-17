// Hold the next area after entry to exercise scrubbing, resuming after
// a slow transfer, and leaving a paused tour before the files arrive.
import {test,home,out,MOBILE} from './qa.mjs'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import path from 'node:path'
const {BEFORE,TURN,BACK,HOLD=1940,TO=685,SETTLE}=process.env
await test(async({page,shot})=>{
  await page.addInitScript(()=>{
    if(parent===window)return
    if(window.__walkGate){__walkGate.installs++;return}
    const fetchOld=fetch
    let blocked=false,resume
    const gate=new Promise(r=>resume=r)
    const keys=[],returned=[]
    window.__walkGate={keys,returned,installs:1,resume:()=>{blocked=false;resume()}}
    window.fetch=async (name,...args)=>{
      if(blocked&&String(name).includes('/mesh-')){
        keys.push(name)
        await gate
        returned.push(name)
      }
      return fetchOld(name,...args)
    }
    addEventListener('skyway:stream',e=>{if(e.detail.phase==='preview')blocked=true})
  })
  await page.goto(home+'#walk/0')
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentDocument?.querySelector('#aircraft')?.dataset.stream==='preview',null,{timeout:35000})
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  const status=()=>frame.evaluate(()=>({
    keys:__walkGate.keys.length,
    installs:__walkGate.installs,
    pos:document.getElementById('aircraft').dataset.position,
    phase:document.getElementById('aircraft').dataset.stream,
    time:+document.getElementById('walkSeek').value,
    rev:+document.getElementById('aircraft').dataset.revision,
    visible:!document.getElementById('status').hidden
  }))
  const press=()=>frame.locator('#walkPlay')[MOBILE?'tap':'click']()
  await page.waitForTimeout(740)
  await shot('boarding')
  const before=await status()
  if(process.env.TRACE)await frame.evaluate(()=>{
    const p=globalThis.modelQA?.plane
    if(!p)return
    for(const [object,methods] of [[p,['refreshPlane','refresh','notify','failure']],[p.radiance,['prepare','assign']],[p.source,['load']]]){
      for(const key of methods){
        const fn=object[key]
        object[key]=function(...args){
          const log=when=>console.log(Math.round(performance.now()),key,when,p.ticket,p.revision,p.initial,p.course?.busy,p.course?.again,p.course?.hold,p.course?.valid(),p.walkSurveyOrigin?.x,p.live.position.x,typeof args[0]==='string'?args[0]:'')
          log('start')
          const result=fn.apply(this,args)
          if(result?.then)result.then(()=>log('end'),err=>console.log(key,String(err)))
          return result
        }
      }
    }
  })
  if(TURN)await press()
  else await frame.locator('#walkSeek').evaluate((input,n)=>{
    input.value=String(n)
    for(const key of ['input','change'])input.dispatchEvent(new Event(key,{bubbles:true}))
  },+TO)
  await page.waitForTimeout(+HOLD)
  const wait=await status()
  console.log('entry',before,'blocked',wait)
  await shot('held')
  assert(wait.keys)
  assert.equal(wait.rev,before.rev)
  if(!BEFORE){
    assert(wait.visible,'No indicator during the hold')
    if(TURN)assert(wait.time<200,'Outran the geometry')
  }
  if(BACK){
    await page.locator('#back').click()
    await page.waitForFunction(()=>document.body.dataset.ready==='home')
    assert.equal(await page.locator('iframe').count(),0)
    return
  }
  await frame.evaluate(()=>__walkGate.resume())
  try{
    await frame.waitForFunction(old=>+document.getElementById('aircraft').dataset.revision>old&&!document.body.hasAttribute('aria-busy'),wait.rev,{timeout:30000})
  }catch(error){
    await shot('failed')
    console.log('failed',await status(),await frame.evaluate(()=>({
      busy:document.body.getAttribute('aria-busy'),
      caption:document.getElementById('status').textContent,
      waiting:performance.getEntriesByType('resource').slice(-5).map(r=>[r.name.split('/').pop(),r.duration]),
      returned:__walkGate.returned,
      inflight:[...window.modelQA?.plane?.source?.inFlight.keys()||[]],
      phase:window.modelQA?.plane?.course?.busy,
      again:window.modelQA?.plane?.course?.again
    })))
    throw error
  }
  await page.waitForTimeout(SETTLE?+SETTLE:1160)
  const after=await status()
  if(!TURN)assert.equal(after.time,+TO)
  else if(!BEFORE)assert(after.time>wait.time)
  await shot('continued')
  console.log('resumed',after)
  await fs.writeFile(path.join(out,'skip.json'),JSON.stringify({before,wait,after}))
})
