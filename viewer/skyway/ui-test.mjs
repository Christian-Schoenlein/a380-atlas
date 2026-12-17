import {test,home,out,WEBKIT} from './qa.mjs'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import path from 'node:path'

const {SHORT,FILM,LIBRARY,PERF,CINEMA,GOTO}=process.env
await test(async({page,shot,width,height,requests,errors,device})=>{
 const ready=id=>page.waitForFunction(v=>document.body.dataset.ready===v&&!document.body.hasAttribute('data-boot'),id,{timeout:20000})
 const debug=async expr=>page.evaluate(expr)
 const click=key=>page.locator(key).first().click({timeout:5200})
 const wait=t=>page.waitForTimeout(t)
 const show=async(key,dt=440)=>{await wait(dt);await shot(key);console.log(key,page.url().split('#')[1]||'home')}
 const change=async(go,dt)=>{
   await debug('flightQA.bookmark.to('+JSON.stringify(go)+')')
   await ready(go)
   await show(go.replaceAll('/','-'),dt)
 }
 try{
 await page.goto(home+(GOTO?'#'+GOTO:''))
 if(GOTO){await ready(GOTO);return await show(GOTO.replaceAll('/','-'),1280)}
 await ready('home')
 const load=await debug('performance.now()')
 await device()
 const heroBytes=requests.reduce((n,r)=>n+r.size,0)
 console.log('First landing',Math.round(load),'ms','bytes',heroBytes)
 await show('01-hero',1350)
 if(SHORT)return
 await click('#browse')
 await show('02-menu')
 await click('#find')
 await page.locator('#lookup input').fill('71A')
 await show('03-search')
 await click('#cancel')
 await page.waitForFunction(()=>!document.querySelector('dialog').open)
 await click('#explore')
 await ready('tour')
 if(PERF){
   const perf=await debug(`new Promise(resolve=>{
    const intervals=[],start=performance.now()
    const frame=()=>{
      const p=flightQA.player
      intervals.push([performance.now()-start,p.playhead,p.stage.factor,p.frames,p.stage.renderer.info.render.triangles])
      if(p.act==='tour'&&performance.now()-start<60000)requestAnimationFrame(frame)
      else resolve(intervals)
    }
    frame()
   })`)
   console.log('timed',perf.length,'frames',perf.at(-1))
   await fs.writeFile(path.join(out,'frames.json'),JSON.stringify(perf))
 }else if(FILM){
   const {sequence}=await import('./flight/itinerary.js')
   await page.waitForFunction(n=>flightQA.player.loaded.length===n,sequence.length)
   await debug('flightQA.player.pause(true)')
   for(const t of [2.4,3.8,5.63,7.88,9.3,10.4,11.98,13.07,14.43,15.9,17.5,19.5,20.68,22.4,23.7,25,28.5,31.8,35.28,37.34,39.25,41.74,43.53,45.83,47.26,49.05,50.43,52.07]){
     await debug('flightQA.player.seek('+t+')')
     await show('scene-'+t,225)
   }
   await debug("document.getElementById('skip').click()")
 }else{
   await wait(600)
   await show('04-moving')
   await debug("document.getElementById('skip').click()")
 }
 await ready('flight')
 await show('05-orbit',1000)
 await click('[data-go=cutaway]')
 await ready('cutaway')
 await show('06-cutaway',1270)
 await click('[data-go=assembly]')
 await ready('assembly')
 await show('07-assembly',1910)
 await click('#inside')
 await show('08-cabin')
 await click('[data-view="decks"]')
 await ready('decks')
 await show('09-map',730)
 await click('#back')
 await page.locator('#directory[open]').waitFor()
 await click('#cancel')
 await ready('assembly')
 await click('#back')
 await ready('home')
 await show('10-back',1650)
 if(LIBRARY){
   for(const item of ['plate','plate/03','scan','scan/71A','profile','gallery','gallery/25-21','films','about'])await change(item,845)
 }
 console.log('done',await debug('window.history.length'))
 }catch(err){
   console.log('Route error',page.url(),await page.evaluate(()=>[document.body.dataset,document.querySelector('#notice').hidden,window.flightQA?.player?.loaded,document.activeElement?.outerHTML.slice(0,200)]))
   await shot('error')
   throw err
 }
})
