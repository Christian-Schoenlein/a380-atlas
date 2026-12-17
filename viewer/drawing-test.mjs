// Calibrate rotations, desktop and touch interaction, all embedded files and scale.
import {chromium,webkit} from 'playwright'
import fs from 'node:fs/promises'
import path from 'node:path'
import {fileURLToPath,pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..')
const {WEBKIT,MOBILE,DRAWING,OUT,WIDTH,FULL}=process.env
const out=path.resolve(root,'qa',OUT||'table-check')
await fs.mkdir(out,{recursive:true})
const source=path.resolve(root,DRAWING||'build/table/Proof.html')
const url=pathToFileURL(source).href
const view=MOBILE?{width:+WIDTH||390,height:844}:{width:+WIDTH||1440,height:900}
const browser=WEBKIT?await webkit.launch({headless:true}):await chromium.launch({channel:'chromium',headless:true})
const page=await browser.newPage({viewport:view,isMobile:!!MOBILE,hasTouch:!!MOBILE,offline:true})
const errors=[]
page.on('pageerror',m=>{console.log('Script',m.message.slice(0,200));errors.push(m.message.slice(0,200))})
page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,200))})
page.on('requestfailed',q=>errors.push(q.url().slice(0,120)))
page.on('request',q=>{if(/^https?:/.test(q.url()))errors.push(q.url().slice(0,120))})
const $=q=>page.locator(q),key=k=>page.keyboard.press(k)
const click=async q=>MOBILE?$(q).tap():$(q).click()
const ready=async()=>{
 await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(true)))))
 await page.waitForFunction(()=>document.getElementById('sheet').dataset.ready==='true')
}
const status=async()=>{await ready();return page.evaluate(()=>({...document.getElementById('sheet').dataset}))}
const capture=async (name,snap=true)=>{
 const state=await status()
 const props=await page.evaluate(()=>{
  const box=document.getElementById('sheet').getBoundingClientRect()
  const wrong=Array.from(document.querySelectorAll('button')).filter(o=>o.offsetWidth).map(o=>{
    const a=o.getBoundingClientRect()
    const hit=document.elementFromPoint(a.x+a.width/2,a.y+a.height/2)
    if(a.x<-.5||a.right>innerWidth+.5||a.bottom>innerHeight+1||!o.contains(hit)||o.scrollWidth>o.clientWidth+1)return o.id||o.innerText
   }).filter(Boolean)
  return [document.documentElement.scrollWidth-innerWidth,document.documentElement.scrollHeight-innerHeight,wrong,Math.round(box.height)]
 })
 if(snap)await page.screenshot({path:path.join(out,name+'.jpg'),quality:95})
 console.log(name,state.sheet,state.layer,state.mode,'scale',state.scale,...props)
 assert(props[0]<=1&&props[1]<=2,JSON.stringify(props))
 assert.deepEqual(props[2],[])
 assert(props[3]>118)
 return state
}
const hash=async()=>createHash('sha256').update(await $('#sheet').screenshot()).digest('hex')
const at=(k,v)=>click('button[data-'+k+'="'+v+'"]')
const drag=async(a,b)=>{await page.mouse.move(...a);await page.mouse.down();await page.mouse.move(...b,{steps:10});await page.mouse.up()}
const pick=async (a,b)=>{
 const r=await $('#sheet').boundingBox()
 const pt=[Math.round(r.x+r.width*a),Math.round(r.y+r.height*b)]
 await (MOBILE?page.touchscreen.tap(...pt):page.mouse.click(...pt))
 return pt
}
try{
 await page.goto(url)
 const start=await capture('01-side')
 assert.equal(start.sheet,'Profile')
 const base=await hash(),r=await $('#sheet').boundingBox()
 const previous=await $('#divider').getAttribute('aria-valuenow')
 await drag([r.x+r.width*.536,r.y+r.height*.46],[r.x+r.width*.29,r.y+r.height*.46])
 assert.notEqual(await $('#divider').getAttribute('aria-valuenow'),previous)
 await ready()
 assert.notEqual(await hash(),base)
 await at('view','Section')
 await capture('02-cabin')
 await at('view','Systems');await at('mode','overlay')
 await capture('03-systems')
 await at('mode','model')
 await click('#in');await click('#in');await click('#in')
 await ready()
 assert(+(await status()).scale>+start.scale*3)
 const x=+(await status()).x
 await drag([r.width*.27,r.y+r.height*.58],[r.width*.56,r.y+r.height*.58])
 assert(+(await status()).x<x)
 await capture('04-zoom')
 await click('#fit')
 await at('sheet','Front');await at('mode','overlay')
 await capture('05-front')
 await click('#rule')
 const a=await pick(.29,.48),b=await pick(.69,.53)
 const m=await capture('06-measure')
 assert.equal(m.measure,'2')
 const distance=Math.hypot(a[0]-b[0],a[1]-b[1])/+m.scale
 const value=async()=>parseFloat(await $('#hint').innerText())
 assert(Math.abs((await value())-distance)<.018,'metric mismatch')
 await click('#metric')
 assert(Math.abs((await value())-distance/.3048)<.06,'feet mismatch')
 await click('#metric');await click('#rule')
 await at('sheet','Plan');await at('mode','split')
 await capture('07-plan')
 await at('mode','lines');await capture('08-lines')
 await at('mode','model');await capture('09-model')
 await at('sheet','Decks');await capture('10-decks')
 for(const [id,index] of [['1A',11],['71A',12],['99G',13]]){
   await $('#number').fill(id.toLowerCase());await key('Enter')
   assert.equal((await capture(String(index)+'-seat')).seat,id)
 }
 await $('#number').fill('71Z');await key('Enter')
 assert.equal(await $('#number').getAttribute('aria-invalid'),'true')
 await at('zoom','Upper')
 await capture('14-upper')
 await at('zoom','Lower');await capture('15-holds')
 await at('sheet','Stations');await capture('16-stations')
 for(const id of ['A','B','C']){
   await at('focus',id)
   await capture('17-'+id)
 }
 await click('#help');assert(await $('#about').isVisible())
 await page.screenshot({path:path.join(out,'18-help.jpg'),quality:96})
 await click('#about button');assert(!(await $('#about').isVisible()))
 await at('sheet','Profile');await at('mode','split')
 await $('#divider').focus();await key('End')
 assert(+(await $('#divider').getAttribute('aria-valuenow'))>90)
 await key('Home');assert(+(await $('#divider').getAttribute('aria-valuenow'))<10)
 if(!MOBILE){
  await key('m');assert.equal(await $('#rule').getAttribute('aria-pressed'),'true')
  await key('Escape');assert.equal(await $('#rule').getAttribute('aria-pressed'),'false')
 }
 await page.goto(url+'#71A');await page.reload()
 assert.equal((await status()).seat,'71A')
 if(FULL){
  const n=await page.evaluate(()=>{
   const seen=new Set(),places=new Map(),table=document.getElementById('sheet')
   for(const a of book.seats){
    const box=document.getElementById('number');box.value=a[0]
    document.getElementById('seat').requestSubmit()
    if(table.dataset.seat!==a[0])throw Error(a[0])
    const [x,y]=toScreen([a[1],a[2]+(a[3]==='Upper'?12:0)])
    if(Math.hypot(x-W/2,y-H/2)>.001)throw Error('registration '+a[0])
    seen.add(a[0]);places.set(a[3],1+(places.get(a[3])||0))
   }
   return [seen.size,places.get('Main'),places.get('Upper')]
  })
  assert.deepEqual(n,[509,388,121])
  for(const [width,height]of [[390,844],[375,667],[320,568],[667,375],[568,320],[640,360],[730,420],[844,390],[680,550],[671,568],[768,1024],[834,1194],[900,670],[1024,768],[1440,900]]){
    await page.setViewportSize({width,height})
    await at('sheet','Profile');await at('mode','split')
    await capture('19-side-'+width,true)
    await at('sheet','Decks')
    await capture('20-decks-'+width,false)
    await at('sheet','Stations')
    await capture('21-cuts-'+width,false)
  }
 }
 assert.deepEqual(errors,[])
 console.log('Verified all sheets, layers, projected distances, seats, sizes and offline controls',WEBKIT?'WebKit':'Chromium',MOBILE?'phone':'desktop')
}catch(e){
 await page.screenshot({path:path.join(out,'failure.jpg'),quality:95}).catch(()=>{})
 console.log((e.stack||e.message).slice(0,1300))
 process.exitCode=1
}finally{await browser.close()}
