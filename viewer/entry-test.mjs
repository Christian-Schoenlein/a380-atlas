import {chromium,webkit} from 'playwright'
import fs from 'node:fs/promises'
import path from 'node:path'
import {fileURLToPath,pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'

const root=path.dirname(path.dirname(fileURLToPath(import.meta.url)))
const folder=path.resolve(process.env.EXPLORER||path.join(root,'output'))
const out=path.resolve(root,'qa',process.env.OUT||'entry')
const draft=!!process.env.DRAFT, small=!!process.env.SMALL
const hardware=process.env.WEBKIT?'WebKit':'Chromium'
const file=pathToFileURL(path.join(folder,draft?'Welcome proof.html':'Start here.html')).href
await fs.mkdir(out,{recursive:true})
const browser=hardware==='WebKit'?await webkit.launch({headless:true}):await chromium.launch({channel:'chromium',headless:true})
const mobile=!!process.env.MOBILE
const viewport=mobile?{width:390,height:844}:{width:1440,height:900}
const page=await browser.newPage({viewport,deviceScaleFactor:1,isMobile:mobile,hasTouch:mobile,offline:true})
const errors=[],requests=[]
page.on('pageerror',err=>errors.push(err.message))
page.on('request',req=>{if(/^https?:/.test(req.url()))requests.push(req.url())})
page.setDefaultTimeout(20000)
const $=q=>page.locator(q)
async function capture(name,fullPage=false){
 await page.waitForFunction(()=>[...document.images].every(x=>x.complete&&x.naturalWidth))
 await page.evaluate(()=>document.fonts.ready)
 await page.waitForTimeout(300)
 await page.screenshot({animations:'disabled',path:path.join(out,name+'.jpg'),quality:92,fullPage})
 const measure=await page.evaluate(()=>{
  const e=document.documentElement
  return {x:e.scrollWidth-e.clientWidth,y:e.scrollHeight-e.clientHeight,top:window.scrollY}
 })
 console.log(name,measure)
 assert.ok(measure.x<=1,'horizontal document overflow')
 if(!fullPage)assert.equal(measure.top,0)
 if(name==='01-home')assert.ok(measure.y<2)
}
async function tab(id){
 await $('nav [href="#'+id+'"]').click()
 await $('#'+id).waitFor({state:'visible'})
 assert.equal(await $('nav [aria-current=page]').getAttribute('href'),'#'+id)
}
try{
 await page.goto(file,{waitUntil:'load'})
 await capture('01-home')
 const refs=await page.evaluate(()=>[...document.links].map(a=>a.href).filter(u=>u.startsWith('file:')))
 const unique=[...new Set(refs.map(href=>fileURLToPath(href)))]
 for(const name of unique){
  assert.ok(name.startsWith(folder+path.sep),name)
  if(draft&&['Sources.md','A380 Sources.zip'].includes(path.basename(name)))continue
  if(draft&&path.basename(name)==='A380 Drawings.html'){
    assert((await fs.stat(path.join(root,'build/table/Proof.html'))).size>10e6)
    continue
  }
  assert.ok((await fs.stat(name)).size>0,name)
 }
 assert.equal(await $('#rail a').count(),small?16:17)
 assert.ok(await $('#prev').isDisabled())
 await $('#next').click()
 await page.waitForFunction(()=>document.querySelector('#rail').scrollLeft>40)
 await page.waitForFunction(()=>!document.querySelector('#prev').disabled)
 await page.waitForTimeout(500)
 await capture('02-more')
 await $('#prev').click()
 await page.waitForFunction(()=>document.querySelector('#rail').scrollLeft<2)
 if(!small){
  await tab('drawings')
  assert.equal(await $('#docs a').count(),2)
  assert.equal(await $('#drawings .actions [href$="Drawings.html#Scan"]').count(),1)
  assert.equal(await $('#drawings .actions [href$="Drawings.html"]').count(),1)
  await capture('03-drawings',true)
  await tab('files')
  assert.equal(await $('a.file').count(),14)
  assert.equal(await $('a.file[download="A380 Sections.blend"]').count(),1)
  assert.equal(await $('a.file[href*="Pocket.html"]:not([download])').count(),1)
  assert.equal(await $('[rel=ar]').count(),3)
  await capture('04-files',true)
  await tab('films')
  assert.equal(await $('#movies button').count(),4)
  await capture('05-films',true)
  for(const [index,seconds]of [24,16,55,2301/24].entries()){
   const b=$('#movies button').nth(index)
   await b.click()
   assert.equal(await b.getAttribute('aria-pressed'),'true')
   if(await $('#download').isHidden()){
    assert.ok(draft)
    continue
   }
   await page.waitForFunction(()=>{const v=document.querySelector('video');return v.error||v.currentTime>.04})
   const info=await page.evaluate(()=>{
    const v=document.querySelector('video');v.pause()
    return [v.duration,v.videoWidth,v.videoHeight,v.error?.message]
   })
   console.log(index+1,info)
   assert.ok(!info[3],info[3])
   assert.ok(Math.abs(info[0]-seconds)<.05)
   assert.deepEqual(info.slice(1,3),[1920,1104])
   await page.evaluate(()=>{const v=document.querySelector('video');v.currentTime=v.duration*.41})
   await page.waitForFunction(()=>{const v=document.querySelector('video');return !v.seeking&&v.readyState>=2})
   await capture('06-player-'+index,true)
  }
  await tab('aircraft')
  assert.ok(await $('video').evaluate(v=>v.paused))
  await page.goBack()
  await $('#films').waitFor({state:'visible'})
  await $('.brand').click()
  await $('#aircraft').waitFor({state:'visible'})
 }else assert.ok(await $('nav').isHidden())
 if(!mobile){
  for(const [w,h] of [[1280,720],[1060,880],[1024,768],[834,1194],[769,620],[700,1024],[390,844],[375,667],[320,568]]){
   await page.setViewportSize({width:w,height:h})
   await capture('07-size-'+w,true)
  }
 }
 assert.deepEqual(errors,[])
 assert.deepEqual(requests,[])
 console.log('PASS',hardware,mobile?'phone':'desktop','offline',unique.length,'paths')
}finally{
 if(errors.length)console.log(errors)
 await browser.close()
}
