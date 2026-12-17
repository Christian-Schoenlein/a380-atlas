import {gpuFlags} from './qa-gpu.mjs'
// Motion and lighting check. The release interaction suite covers individual
// selections. Measure actual changes presented while orbiting and playing.
import {chromium,webkit} from 'playwright'
import fs from 'node:fs/promises'
import path from 'node:path'
import {fileURLToPath,pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..')
const {WEBKIT,MOBILE,POCKET,OUT}=process.env
const out=path.resolve(root,'qa',OUT||'pocket-light')
const file=path.resolve(root,POCKET||'build/pocket-light/A380 Pocket.html')
const browser=WEBKIT?await webkit.launch():await chromium.launch({channel:'chromium',headless:true,args:gpuFlags})
try{
  await fs.mkdir(out,{recursive:true})
  const page=await browser.newPage({offline:true,isMobile:!!MOBILE,hasTouch:!!MOBILE,
    viewport:MOBILE?{width:390,height:844}:{width:1440,height:900}})
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message.slice(0,200)))
  page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,500))})
  page.on('requestfailed',q=>errors.push(q.url().slice(0,120)))
  await page.goto(pathToFileURL(file).href)
  assert.equal(await page.evaluate(()=>[...document.images].filter(i=>i.src&&!i.src.startsWith('data:')).length),0)
  const start=Date.now()
  await page.locator('#open3d').click()
  await page.waitForFunction(()=>+document.getElementById('pocketModel').dataset.revision>0)
  const report={file,loadMs:Date.now()-start}
  const shot=async n=>{
    await page.waitForTimeout(300)
    const png=await page.locator('#orbitFrame').screenshot({path:path.join(out,'lighting-'+n+'.png')})
    // Draw calls alone do not catch an unsupported LUT format (black model).
    if(['whole','cut','parts','engine2'].includes(n)){
      const coverage=await page.evaluate(async data=>{
        const i=new Image()
        i.src='data:image/png;base64,'+data
        await i.decode()
        const c=document.createElement('canvas'),ctx=c.getContext('2d')
        c.width=240;c.height=160
        ctx.drawImage(i,0,0,c.width,c.height)
        const x=ctx.getImageData(0,30,240,100).data
        let lit=0
        for(let j=0;j<x.length;j+=4)if(x[j]>170&&x[j+1]>170&&x[j+2]>170)lit++
        return lit/24000
      },png.toString('base64'))
      assert(coverage>.006,'No illuminated model in '+n)
    }
  }
  async function measure(orbit){
    return page.evaluate(async orbit=>{
      const c=document.getElementById('pocketModel'),r=c.getBoundingClientRect()
      const move=(type,x,y)=>c.dispatchEvent(new PointerEvent(type,{bubbles:true,isPrimary:true,pointerType:'mouse',
        pointerId:23,clientX:r.x+r.width*x,clientY:r.y+r.height*y,buttons:type==='pointerup'?0:1,button:0}))
      // Bypass pointer capture only on this synthetic input stream.
      const capture=c.setPointerCapture,release=c.releasePointerCapture
      c.setPointerCapture=c.releasePointerCapture=()=>{}
      if(orbit)move('pointerdown',.3,.5)
      const frame=()=>new Promise(requestAnimationFrame)
      let then=await frame(),t=then,start=+c.dataset.revision
      let x=.3,y=.5
      do{
        if(orbit){
          x=.3+.4*(t-then)/1650;y=.5+.09*Math.sin((t-then)/360)
          move('pointermove',x,y)
        }
        t=await frame()
      }while(t-then<1650)
      if(orbit)move('pointerup',x,y)
      c.setPointerCapture=capture;c.releasePointerCapture=release
      return {elapsed:t-then,frames:+c.dataset.revision-start,fps:+((+c.dataset.revision-start)*1000/(t-then)).toFixed(1)}
    },orbit)
  }
  await shot('whole')
  report.orbit=await measure(true)
  await shot('underside')
  await page.locator('[data-form=cut]').click()
  await shot('cut')
  await page.locator('[data-form=parts]').click()
  await page.waitForFunction(()=>document.getElementById('pocketModel').dataset.spread==='1000')
  await shot('parts')
  await page.locator('#assemblyPlay').click()
  report.assembly=await measure(false)
  await page.locator('#assemblyPlay').click()
  for(const id of ['engine2','flight','btL','upper','rad','tailL']){
    await page.locator('#groupSelect').selectOption(id)
    await shot(id)
  }
  assert.deepEqual(errors,[])
  assert(report.orbit.frames>0&&report.assembly.frames>0)
  await fs.writeFile(path.join(out,'motion.json'),JSON.stringify(report,null,2))
  console.log(report)
}finally{await browser.close()}
