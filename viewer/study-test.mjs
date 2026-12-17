// File-URL regression test. It deliberately runs offline, including for the copied book.
import {chromium,webkit} from 'playwright'
import fs from 'node:fs/promises'
import path from 'node:path'
import {fileURLToPath,pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..')
const {WEBKIT,MOBILE,DRAFT,BEFORE,REVEAL,EXPLORER,BOOK}=process.env
const out=path.resolve(root,'qa',process.env.OUT||'images-proof')
await fs.mkdir(out,{recursive:true})
const folder=EXPLORER?path.resolve(EXPLORER):path.join(root,DRAFT?'build/preview':'output')
const file=BEFORE||REVEAL?path.join(folder,'Explore A380.html'):BOOK?path.resolve(BOOK):path.join(root,DRAFT?'qa/reveal/Draft.html':'output/Inside A380.html')
const url=pathToFileURL(file).href
const view=MOBILE?{width:390,height:844}:{width:1440,height:900}
const browser=WEBKIT?await webkit.launch({headless:true}):await chromium.launch({channel:'chromium',headless:true,args:['--enable-gpu','--use-angle=metal']})
const page=await browser.newPage({viewport:view,isMobile:!!MOBILE,hasTouch:!!MOBILE,offline:true})
const errors=[]
page.on('pageerror',m=>errors.push(m.message))
page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,200))})
page.on('requestfailed',q=>errors.push(q.url().slice(0,120)))
page.on('request',q=>{if(/^https?:/.test(q.url()))errors.push(q.url().slice(0,120))})
const wait=ms=>page.waitForTimeout(ms)
const $=q=>page.locator(q),key=k=>page.keyboard.press(k)
const shot=async n=>{await wait(250);await page.screenshot({path:path.join(out,n+'.png')})}
const hash=async q=>createHash('sha256').update(await $(q).screenshot()).digest('hex')
const complete=async (q)=>page.waitForFunction(q=>{
  const n=document.querySelector(q)
  return n?.complete&&n.naturalWidth&&!n.hidden&&!document.body.hasAttribute('aria-busy')
},q)
const drag=async (a,b,y)=>{await page.mouse.move(a,y);await page.mouse.down();await page.mouse.move(b,y,{steps:10});await page.mouse.up()}
const checkWidth=async()=>assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
const photo=async key=>{
  if(page.url()==='about:blank')await page.goto(url+'#photo/'+key)
  else await page.evaluate(id=>location.hash='photo/'+id,key)
  await page.waitForFunction(id=>document.querySelector('#image')?.getAttribute('src')?.includes(id),key)
  await complete('#image')
}
try{
  if(BEFORE||REVEAL){
    await photo('41-01');await checkWidth();await shot('01-open')
    if(BEFORE){await photo('41-08');await shot('02-engine')}
    else {
      await $('#compare').click()
      await complete('#shellImage')
      assert.equal(await $('#compare').getAttribute('aria-pressed'),'true')
      await shot('02-pair')
      const a=await $('#splitGrip').boundingBox()
      const before=await hash('#stage')
      await drag(a.x+a.width/2,view.width*.18,a.y+a.height/2)
      assert.notEqual(before,await hash('#stage'))
      assert(Math.abs(Number(await $('#splitGrip').getAttribute('aria-valuenow'))-18)<4)
      await shot('03-mostly-closed')
      await $('#splitGrip').focus()
      await key('Home');assert.equal(await $('#splitGrip').getAttribute('aria-valuenow'),'0')
      await key('ArrowRight');assert.equal(await $('#splitGrip').getAttribute('aria-valuenow'),'5')
      await key('End');assert.equal(await $('#splitGrip').getAttribute('aria-valuenow'),'100')
      await key('ArrowLeft');assert.equal(await $('#splitGrip').getAttribute('aria-valuenow'),'95')
      await key('r')
      if(MOBILE){
        const tap=()=>page.touchscreen.tap(view.width*.29,view.height*.5)
        await tap();await tap()
      }else{
        await page.mouse.move(view.width*.4,view.height*.5);await page.mouse.wheel(0,-120)
      }
      await wait(180)
      assert(await page.evaluate(()=>{
        const s=id=>document.getElementById(id).style.transform
        return s('image')===s('shellImage')&&!s('image').includes('scale(1)')
      }))
      await shot('04-zoom')
      for(let i=2;i<=11;i++){
        const key='41-'+String(i).padStart(2,'0')
        await $('#next').click()
        await page.waitForFunction(key=>document.querySelector('#image').getAttribute('src').includes(key),key)
        await complete('#shellImage')
        assert((await $('#shellImage').getAttribute('src')).includes(key))
        if(i===8)await shot('05-engine')
        await checkWidth()
      }
      await $('#compare').click();assert(!(await $('#splitGrip').isVisible()))
      await photo('01-48');assert(!(await $('#compare').isVisible()))
      await photo('41-08');await $('#compare').click();await complete('#shellImage')
      await page.reload();await complete('#shellImage');await shot('06-engine-reload')
      await $('button[data-mode=model]').click()
      assert(!(await $('#compare').isVisible()));assert(!(await $('#shellImage').isVisible()))
      await page.waitForFunction(()=>document.querySelector('#aircraft').dataset.view==='41-08')
    }
  }else{
    await page.goto(url);await complete('#outside');await complete('#interior')
    await checkWidth()
    await shot('01-aircraft')
    assert.equal(await $('#reel button').count(),36)
    assert.equal(await $('#reel button[data-dual]').count(),11)
    assert.equal(await page.evaluate(()=>Array.from(document.images).filter(im=>!im.src.startsWith('data:image/')).length),0)
    const b=await $('#frame').boundingBox()
    const old=await hash('#frame')
    await drag(b.x+b.width*.5,b.x+b.width*.16,b.y+b.height/2)
    assert.notEqual(old,await hash('#frame'))
    await shot('02-slider')
    await $('#showOpen').click();assert.equal(await $('#frame').getAttribute('aria-valuenow'),'100')
    await $('#showClosed').click();assert.equal(await $('#frame').getAttribute('aria-valuenow'),'0')
    await $('#frame').focus();await key('ArrowRight');assert.equal(await $('#frame').getAttribute('aria-valuenow'),'5')
    await key('End');assert.equal(await $('#frame').getAttribute('aria-valuenow'),'100')
    await key('Home');assert.equal(await $('#frame').getAttribute('aria-valuenow'),'0')
    await key('Shift+ArrowLeft');assert.equal(await $('#counter').innerText(),'36 / 36')
    await $('#next').click()
    const titles=new Set()
    for(let i=0;i<36;i++){
      await complete('#outside')
      const title=await $('#title').textContent()
      assert.equal(await $('#reel button[aria-pressed=true]').getAttribute('title'),title)
      assert.equal(await $('#counter').innerText(),String(i+1).padStart(2,'0')+' / 36')
      titles.add(title)
      if(await $('#showClosed').isVisible())await complete('#interior')
      await checkWidth()
      if([1,4,7,10,19,29,34].includes(i))await shot('view-'+String(i+1))
      await $('#next').click()
    }
    assert.equal(titles.size,36)
    await $('#reel button').nth(28).click()
    assert.equal(await $('#counter').innerText(),'29 / 36')
  }
  assert.deepEqual(errors,[])
  console.log('Offline verified',file,view,WEBKIT?'WebKit':'Chromium',REVEAL?'11 registered pairs':BEFORE?'Baseline':'36 views, 11 pairs')
}finally{await browser.close()}
