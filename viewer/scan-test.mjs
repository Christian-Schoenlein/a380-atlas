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
  const wrong=Array.from(document.querySelectorAll('button')).filter(o=>o.offsetWidth&&!o.closest("#partsPane")).map(o=>{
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
 assert(props[3]>100)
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
const locate=async q=>{await $('#goto').fill(q);await key('Enter');await ready()}
const step=async(d,n)=>{const a=+(await status()).section;await click(d);assert.equal(+(await status()).section,a+n)}
const checkFresh=async(name)=>{
 const s=await capture(name)
 assert.equal(s.sheet,'Scan')
 if(s.cutMode!=='paths')assert.equal(s.raster,'true')
 assert(+s.edges>0&&+s.objectCount>0)
 return s
}
const compact=async()=>$('#parts').isVisible()
const openList=async()=>{if(await compact())await click('#parts')}
const choose=async(q)=>{
 await openList()
 const head=$('#partList details').filter({has:page.locator('summary').filter({hasText:q})}).first()
 const b=head.locator('summary')
 if(!await head.evaluate(el=>el.open))await b.click()
 const picked=head.locator('button').first()
 await picked.scrollIntoViewIfNeeded()
 const id=await picked.getAttribute('data-part')
 await (MOBILE?picked.tap():picked.click())
 const s=await status()
 assert.equal(s.part,(await page.evaluate(id=>book.scan.parts[id][0],id)))
 return s
}
try{
 await page.goto(url+'#Scan')
 const start=await checkFresh('01-home')
 assert.equal(start.station,'24064')
 await at('bounds','span')
 const s=await checkFresh('02-span')
 assert(+s.scale<+start.scale)
 await at('layer','paths')
 const paths=await checkFresh('03-contours')
 assert.equal(paths.raster,'false')
 assert(+paths.edges>20000)
 await at('layer','edges')
 await checkFresh('04-overlay')
 await choose('Centre wing box')
 await checkFresh('05-box')
 await click('#unpick')
 await at('bounds','body')
 await locate('71A')
 const seat=await checkFresh('06-71A')
 assert.equal(seat.station,'28880')
 assert(seat.part.startsWith('71A · '))
 await click('#unpick')
 await locate('FR 42');assert.equal(await $('#location').innerText(),'Frame 42')
 await step('#following',1);await step('#prior',-1)
 await locate('33.160 m')
 await at('bounds','span')
 await at('layer','photo')
 await checkFresh('07-all')
 await choose('Engine 1')
 await checkFresh('08-engine')
 await click('#unpick')
 await at('bounds','body')
 await at('layer','paths')
 await locate('2.81')
 const nose=await checkFresh('09-nose')
 assert.equal(nose.station,'2810')
 const point=await page.evaluate(()=>{
   const row=scanner.inspect(scanner.position())
   const q=[...row.sections.values()].find(x=>x.x0>=-1.6&&x.x1<=1.6&&x.y0>=5.6&&x.y1<7.7)
   const pos=row.raw.slice(q.first+1,q.first+3)
   const rect=document.getElementById('sheet').getBoundingClientRect()
   const p=toScreen([pos[0]/book.scan.units_per_m,pos[1]/book.scan.units_per_m]);return [Math.round(p[0]+rect.x),Math.round(p[1]+rect.y)]
 })
 await (MOBILE?page.touchscreen.tap(...point):page.mouse.click(...point))
 assert((await checkFresh('10-picked')).part)
 await click('#unpick')
 await click('#rule')
 const a=await pick(.21,.56),b=await pick(.61,.65)
 const reading=await capture('11-ruler')
 assert.equal(reading.measure,'2')
 assert(Math.abs(parseFloat(await $('#hint').innerText())-Math.hypot(a[0]-b[0],a[1]-b[1])/+reading.scale)<.018)
 await click('#rule')
 await locate('80.0')
 assert.equal(await $('#goto').getAttribute('aria-invalid'),'true')
 await locate('2,81 m')
 const range=await $('#stationRange').boundingBox()
 const absolute=(x)=>[x,range.y+range.height*.5]
 await drag(absolute(range.x+range.width*.035),absolute(range.x+range.width*.72))
 const moved=+(await status()).station
 assert(moved>45000&&moved<60000,'Drag ended at '+moved)
 await $('#stationRange').focus();await key('Home')
 assert.equal((await status()).station,'55')
 assert(await $('#prior').isDisabled())
 await key('End');assert.equal((await status()).station,'72618')
 assert(await $('#following').isDisabled())
 await at('layer','edges');await checkFresh('12-rudder')
 await at('sheet','Decks')
 await $('#number').fill('71A');await key('Enter')
 await capture('13-plan')
 await click('#sliceSeat')
 const linked=await checkFresh('14-seat')
 assert.equal(linked.station,'28880')
 assert.equal(linked.part,seat.part)
 await click('#unpick')
 if(FULL){
  console.log('Checking compressed data against all reference hashes')
  const result=await page.evaluate(async(strict)=>{
    const rows=book.scan.stations,seen=new Set(),places=new Set(),frames=new Set()
    let count=0,raster=0,images=0
    for(let i=0;i<rows.length;i++){
     const x=rows[i],item=scanner.inspect(i)
     count+=item.raw.length/5
     const bytes=new Uint8Array(await crypto.subtle.digest('SHA-256',item.raw))
     const hex=[...bytes].map(a=>a.toString(16).padStart(2,'0')).join('')
     if(x.hash!==hex)throw Error('Incorrect coordinates '+x.mm)
     const names=new Set()
     for(const id of item.sections.keys()){seen.add(id);names.add(book.scan.parts[id][0].split(' · ')[0])}
     if(x.frame)frames.add(x.frame)
     for(const name of x.seats||[]){
       if(!names.has(name))throw Error('Missing seat '+name)
       places.add(name)
     }
     if(item.tiles.length){
       raster++
       if(strict)for(const {t}of item.tiles){
          const image=new Image()
          image.src='data:image/webp;base64,'+t.image
          await image.decode()
          if(Math.abs(image.naturalWidth-4-t.w*108)>.0001||Math.abs(image.naturalHeight-4-t.h*108)>.0001)throw Error('Wrong tile scale '+x.mm)
          images++
          image.removeAttribute('src')
       }
     }
    }
    return [count,seen.size,places.size,frames.size,raster,images]
  },!!process.env.STRICT)
  console.log('Line count, parts, seats, frames, photos, decoded tiles',result)
  assert.deepEqual(result.slice(0,4),[5900948,3220,509,94])
  if(process.env.STRICT)assert.equal(result[4],267)
  await locate('24.064')
  await at('bounds','body')
  await at('layer','photo')
  for(const [width,height]of [[390,844],[375,667],[320,568],[667,375],[568,320],[640,360],[730,420],[844,390],[680,550],[671,568],[768,1024],[834,1194],[900,670],[1000,662],[1024,768],[1440,900]]){
    await page.setViewportSize({width,height})
    await click('#fit')
    await capture('15-scan-'+width)
    await at('sheet','Decks')
    await $('#number').fill('71A');await key('Enter')
    await capture('16-seat-'+width,false)
    await click('#sliceSeat');await capture('17-zoom-'+width,false)
    await locate('24.064')
  }
 }
 if(process.env.TOUR){
  const lights=await page.evaluate(async()=>{
    const el=document.getElementById('sheet'),canvas=document.createElement('canvas')
    canvas.width=300;canvas.height=170
    const c=canvas.getContext('2d',{willReadFrequently:true})
    const frames=[]
    const next=()=>new Promise(r=>requestAnimationFrame(r))
    const statuses=[]
    for(let i=0;i<book.scan.stations.length;i++){
      const q=book.scan.stations[i]
      scanner.go((q.mm/1e3).toFixed(3))
      for(let j=0;j<90;j++){
        await next()
        if(+el.dataset.station===q.mm&&el.dataset.raster==='true')break
      }
      if(+el.dataset.station!==q.mm||el.dataset.raster!=='true')throw Error('Failed to display '+q.mm)
      c.drawImage(el,0,0,canvas.width,canvas.height)
      const v=c.getImageData(0,0,canvas.width,canvas.height).data
      let n=0
      for(let k=3;k<v.length;k+=4)if(v[k]>90)n++
      if(!n)throw Error('No plate pixels on screen '+q.mm)
      frames.push(n)
      c.clearRect(0,0,canvas.width,canvas.height)
    }
    return [frames.length,Math.min(...frames),Math.max(...frames)]
  })
  console.log('Displayed from start to finish',lights)
  assert.equal(lights[0],267)
 }
 assert.deepEqual(errors,[])
 console.log('Verified optical sections, calibration, direct selection and mobile controls',WEBKIT?'WebKit':'Chromium',MOBILE?'phone':'desktop')
}catch(e){
 await page.screenshot({path:path.join(out,'failure.jpg'),quality:95}).catch(()=>{})
 console.log((e.stack||e.message).slice(0,1300))
 process.exitCode=1
}finally{await browser.close()}
