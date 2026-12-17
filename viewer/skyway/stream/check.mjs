import fs from 'node:fs/promises'
import assert from 'node:assert/strict'
import path from 'node:path'
import {fileURLToPath} from 'node:url'
import {createHash} from 'node:crypto'
import {build} from 'esbuild'
import {webkit,chromium} from 'playwright'
import {gpuFlags} from '../../qa-gpu.mjs'

const viewer=fileURLToPath(new URL('../..',import.meta.url))
const root=path.dirname(viewer)
const offline=path.join(root,'output/A380 Light')
const http=path.join(root,'build/skyway/stream')
const qa=path.join(root,'qa/skyway/stream')
const {BASE,MOBILE,WEBKIT,DELAY,LOCAL,COMPARE,DRIVE,RAPID,CANCEL,REPORT='test'}=process.env
const modes=process.argv.slice(2)
if(!modes.length)modes.push('02-01')
const stream=BASE?null:await import('./plugin.mjs')
const name=[REPORT,WEBKIT?'webkit':'chrome',MOBILE?'phone':'desktop',BASE?'source':'web'].join('-')
const read=file=>fs.readFile(path.join(viewer,file),'utf8')
const options={bundle:true,target:'es2022',platform:'browser',format:'iife',write:false,minify:true,legalComments:'none'}
const worker=(await build({...options, entryPoints:[path.join(viewer,'unfold-worker.js')]})).outputFiles[0].text
const main=await read('main.js')
const source=(stream?stream.adaptMain(main):main)
  .replaceAll('plane=new Aircraft(','plane=window.airframe=new Aircraft(')
  .replace('function progress(state,n=0){','function progress(state,n=0){ window.timeline.push([performance.now(),state,n]);')
  +'\nwindow.qa={A,go,fromURL,shots,all,partIDs,seats,get motion(){return motion},get walker(){return walker}}'
const script=(await build({...options,plugins:stream?[stream.streamPlugin()]:[], define:{ATLAS_DECODER:JSON.stringify(worker)},stdin:{contents:source,resolveDir:viewer}})).outputFiles[0].text
const tpl=await read('index.html')
const css=(await Promise.all(["style.css","plate.css"].map(read))).join("\n")
const html=(stream?stream.adaptHTML(tpl):tpl).replace('/*STYLE*/',()=>css).replace('<script>/*SCRIPT*/</script>','<script src="inspector.js"></script>')
function bad(err){errors.push(err);console.error(err)}
const browser=WEBKIT?await webkit.launch():await chromium.launch({channel:'chromium',args:[...gpuFlags,'--enable-precise-memory-info']})
const page=await browser.newPage({viewport:MOBILE?{width:390,height:844}:{width:864,height:540},isMobile:!!MOBILE,hasTouch:!!MOBILE})
const requests=[],errors=[],results=[],cancelled=[]
page.on("requestfailed",req=>cancelled.push(req.url()))
await page.addInitScript(local=>{
  if(local){window.LIGHT_TUNE={workers:false};window.DecompressionStream=undefined}
  window.timeline=[]
  window.streamEvents=[]
  window.addEventListener('skyway:stream',({detail})=>window.streamEvents.push([performance.now(),detail]))
},!!LOCAL)
page.on('pageerror',e=>bad(e.stack||e.message))
page.on('console',m=>{if(m.type()==='error')bad(m.text().slice(0,320))})
await page.route('**/*',async route=>{
  const url=new URL(route.request().url())
  if(url.protocol==='blob:')return route.continue()
  const file=decodeURIComponent(url.pathname.slice(1))
  const data=file==='index.html'?html:file==='inspector.js'?script:null
  const p=path.join((!BASE&&file.startsWith('Atlas/')&&!file.startsWith('Atlas/Cutaway/'))?http:offline,file)
  try{
    const bytes=data?Buffer.byteLength(data):(await fs.stat(p)).size
    requests.push({file,bytes,at:Date.now()-begin})
    if(CANCEL&&file.endsWith('exhibit-detail-02.bin'))await new Promise(r=>setTimeout(r,1400))
    if(DELAY)await new Promise(r=>setTimeout(r,Number(DELAY)))
    if(data)await route.fulfill({body:data,contentType:file.endsWith('html')?'text/html':'text/javascript'})
    else await route.fulfill({path:p})
  }catch(e){if(!page.isClosed()){bad(e.message);await route.abort().catch(()=>{})}}
})
async function settle(){
  await page.waitForFunction(()=>!window.airframe?.enabled||
    ((!airframe.canvas.dataset.stream||airframe.canvas.dataset.stream==='complete')&&
      (!airframe.finish||+airframe.canvas.dataset.samples===airframe.finish.count)),null,{timeout:30000})
  await page.waitForTimeout(330)
}
async function actuate(){
  return page.evaluate(async()=>{
    const a=window.airframe
    if(!a?.enabled)return
    if(qa.motion){
      qa.motion.adjust(['M1L'],.51)
      qa.motion.adjust(['High lift'],.48)
      qa.motion.adjust(['Radome'],.57)
    }else if(a.workshop)a.workshop.seek(.57)
    else if(a.travel)a.travel.seek(114.35)
    else if(a.departure)a.departure.seek(313.25)
    else if(a.assembly)a.assembly.seek(.61)
    else if(a.rotor){
      for(const key in a.rotor.spin)a.rotor.spin[key]=.25
      a.request()
    }else return
    await new Promise(resolve=>requestAnimationFrame(resolve))
    await new Promise(resolve=>requestAnimationFrame(resolve))
  })
}
const original=COMPARE?JSON.parse(await fs.readFile(path.join(qa,name.replace(/-web$/,'-source')+'.json'),'utf8')):null
const session=!WEBKIT?await page.context().newCDPSession(page):null
const begin=Date.now()
await fs.mkdir(qa,{recursive:true})
try{
  for(const [index,id] of modes.entries()){
    const start=Date.now(),first=requests.length
    if(!index)await page.goto('https://stream.test/index.html#'+id,{waitUntil:'commit'})
    else await page.evaluate(id=>{window.timeline.push([performance.now(),'navigate']);location.hash=id},id)
    await page.waitForFunction(id=>window.qa&&window.timeline.at(-1)?.[1]==='ready'&&
      (id.startsWith('pano/')?!document.querySelector('#sphere').hidden:
       /^(photo|rest|view|compare)\//.test(id)?!document.querySelector('#image').hidden:
       window.airframe?.enabled&&!window.airframe.initial&&(!/^\d\d-/.test(id)||window.airframe.activeShot.id===id)),id,{timeout:60000})
    const firstReady=Date.now()-start
    await settle()
    if(DRIVE){await actuate();await settle()}
    const snapshot=await page.evaluate(()=>{
      const a=window.airframe
      const pano=document.getElementById('sphere')
      const img=document.getElementById('image')
      return {elapsed:performance.now(),heap:performance.memory?.usedJSHeapSize,geometry:a?.source.bytes,cache:a?.source.data.size,info:a?.renderer.info.memory,
      data:a?.enabled?{...a.canvas.dataset}:null,views:qa.all.length,seats:qa.seats.size,parts:qa.partIDs.length,
      checksum:a?.enabled?a.canvas.toDataURL():!pano.hidden?pano.toDataURL():[img.naturalWidth,img.naturalHeight,img.src].join('|')}
    })
    if(snapshot.checksum)snapshot.checksum=createHash('sha256').update(snapshot.checksum).digest('hex')
    const req=requests.slice(first)
    const result={id,firstReady,rest:Date.now()-start,...snapshot,n:req.length,bytes:req.reduce((s,v)=>s+v.bytes,0)}
    if(session&&process.env.COLLECT){
      await session.send('HeapProfiler.collectGarbage')
      result.retained=await session.send('Runtime.getHeapUsage')
    }
    assert.equal(result.views,485);assert.equal(result.parts,5649);assert.equal(result.seats,509)
    if(original){
      const other=original.results[index]
      if(other.id!==id||other.checksum!==result.checksum)bad('Canvas differs at '+id)
    }
    results.push(result)
    console.log(JSON.stringify(result))
    if(!index)console.log(req.toSorted((a,b)=>b.bytes-a.bytes).slice(0,12).map(x=>[x.file,x.bytes]))
  }
  if(CANCEL){
    const waiting=page.waitForRequest(/exhibit-detail-02\.bin/)
    await page.evaluate(()=>location.hash='02-01')
    await waiting
    await page.evaluate(()=>location.hash='25-21')
    await page.waitForFunction(()=>airframe.canvas.dataset.view==='25-21'&&airframe.canvas.dataset.stream==='complete',null,{timeout:30000})
    await settle()
    await page.waitForTimeout(1400)
    assert.equal(await page.evaluate(()=>airframe.canvas.dataset.view),'25-21')
    assert(cancelled.some(url=>url.endsWith('exhibit-detail-02.bin')))
  }
  if(RAPID){
    await page.evaluate(async()=>{
      for(const id of ['25-21','48-01','sit/71A','motion/4','50-01','photo/02-01','10-01']){
        location.hash=id
        await new Promise(resolve=>setTimeout(resolve,80))
      }
    })
    await page.waitForFunction(()=>window.airframe?.canvas.dataset.view==='10-01'&&airframe.canvas.dataset.stream==='complete',null,{timeout:30000})
    await settle()
    await page.waitForTimeout(700)
    assert.equal(await page.evaluate(()=>airframe.canvas.dataset.view),'10-01')
  }
}finally{
  const time=await page.evaluate(()=>({timeline,streamEvents})).catch(()=>null)
  await fs.writeFile(path.join(qa,name+'.json'),JSON.stringify({results,requests,errors,cancelled,time},null,2))
  await browser.close()
  if(errors.length)process.exitCode=1
}
