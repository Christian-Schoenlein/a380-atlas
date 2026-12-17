// Real browser downloads, including selection and toggling back to all parts.
import {chromium,webkit} from 'playwright'
import fs from 'node:fs/promises'
import path from 'node:path'
import {fileURLToPath,pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..')
const {WEBKIT,MOBILE,DRAWING,OUT}=process.env
const out=path.resolve(root,'qa',OUT||'cad-check')
await fs.mkdir(out,{recursive:true})
const source=path.resolve(root,DRAWING||'build/table/Proof.html')
const browser=WEBKIT?await webkit.launch({headless:true}):await chromium.launch({channel:'chromium',headless:true})
const page=await browser.newPage({viewport:MOBILE?{width:390,height:844}:{width:1440,height:900},isMobile:!!MOBILE,
 hasTouch:!!MOBILE,offline:true,acceptDownloads:true})
const errors=[]
page.on('pageerror',m=>{console.log(m.message.slice(0,200));errors.push(m.message.slice(0,200))})
page.on('request',q=>{if(/^https?:/.test(q.url()))errors.push(q.url().slice(0,120))})
const $=q=>page.locator(q),key=k=>page.keyboard.press(k)
const click=async q=>MOBILE?$(q).tap():$(q).click()
const ready=async()=>{
 await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(true)))))
 await page.waitForFunction(()=>document.getElementById('sheet').dataset.ready==='true')
}
const shot=async n=>page.screenshot({path:path.join(out,n+'.jpg'),quality:95})
const save=async(ext)=>{
 const pending=page.waitForEvent('download',{timeout:14000})
 await click(ext==='dxf'?'#saveDxf':'#saveSvg')
 const item=await pending,name=item.suggestedFilename()
 assert(name.endsWith('.'+ext),name)
 const dest=path.join(out,name)
 await item.saveAs(dest)
 const size=(await fs.stat(dest)).size
 assert(size>500)
 console.log('Saved',name,size,'bytes')
}
const test=async(q,id)=>{
 await $('#goto').fill(q);await key('Enter');await ready()
 const current=await $('#sheet').getAttribute('data-station')
 assert.equal(Number(current),id)
 await click('#export')
 await $('#saveCut[open]').waitFor()
 if(q==='71A'){
  assert(await $('#scope').isVisible())
  assert((await $('#saveMeta').textContent()).startsWith('71A · '))
  await shot('part')
  if(!MOBILE)await key(']')
  assert.equal(await $('#sheet').getAttribute('data-station'),current)
  await save('dxf');await save('svg')
  await click('[data-scope=all]')
  assert((await $('#saveMeta').textContent()).startsWith('Complete cross section'))
 }else assert(!(await $('#scope').isVisible()))
 await shot('section-'+id)
 await save('dxf');await save('svg')
 await click('#saveCut form button')
}
try{
 await page.goto(pathToFileURL(source).href+'#Scan')
 await ready()
 await test('71A',28880)
 await test('0.055',55)
 await test('34.635',34635)
 await test('72.618',72618)
 await test('24.064',24064)
 for(const [w,h]of [[320,568],[568,320],[667,375],[844,390],[390,844],[768,1024],[1440,900]]){
   await page.setViewportSize({width:w,height:h})
   await $('#goto').fill('71A');await key('Enter');await ready()
   if(!MOBILE)await key('e');else await click('#export')
   await $('#saveCut[open]').waitFor()
   const miss=await $('#saveCut').evaluate(el=>{
     const buttons=[...el.querySelectorAll('button')]
     return buttons.filter(b=>{
      const r=b.getBoundingClientRect()
      return r.left<0||r.right>innerWidth+.01||r.top<0||r.bottom>innerHeight+.01||!b.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))
     }).map(b=>b.id||b.textContent)
   })
   await shot('width-'+w)
   assert.deepEqual(miss,[],w+'x'+h)
   await click('#saveCut form button')
 }
 assert.deepEqual(errors,[])
 console.log('Section downloads passed',WEBKIT?'WebKit':'Chromium',MOBILE?'mobile':'desktop')
} catch(error){await shot('failure');throw error} finally{await browser.close()}
