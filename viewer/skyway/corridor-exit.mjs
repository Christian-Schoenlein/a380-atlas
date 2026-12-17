// The rail is optional. Cut its transfer, walk off the line on foot,
// jump to the other deck and return home while a different area is held.
import {test,home,out,MOBILE} from './qa.mjs'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import path from 'node:path'

const {FAIL='',FROM=685,ABANDON,INPUT='walkMain',CHECK}=process.env
await test(async({page,shot})=>{
  await page.addInitScript(failure=>{
    if(window===parent||window.routeMeter)return
    let finish
    const gate=new Promise(r=>finish=r)
    const meter=window.routeMeter={waiting:0,broken:0,seen:0,hold:false,release:()=>{meter.hold=false;finish()}}
    const original=fetch
    let one
    window.fetch=async (url,...args)=>{
      if(String(url).includes('dawn/corridor/')){
        meter.seen++
        if(failure==='plan'&&String(url).endsWith('/plan.bin')){
          meter.broken++
          return new Response(new Uint8Array(8))
        }
        if(failure==='mesh'&&String(url).includes('/mesh-')){
          if(!one)one=url
          if(one===url){
            meter.broken++
            return new Response(new Uint8Array(13))
          }
        }
      }
      if(meter.hold&&String(url).includes('Atlas/stream/mesh-')){
        meter.waiting++
        await gate
      }
      return original.call(window,url,...args)
    }
  },FAIL)
  await page.goto(home+'#walk/'+FROM)
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentDocument?.querySelector('#aircraft')?.dataset.stream==='complete',null,{timeout:49000})
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  const status=()=>frame.evaluate(()=>{
    const canvas=document.getElementById('aircraft')
    const p=window.modelQA?.plane
    return {...routeMeter,release:null,frame:+canvas.dataset.revision,stepping:p?.course?.trimmed,free:p?.course?.free,
      manual:p?.walk?.manual,pos:canvas.dataset.position,busy:document.body.hasAttribute('aria-busy'),phase:canvas.dataset.stream}
  })
  const press=async id=>frame.locator('#'+id)[MOBILE?'tap':'click']()
  await page.waitForTimeout(330)
  const start=await status()
  console.log('entry',start)
  assert(start.seen>0)
  assert.equal(!!start.broken,!!FAIL)
  if(CHECK)assert.equal(!!start.stepping,!FAIL)
  await shot('on-route')
  if(!FAIL)await frame.evaluate(()=>routeMeter.hold=true)
  if(INPUT==='keyboard'){
    await frame.locator('#aircraft').click({position:{x:127,y:170},force:true})
    await page.keyboard.down('w')
    await page.waitForTimeout(630)
    await page.keyboard.up('w')
  }else await press(INPUT)
  if(!FAIL){
    await frame.waitForFunction(()=>routeMeter.waiting>0,null,{timeout:4500})
    await page.waitForTimeout(640)
    await shot('between')
    const held=await status()
    console.log('held',held)
    assert.equal(held.frame,start.frame)
    assert.equal(held.busy,INPUT!=='keyboard','Only a jump to another deck needs a loading state')
    if(INPUT==='keyboard'){
      const p=held.pos.split(',').map(Number),before=start.pos.split(',').map(Number)
      const moved=Math.hypot(...p.slice(0,3).map((v,i)=>v-before[i]))
      assert(moved>.06&&moved<.76,'Lost the first step or left the buffered route')
    }
    if(ABANDON){
      await page.locator('#back')[MOBILE?'tap':'click']()
      await page.waitForFunction(()=>document.body.dataset.ready==='home')
      assert.equal(await page.locator('iframe').count(),0)
      return
    }
    await frame.evaluate(()=>routeMeter.release())
  }
  await frame.waitForFunction(n=>+document.getElementById('aircraft').dataset.revision>n&&!document.body.hasAttribute('aria-busy'),start.frame,{timeout:29000})
  await page.waitForTimeout(480)
  const after=await status()
  console.log('stepped off',after)
  if(CHECK){
    assert(!after.stepping)
    assert(after.manual)
  }
  assert.notEqual(after.pos,start.pos)
  await shot('manual')
  await press('walkPlay')
  await page.waitForTimeout(1140)
  await press('walkPlay')
  await page.waitForTimeout(275)
  const end=await status()
  console.log('rejoined',end)
  assert.notEqual(end.pos,after.pos)
  await fs.writeFile(path.join(out,'transition.json'),JSON.stringify({start,after,end}))
  await shot('rejoined')
})
