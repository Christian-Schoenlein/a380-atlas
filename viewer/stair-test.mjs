// Cross cached data boundaries with a stationary observer. Jitter only the
// sample selector by a millimetre. Camera, draw list and tone curve must
// remain identical so any measured jump is due to paging alone.
import {chromium,webkit} from 'playwright'
import {inspectPage} from './qa-page.mjs'
import {gpuFlags,device} from './qa-gpu.mjs'
import {pathToFileURL} from 'node:url'
import path from 'node:path'
import fs from 'node:fs/promises'
import assert from 'node:assert/strict'
const {EXPLORER='build/Light lab',WEBKIT,MOBILE,OUT='qa/photometry/landings',CHECK,TUNE=''}=process.env
const {pageFile,html}=await inspectPage(EXPLORER,'landings')
const browser=await (WEBKIT?webkit.launch({headless:true}):chromium.launch({channel:'chromium',headless:true,args:gpuFlags}))
const page=await browser.newPage({offline:true,isMobile:!!MOBILE,hasTouch:!!MOBILE,viewport:MOBILE?{width:390,height:844}:{width:1200,height:800}})
const issues=[]
page.on('pageerror',err=>issues.push(err.message))
page.on('console',m=>{if(m.type()==='error'||m.text().includes('GL_INVALID'))issues.push(m.text().slice(-800))})
page.on('requestfailed',q=>issues.push(q.url().slice(0,200)))
try{
  await fs.mkdir(OUT,{recursive:true})
  await fs.writeFile(pageFile,html,{flag:'wx'})
  await device(page)
  await page.addInitScript(custom=>{window.LIGHT_TUNE={samples:5,delay:5,...custom}},JSON.parse(TUNE||'{}'))
  await page.goto(pathToFileURL(pageFile).href+'#01-18',{waitUntil:'domcontentloaded'})
  const settled=()=>page.waitForFunction(()=>+document.getElementById('aircraft').dataset.samples===5,undefined,{timeout:85000})
  await settled()
  const points=await page.evaluate(()=>{
    const a=window.catalogue.walk.stairs.map(steps=>steps.reduce((r,p)=>Math.abs(p[2]-7.8)<Math.abs(r[2]-7.8)?p:r,steps[0]))
    return [
      ['front',[a[0][0],a[0][1],7.8],a[0][3],.3,'z'],
      ['front-down',[a[0][0],a[0][1],7.8],a[0][3]+Math.PI,-.52,'z'],
      ['aft',[a[1][0],a[1][1],7.8],a[1][3]+.36,.3,'z'],
      ['aft-down',[a[1][0],a[1][1],7.8],a[1][3]+Math.PI-.3,-.52,'z'],
      ['lower',[18.93,0,5],0.,-.59,'z'],
      ['main',[21,1.33,6.52],0.,-.07,'x'],
      ['upper',[27,-.96,9.41],Math.PI,-.15,'x'],
      ['lower-edge',[12,1.18,4.35],Math.PI,-.2,'x']
    ]
  })
  for(const [id,p,yaw,pitch,axis] of points){
    await page.evaluate(async({p,yaw,pitch})=>{
      const s=window.airframe
      s.live.position.fromArray(p)
      s.orbit.target.copy(s.live.position).add(s.gaze(yaw,pitch))
      s.orbit.update()
      clearTimeout(s.hold)
      await s.refresh();s.request()
      await new Promise(resolve=>requestAnimationFrame(resolve))
    },{p,yaw,pitch})
    await settled()
    const pair=[]
    for(const dir of [-1,1]){
      const slots=await page.evaluate(async({dir,axis})=>{
        const s=window.airframe,c=s.radiance.cabin,q=s.live.position[axis]
        if(!c.current)throw Error('Missing cabin cache')
        s.live.position[axis]=q+dir*.001
        await c.surface.set(c.current,s.radiance.meta.surface)
        s.live.position[axis]=q
        s.draw()
        return c.surface.slots.map(v=>v?.id).sort()
      },{dir,axis})
      await settled()
      const png=await page.evaluate(()=>window.airframe.canvas.toDataURL('image/png').split(',')[1])
      const bytes=Buffer.from(png,'base64')
      pair.push({slots,bytes})
      await fs.writeFile(path.join(OUT,id+(dir<0?'-left':'-right')+'.png'),bytes)
    }
    const equal=pair[0].bytes.equals(pair[1].bytes)
    console.log(id,pair[0].slots.join(','),pair[1].slots.join(','),equal?'equal':'different')
    if(CHECK)assert(equal,'Lighting jump at '+id)
    assert.equal(issues.length,0,issues.join('\n'))
  }
}finally{await fs.unlink(pageFile);await browser.close()}
