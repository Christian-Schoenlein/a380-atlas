// Local HTTPS fixtures only. No listener or remote origin.
import {readFile,mkdir,writeFile,stat} from 'node:fs/promises'
import path from 'node:path'
import {fileURLToPath} from 'node:url'
import {execFileSync} from 'node:child_process'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
import {build} from 'esbuild'
import {chromium,webkit} from 'playwright'
import {gpuFlags} from '../../qa-gpu.mjs'
import {streamPlugin,adaptMain,adaptHTML} from '../stream/plugin.mjs'
import {transferPlugin,omittedPaths} from './plugin.mjs'

const viewer=fileURLToPath(new URL('../..',import.meta.url))
const root=path.dirname(viewer)
const qa=path.join(root,'qa/skyway/transfer')
await mkdir(qa,{recursive:true})
const {CHROME,MODE='exclusive',PACKETS,LOCAL,REPORT='test'}=process.env
const modes=process.argv.slice(2)
if(!modes.length)modes.push(PACKETS?'exhibit-detail-02':'02-01')
const read=file=>readFile(path.join(viewer,file),'utf8')
const plugins=[streamPlugin()]
const exclusive=MODE==='exclusive',omit=exclusive?omittedPaths():new Set()
if(MODE!=='direct')plugins.push(transferPlugin({exclusive}))
const contents=PACKETS?`
  import {block} from './skyway/stream/runtime.js'
  import {unpackAsync} from './skyway/stream/transfer.js'
  window.decodePacket=async key=>{
    const packet=await block(key)
    const start=performance.now()
    const bytes=await unpackAsync(packet)
    const ms=performance.now()-start
    const digest=await crypto.subtle.digest('SHA-256',bytes)
    return {ms,length:bytes.length,checksum:[...new Uint8Array(digest)].map(n=>n.toString(16).padStart(2,'0')).join('')}
  }
`:adaptMain(await read('main.js'))
  .replaceAll('plane=new Aircraft(','plane=window.airframe=new Aircraft(')
  .replace('function progress(state,n=0){','function progress(state,n=0){window.timeline.push([performance.now(),state,n]);')
  +'\nwindow.qa={A,go,fromURL,shots,all,partIDs,seats}'
const script=(await build({bundle:true,plugins,platform:'browser',format:'iife',target:'es2022',
  write:false,minify:true,legalComments:'none',stdin:{contents,resolveDir:viewer}})).outputFiles[0].text
const html=PACKETS?'<script src="inspector.js"></script>':adaptHTML(await read('index.html'))
  .replace('/*STYLE*/',[(await read('style.css')),await read('plate.css')].join('\n'))
  .replace('<script>/*SCRIPT*/</script>','<script src="inspector.js"></script>')

// macOS WebKit processes are XPC services reparented to launchd. Include only
// new Playwright WebContent/GPU PIDs created during this isolated launch.
function processes(){
  if(process.platform!=='darwin'||CHROME)return []
  return execFileSync('ps',['-axo','pid=,comm='],{encoding:'utf8',maxBuffer:8e6}).split('\n')
    .filter(x=>/ms-playwright\/webkit-.*\/com.apple.WebKit.(WebContent|GPU)(.Development)?$/.test(x)).map(x=>+x.trim().split(/\s/)[0])
}
const before=processes()
const browser=CHROME?await chromium.launch({channel:'chromium',args:gpuFlags}):await webkit.launch()
const page=await browser.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true})
const pids=processes().filter(p=>!before.includes(p))
const samples=[]
const memory=pids.length?setInterval(()=>{
  try{
    const rows=execFileSync('ps',['-p',pids.join(','),'-o','pid=,rss='],{encoding:'utf8'}).trim().split('\n')
    samples.push([Date.now(),...rows.map(x=>+x.trim().split(/\s+/)[1]*1024)])
  }catch{}
},100):null
const requests=[],errors=[],results=[]
page.on('pageerror',e=>{errors.push(e.message);console.error(e.message)})
await page.addInitScript(({local,mode})=>{
  window.timeline=[]
  window.streamEvents=[]
  window.addEventListener('skyway:stream',({detail})=>window.streamEvents.push([performance.now(),detail]))
  if(local){window.LIGHT_TUNE={workers:false};window.DecompressionStream=undefined}
  if(mode==='off')window.LIGHT_TUNE={transfer:false}
},{local:!!LOCAL,mode:MODE})
await page.route('**/*',async route=>{
  const url=new URL(route.request().url())
  if(url.protocol==='blob:')return route.continue()
  const file=decodeURIComponent(url.pathname.slice(1))
  const data=file==='index.html'?html:file==='inspector.js'?script:null
  const p=path.join(root,file.startsWith('Atlas/transfer/')?'build/skyway/transfer':
    file.startsWith('Atlas/stream/')?'build/skyway/stream':'output/A380 Light',file)
  try{
    assert.ok(!omit.has(file),'Request for omitted original '+file)
    const bytes=data?Buffer.byteLength(data):(await stat(p)).size
    requests.push({file,bytes,at:Date.now()-begin})
    if(data)return await route.fulfill({body:data,contentType:file.endsWith('html')?'text/html':'text/javascript'})
    if(file.startsWith('Atlas/transfer/')){
      if(MODE==='missing')return await route.fulfill({status:404})
      if(MODE==='corrupt')return await route.fulfill({body:Buffer.alloc(bytes)})
    }
    await route.fulfill({path:p})
  }catch(e){if(!page.isClosed()){errors.push(e.message);await route.abort().catch(()=>{})}}
})
const name=REPORT+'-'+(CHROME?'chromium':'webkit')+'-'
const expected=MODE==='direct'?null:JSON.parse(await readFile(path.join(qa,name+'direct.json')))
const begin=Date.now()
try{
  for(const [index,id] of modes.entries()){
    const start=Date.now(),first=requests.length
    if(!index)await page.goto('https://lighting.test/index.html#'+id,{waitUntil:'commit'})
    let snapshot
    if(PACKETS){
      await page.waitForFunction(()=>window.decodePacket!==undefined)
      snapshot=await page.evaluate(key=>window.decodePacket(key),id)
    }else{
      if(index)await page.evaluate(id=>{window.timeline.push([performance.now(),'navigate']);location.hash=id},id)
      await page.waitForFunction(id=>window.qa&&window.timeline.at(-1)?.[1]==='ready'&&
        window.airframe?.enabled&&!window.airframe.initial&&(!/^\d\d-/.test(id)||window.airframe.activeShot.id===id),id,{timeout:60000})
      const firstReady=Date.now()-start
      await page.waitForFunction(()=>airframe.canvas.dataset.stream==='complete'&&
        (!airframe.finish||+airframe.canvas.dataset.samples===airframe.finish.count),null,{timeout:60000})
      const rest=Date.now()-start
      await page.waitForTimeout(330)
      snapshot=await page.evaluate(()=>({checksum:airframe.canvas.toDataURL(),data:{...airframe.canvas.dataset},
        views:qa.all.length,seats:qa.seats.size,parts:qa.partIDs.length}))
      snapshot.checksum=createHash('sha256').update(snapshot.checksum).digest('hex')
      Object.assign(snapshot,{firstReady,rest})
      assert.equal(snapshot.views,485);assert.equal(snapshot.parts,5649);assert.equal(snapshot.seats,509)
    }
    const req=requests.slice(first)
    const row={id,...snapshot,bytes:req.reduce((s,v)=>s+v.bytes,0),requests:req.length,
      rss:Math.max(0,...samples.filter(s=>s[0]>=start).map(s=>s.slice(1).reduce((a,b)=>a+b,0)))}
    results.push(row)
    console.log(id,row.ms??[row.firstReady,row.rest],row.bytes,row.rss,row.checksum.slice(0,12))
    if(expected)assert.equal(row.checksum,expected.results.find(x=>x.id===id).checksum)
  }
  assert.deepEqual(errors,[])
}finally{
  clearInterval(memory)
  const time=await page.evaluate(()=>({timeline,streamEvents})).catch(()=>null)
  await writeFile(path.join(qa,name+MODE+'.json'),JSON.stringify({results,requests,errors,time,pids,samples},null,2))
  await browser.close()
}
