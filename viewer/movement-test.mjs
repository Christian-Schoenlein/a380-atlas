// Compare identical intermediate frames of a moving camera and the settled
// result. Unlike a timed screenshot this includes the frame during the drag.
import {chromium,webkit} from 'playwright'
import {inspectPage} from './qa-page.mjs'
import {gpuFlags,device} from './qa-gpu.mjs'
import {pathToFileURL} from 'node:url'
import fs from 'node:fs/promises'
import path from 'node:path'
import assert from 'node:assert/strict'
const {EXPLORER='build/Light lab',WEBKIT,MOBILE,OUT='qa/photometry/movement',TUNE='',FAST=''}=process.env
const {pageFile,html}=await inspectPage(EXPLORER,'orbit')
const browser=await (WEBKIT?webkit.launch({headless:true}):chromium.launch({channel:'chromium',headless:true,args:gpuFlags}))
const page=await browser.newPage({offline:true,isMobile:!!MOBILE,hasTouch:!!MOBILE,viewport:MOBILE?{width:390,height:844}:{width:1440,height:960}})
const issues=[]
page.on('pageerror',err=>issues.push(err.message))
page.on('console',m=>{if(m.type()==='error'||m.text().includes('GL_INVALID'))issues.push(m.text().slice(-800))})
page.on('requestfailed',q=>issues.push(q.url().slice(0,200)))
try{
  await fs.mkdir(OUT,{recursive:true})
  await fs.writeFile(pageFile,html,{flag:'wx'})
  const gpu=await device(page)
  await page.addInitScript(custom=>{window.LIGHT_TUNE=custom},JSON.parse(TUNE||'{}'))
  const results=[]
  for(const key of process.argv.slice(2)){
    if(!results.length)await page.goto(pathToFileURL(pageFile).href+'#'+key,{waitUntil:'domcontentloaded'})
    else await page.evaluate(k=>{location.hash=k},key)
    const settled=()=>page.waitForFunction(k=>{
      const c=document.getElementById('aircraft')
      return c&&!c.hidden&&c.dataset.view===k&&+c.dataset.triangles&&!document.body.hasAttribute('aria-busy')&&
        +c.dataset.samples===window.airframe.finish.count
    },key,{timeout:85000})
    await settled()
    const result=await page.evaluate(async fast=>{
      const T=window.Three,s=window.airframe,c=s.live,k=s.activeShot.id
      const center=s.orbit.target.clone(),offset=c.position.clone().sub(center),axis=new T.Vector3(0,0,1)
      const proj=c.projectionMatrix.clone()
      const ticks=[],scales=[]
      let then=performance.now()
      for(let i=0;i<36;i++){
        await new Promise(resolve=>requestAnimationFrame(resolve))
        const now=performance.now()
        ticks.push(now-then);then=now
        const angle=(i-32)*(fast?.012:.0033)
        c.position.copy(offset).applyAxisAngle(axis,angle).add(center)
        c.lookAt(center)
        s.range(c)
        proj.copy(c.projectionMatrix)
        s.draw()
        const delta=Math.max(...c.projectionMatrix.elements.map((n,j)=>Math.abs(n-proj.elements[j])))
        if(!(delta<1.e-9))throw Error('Projection leaked on frame '+i+' of '+k+' by '+delta)
        scales.push(s.finish.tracking?.active?s.finish.tracking.scale:0)
      }
      return {id:k,ticks,scales,eye:c.position.toArray(),projection:c.projectionMatrix.toArray(),
        frame:s.canvas.toDataURL('image/png').split(',')[1]}
    },!!FAST)
    const save=(ext,png)=>fs.writeFile(path.join(OUT,key+ext+'.png'),Buffer.from(png,'base64'))
    await save('',result.frame)
    delete result.frame
    await settled()
    const final=await page.evaluate(()=>{
      const s=window.airframe
      return {eye:s.live.position.toArray(),projection:s.live.projectionMatrix.toArray(),
        frame:s.canvas.toDataURL('image/png').split(',')[1]}
    })
    await save('-settled',final.frame)
    assert.deepEqual(result.eye,final.eye)
    assert.deepEqual(result.projection,final.projection)
    assert.equal(result.id,key)
    assert.equal(issues.length,0,issues.join('\n').slice(-650))
    const times=result.ticks.slice(6)
    console.log(key,'motion',result.scales.filter(Boolean).length,'scale',result.scales.at(-1),'fps',Math.round(times.length*1000/times.reduce((a,b)=>a+b)))
    results.push(result)
    await fs.writeFile(path.join(OUT,'motion.json'),JSON.stringify({gpu,results}))
  }
}finally{await fs.unlink(pageFile);await browser.close()}
