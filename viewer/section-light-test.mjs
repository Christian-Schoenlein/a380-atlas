// Exercise transitions from a closed light field to an arbitrary cut.
// Capturing a stationary section alone misses failures while it streams.
import {chromium,webkit} from 'playwright'
import {gpuFlags} from './qa-gpu.mjs'
import {pathToFileURL} from 'node:url'
import path from 'node:path'
import fs from 'node:fs/promises'
import assert from 'node:assert/strict'
const {EXPLORER,WEBKIT,MOBILE,OUT}=process.env
const file=pathToFileURL(path.resolve(EXPLORER,'Explore A380.html')).href
const keys=process.argv.slice(2)
if(!keys.length)keys.push('02-01','10-01','19-05','43-01','50-10','01-25','48-01','37-04','02-08')
await fs.mkdir(OUT,{recursive:true})
const b=WEBKIT?await webkit.launch():await chromium.launch({channel:'chromium',headless:true,args:gpuFlags})
const viewport=MOBILE?{width:390,height:844}:{width:1440,height:900}
const page=await b.newPage({offline:true,isMobile:!!MOBILE,hasTouch:!!MOBILE,viewport})
const errors=new Set()
let phase='open'
const issue=m=>{
  const note=phase+' '+m.slice(0,200)
  if(!errors.has(note))console.error(note)
  errors.add(note)
}
page.on('pageerror',e=>issue(e.message))
page.on('console',m=>{if(m.type()==='error'||/GL_INVALID|INVALID_OPERATION/.test(m.text()))issue(m.text())})
page.on('requestfailed',q=>issue(q.url()))
page.setDefaultTimeout(45000)
const stable=(id,last=null)=>page.waitForFunction(([key,prev])=>{
  const a=document.getElementById('aircraft')
  return !a.hidden&&a.dataset.view===key&&+a.dataset.triangles>0&&+a.dataset.samples>=5&&
    a.dataset.revision!==prev&&!document.body.hasAttribute('aria-busy')
},[id,last])
const rev=()=>page.locator('#aircraft').getAttribute('data-revision')
const check=async tag=>{
  const error=await page.evaluate(()=>document.getElementById('aircraft').getContext('webgl2').getError())
  if(error)issue('WebGL '+error+' at '+tag)
}
try{
  for(const [i,key] of keys.entries()){
    phase=key+' open'
    if(!i)await page.goto(file+'#'+key,{waitUntil:'domcontentloaded'})
    else await page.evaluate(h=>location.hash=h,key)
    await stable(key)
    await check('open')
    const before=await rev()
    phase=key+' cut'
    await page.locator('#clip').click()
    await page.locator('[data-axis="0"]').click()
    await page.locator('#plane').focus()
    for(let n=0;n<3;n++)await page.keyboard.press('ArrowRight')
    await stable(key,before)
    await check('cut')
    await page.screenshot({path:path.join(OUT,key+'.png')})
    phase=key+' reverse'
    await page.locator('#reverse').click()
    await page.waitForTimeout(360)
    await check('reverse')
    phase=key+' close'
    const open=await rev()
    await page.locator('#endSlice').click()
    await stable(key,open)
    await check('close')
    console.log(key,before,open,await rev())
  }
  assert.deepEqual([...errors],[])
  console.log('PASS',keys.length,'live section cycles')
}finally{await b.close()}
