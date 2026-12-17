import {gpuFlags} from './qa-gpu.mjs'
// Sweep a freely controlled camera from outside to the cabin and back.
// Both pictures and exposure readings come from the wrapper used by pass-test.
import {chromium,webkit} from 'playwright'
import {inspectPage} from './qa-page.mjs'
import {pathToFileURL} from 'node:url'
import path from 'node:path'
import fs from 'node:fs/promises'
import assert from 'node:assert/strict'
const {EXPLORER='build/Light lab',WEBKIT,OUT='qa/photometry/rooms',TUNE='',CHECK=''}=process.env
const {pageFile,html}=await inspectPage(EXPLORER,'room')
const tests=[
 ['01-01',[[19.99,1.31,6.51],[28,1.22,6.39]]],
 ['01-21',[[-6.50,-15.,7.53],[6.06,0,6.65]]],
 ['19-01',[[6.677,-2.468,6.68],[5.372,-3.026,6.315]]],
 ['24-21',[[3.225,-.631,7.15],[2.394,-.46,6.649]]],
 ['25-16',[[-3,-7.2,7.0],[3.6,0,6.1]]],
 ['27-01',[[20.63,1.327,6.57],[29.24,.922,6.34]]],
 ['01-43',[[40.58,-36.92,16.0],[18.,-8.,6.4]]]
]
const out=path.resolve(OUT)
await fs.mkdir(out,{recursive:true})
const browser=WEBKIT?await webkit.launch({headless:true}):await chromium.launch({channel:'chromium',headless:true,args:gpuFlags})
const page=await browser.newPage({offline:true,viewport:{width:1180,height:855}})
const errors=[]
page.on('pageerror',err=>errors.push(String(err)))
page.on('console',m=>{if(m.type()==='error'||m.text().includes('GL_INVALID'))errors.push(m.text().slice(-600))})
try{
  await fs.writeFile(pageFile,html,{flag:'wx'})
  await page.addInitScript(settings=>{window.LIGHT_TUNE={samples:5,...settings}},JSON.parse(TUNE||'{}'))
  const results=[]
  for(const [key,pose] of tests){
    if(!results.length)await page.goto(pathToFileURL(pageFile).href+'#'+key,{waitUntil:'domcontentloaded'})
    else await page.evaluate(k=>{location.hash=k},key)
    await page.waitForFunction(k=>{
      const c=document.getElementById('aircraft')
      return c&&!c.hidden&&c.dataset.view===k&&+c.dataset.triangles&&!document.body.hasAttribute('aria-busy')&&+c.dataset.samples>=5
    },key,{timeout:85000})
    const start=await page.evaluate(async ([eye,at])=>{
      const s=window.airframe,cam=s.live
      const home=s.radiance.ev,world=cam.position.toArray(),anchor=s.orbit.target.toArray()
      cam.position.fromArray(eye);s.orbit.target.fromArray(at)
      s.orbit.update()
      clearTimeout(s.hold)
      await s.refresh()
      s.request()
      await new Promise(resolve=>requestAnimationFrame(resolve))
      return {home,world,anchor}
    },pose)
    await page.waitForFunction(()=>+window.airframe.canvas.dataset.samples>=5)
    const end=await page.evaluate(()=>{
      const s=window.airframe
      return {ev:s.radiance.ev,lens:s.live.position.toArray(),light:s.canvas.dataset.lighting}
    })
    await page.screenshot({path:path.join(out,key+'.jpg'),quality:96,style:'body > :not(#stage), #stage > :not(#aircraft){visibility:hidden !important;}'})
    const reset=await page.evaluate(async({world,anchor})=>{
      const s=window.airframe
      s.live.position.fromArray(world);s.orbit.target.fromArray(anchor)
      s.orbit.update();clearTimeout(s.hold)
      await s.refresh();s.request()
      await new Promise(resolve=>requestAnimationFrame(resolve))
      return s.radiance.ev
    },start)
    assert(Math.abs(start.home-reset)<.00001,key+' exposure changed on return')
    assert(end.lens.every((x,j)=>Math.abs(x-pose[0][j])<.001),key+' pose')
    if(CHECK)assert(Math.abs(end.ev-start.home)>.3,key+' no adaptation')
    assert.equal(errors.length,0,errors.join('\n'))
    console.log(key,start.home,end.ev,end.light)
    results.push({key,start,end,reset})
  }
  await fs.writeFile(path.join(out,'results.json'),JSON.stringify(results,null,2))
  console.log('PASS',results.length,'free camera excursions with round trips')
}finally{
  await browser.close()
  await fs.unlink(pageFile)
}
