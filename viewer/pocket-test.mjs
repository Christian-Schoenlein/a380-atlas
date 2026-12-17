import {gpuFlags} from './qa-gpu.mjs'
// Open the one-file miniature in a new, offline browser context.
import {chromium,webkit} from 'playwright'
import fs from 'node:fs/promises'
import path from 'node:path'
import {fileURLToPath,pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..')
const {WEBKIT,MOBILE,POCKET,OUT,COMPACT,WIDTH,REDUCED,TOUR,NOGPU,PARTS}=process.env
const out=path.resolve(root,'qa',OUT||'pocket-proof')
await fs.mkdir(out,{recursive:true})
const file=path.resolve(root,POCKET||(COMPACT?'qa/reveal/Orbit.html':'build/pocket/Pocket.html'))
const dims=MOBILE?{width:+WIDTH||390,height:844}:{width:+WIDTH||1440,height:900}
const browser=WEBKIT?await webkit.launch({headless:true}):await chromium.launch({channel:'chromium',headless:true,args:NOGPU?['--disable-webgl']:gpuFlags})
const page=await browser.newPage({viewport:dims,isMobile:!!MOBILE,hasTouch:!!MOBILE,offline:true,reducedMotion:REDUCED?'reduce':'no-preference'})
const errors=[]
page.on('pageerror',m=>{console.log('Script',m.message.slice(0,200));errors.push(m.message.slice(0,200))})
page.on('console',m=>{if(m.type()==='error'){
 const why=m.text().slice(0,250)
 if(NOGPU&&why.includes('WebGL 2 unavailable'))return
 errors.push(why);console.error(why)
}})
page.on('requestfailed',q=>errors.push(q.url().slice(0,120)))
page.on('request',q=>{if(/^https?:/.test(q.url()))errors.push(q.url().slice(0,120))})
const wait=ms=>page.waitForTimeout(ms)
const $=q=>page.locator(q),key=k=>page.keyboard.press(k)
const shot=async n=>{await wait(190);await page.screenshot({path:path.join(out,n+'.jpg'),quality:93})}
const hash=async q=>createHash('sha256').update(await $(q).screenshot()).digest('hex')
const click=async q=>MOBILE?$(q).tap():$(q).click()
const check=async()=>{
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2),'horizontal overflow')
 const fail=await page.evaluate(()=>{
   const box=document.querySelector('#orbitFrame').getBoundingClientRect()
   return Array.from(document.querySelectorAll('#orbitFrame button')).filter(o=>o.offsetWidth).map(o=>{
    const a=o.getBoundingClientRect()
    if(a.x<box.x-1||a.right>box.right+1||a.y<box.y-1||a.bottom>box.bottom+1||!o.contains(document.elementFromPoint(a.x+a.width/2,a.y+a.height/2)))return o.id||o.innerText
   }).filter(Boolean)
 })
 assert.deepEqual(fail,[],'unreachable button '+fail.join(','))
 if(await $('#groupSelect').isVisible())assert(await $('#groupSelect').evaluate(n=>{const r=n.getBoundingClientRect();return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)===n}))
}
const status=()=>page.evaluate(()=>({mode:document.getElementById('orbitFrame').dataset.mode,...document.getElementById('pocketModel').dataset}))
const updated=async prev=>page.waitForFunction(p=>+document.getElementById('pocketModel').dataset.revision>p,+prev.revision)
const at=async p=>page.waitForFunction(p=>document.getElementById('pocketModel').dataset.spread===String(p),p)
const on=async()=>{
 await click('#open3d')
 await page.waitForFunction(()=>+document.getElementById('pocketModel').dataset.revision>0||document.getElementById('feedback').textContent.includes('unavailable'))
 await wait(180)
}
const choose=async kind=>{const before=await status();await click('[data-form="'+kind+'"]');await updated(before);assert.equal((await status()).mode,kind)}
const run=async()=>{
 await page.goto(pathToFileURL(file).href)
 await page.waitForFunction(()=>document.getElementById('outside').naturalWidth>0)
 const total=await $('#reel button').count()
 assert.equal(total,COMPACT?12:36)
 await shot('01-cover')
 const original=await $('#title').textContent()
 const start=Date.now()
 await on()
 if(NOGPU){
  assert.match(await $('#feedback').textContent(),/unavailable/)
  await click('#reverse3d');await click('#next')
  assert.notEqual(await $('#title').textContent(),original)
  console.log('Photo fallback ok')
  return
 }
 const info=await status()
 console.log('Load ms',Date.now()-start,JSON.stringify(info))
 assert.equal(info.assemblies,'60');assert.equal(info.meshes,'74')
 assert.equal(info.refined,'24');assert.equal(info.seats,'509')
 assert.equal(info.detailTriangles,'963121')
 assert.equal(info.mode,'full');assert.equal(info.triangles,'1536423')
 await shot('02-whole');await check()
 const a=await hash('#pocketModel')
 const r=await $('#pocketModel').boundingBox()
 const pt=(x,y)=>[Math.round(r.x+r.width*x),Math.round(r.y+r.height*y)]
 await page.mouse.move(...pt(.29,.5));await page.mouse.down()
 await page.mouse.move(...pt(.53,.43),{steps:12});await page.mouse.up()
 await updated(info)
 assert.equal(await $('#orbitFrame').getAttribute('data-selected'),'')
 assert.notEqual(await hash('#pocketModel'),a)
 await shot('03-turn')
 const turn=await status()
 await click('#zoomIn3d');await updated(turn);await click('#zoomOut3d')
 await click('#startOver')
 await choose('cut')
 await wait(240);await check()
 const inside=await status()
 assert(+inside.triangles<+info.triangles&&+inside.triangles>400000)
 await shot('04-section')
 for(const [x,y]of [[.5,.5],[.45,.52],[.35,.67],[.52,.62],[.62,.45],[.22,.7],[.3,.55],[.55,.4]]){
  await (MOBILE?page.touchscreen.tap(...pt(x,y)):page.mouse.click(...pt(x,y)))
  if(await $('#backToAll').isVisible())break
 }
 assert(await $('#backToAll').isVisible(),'tap to isolate')
 const title=await $('#title').textContent()
 console.log('Picked',title,await $('#note').textContent())
 assert(title.length&&title!=='Inside the aircraft')
 await check();await shot('05-detail')
 const index=await $('#groupSelect').inputValue()
 await click('#partNext')
 assert.notEqual(await $('#groupSelect').inputValue(),index)
 await click('#partPrev')
 assert.equal(await $('#groupSelect').inputValue(),index)
 await click('#backToAll')
 assert.equal(await $('#orbitFrame').getAttribute('data-selected'),'')
 await choose('parts');await at(1000)
 await wait(240);await check()
 assert.equal((await status()).triangles,info.triangles)
 await shot('06-explode')
 await $('#position3d').evaluate(n=>{n.value='385';n.dispatchEvent(new Event('input',{bubbles:true}))})
 await at(385)
 await shot('07-slide')
 await $('#position3d').focus();await key('ArrowRight');await at(386)
 await click('#assemblyPlay')
 await page.waitForFunction(()=>Math.abs(+document.getElementById('pocketModel').dataset.spread-386)>35)
 await click('#assemblyPlay')
 const paused=await status()
 await wait(165)
 assert.equal(paused.spread,(await status()).spread)
 await $('#groupSelect').selectOption('engine2')
 await check();await shot('08-trent')
 await click('#backToAll')
 await at(paused.spread)
 const parts=await $('#groupSelect optgroup option').evaluateAll(nodes=>nodes.map(q=>[q.value,q.label]))
 assert.equal(parts.length,60)
 const counts={}
 if(PARTS)for(const [id,title] of parts){
  const before=await status()
  await $('#groupSelect').selectOption(id)
  await updated(before)
  const after=await status()
  assert.equal(await $('#orbitFrame').getAttribute('data-selected'),id)
  assert.equal(await $('#title').textContent(),title)
  assert(+after.triangles>0&&+after.triangles<+info.triangles)
  counts[id]=Number(after.triangles)
  if(id==='flight')await wait(400)
  await check()
  const file='part-'+id+'.jpg'
  await $('#orbitFrame').screenshot({path:path.join(out,file),quality:92})
 }
 if(PARTS){
  const detail=JSON.parse(await fs.readFile(path.join(root,'build/pocket/Details.json'),'utf8'))
  for(const [k,g]of Object.entries(detail.groups))assert.equal(counts[k],g.faces,'triangles in '+k)
  await fs.writeFile(path.join(out,'detail-counts.json'),JSON.stringify(counts,null,2))
 }
 await choose('full');await at(0)
 await click('#reverse3d')
 assert(await $('#frame').isVisible());assert.equal(await $('#title').textContent(),original)
 await click('#next')
 assert.notEqual(await $('#title').textContent(),original)
 await on()
 assert.equal(await $('#groupSelect').inputValue(),'flight')
 await shot('09-flight')
 await key('Escape');assert.equal(await $('#groupSelect').inputValue(),'')
 await key('Escape');assert(await $('#frame').isVisible())
 await on();await $('#reel button').nth(3).click()
 assert(await $('#frame').isVisible())
 if(TOUR)for(let i=0;i<total;i++){
  const n=$('#reel button').nth(i)
  await n.click()
  await page.waitForFunction(()=>document.getElementById('outside').complete&&document.getElementById('outside').naturalWidth>0)
  assert.equal(await $('#title').textContent(),await n.getAttribute('title'))
  if(await n.getAttribute('data-dual')){
   await click('#showOpen');assert.equal(await $('#frame').getAttribute('aria-valuenow'),'100')
   await click('#showClosed');assert.equal(await $('#frame').getAttribute('aria-valuenow'),'0')
   await click('#showClosed')
  }
 }
 console.log('Verified',total,'views, rotation, selection, clipping, separation, play/pause and return to photographs')
}
try{
 await run();assert.deepEqual(errors,[])
}catch(e){
 await shot('failure').catch(()=>{})
 console.log((e.stack||e.message).slice(0,1600));process.exitCode=1
}finally{await browser.close()}
