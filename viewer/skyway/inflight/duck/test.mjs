import assert from 'node:assert/strict'
import {chromium,webkit} from 'playwright'
import {build} from 'esbuild'
import {gpuFlags,device} from '../../../qa-gpu.mjs'
import {fileURLToPath} from 'node:url'
import path from 'node:path'
import fs from 'node:fs/promises'
const dir=path.dirname(fileURLToPath(import.meta.url))
const out=path.resolve(dir,'../../../../qa/skyway/v2-duck')
await fs.mkdir(out,{recursive:true})
const js=await build({stdin:{contents:`import {createDuck} from './index.js';window.createDuck=createDuck`,resolveDir:dir},bundle:true,loader:{'.glsl':'text'},format:'iife',platform:'browser',write:false})
const b=process.env.WEBKIT?await webkit.launch():await chromium.launch({channel:'chromium',headless:true,args:gpuFlags})
try{
 const page=await b.newPage({viewport:{width:925,height:378},deviceScaleFactor:process.env.DPR?2:1,hasTouch:true,reducedMotion:'reduce'})
 const errors=[]
 page.on('pageerror',e=>errors.push(e.message))
 page.on('console',e=>{if(e.type()==='error')errors.push(e.text())})
 page.on('console',e=>{if(!e.text().includes('GPU stall'))console.log(e.text().slice(-1200))})
 await page.route('https://duck.test/**',r=>r.fulfill({contentType:'text/html',body:'<!doctype html><body style="margin:0;background:#051833"><canvas style="width:100%;height:100vh;display:block"></canvas><script>'+js.outputFiles[0].text.replaceAll('</script','<\\/script')+'</script>'}))
 await page.goto('https://duck.test/')
 await device(page)
 await page.evaluate(async()=>{
  const canvas=document.querySelector('canvas'),abort=new AbortController()
  Object.assign(window,{canvas,abort,draws:0,triangles:0,ready:0,touch:0})
  const gl=WebGL2RenderingContext.prototype,draw=gl.drawElements
  gl.drawElements=function(...args){
   draws++; triangles+=args[1]/3
   return draw.apply(this,args)
  }
  canvas.addEventListener('pointerdown',e=>{if(e.pointerType==='touch')touch++})
  await new Promise((resolve,reject)=>{
   window.duck=createDuck(canvas,{signal:abort.signal,onReady(){
    ready++
    const gl=canvas.getContext('webgl2')
    const alpha=(x,y)=>{
     const p=new Uint8Array(4)
     gl.readPixels(x,y,1,1,gl.RGBA,gl.UNSIGNED_BYTE,p)
     return p[3]
    }
    window.info={corner:alpha(0,0),center:alpha(canvas.width>>1,canvas.height>>1),draws,triangles}
    resolve()
   },onError:reject})
  })
 })
 const capture=async (name)=>page.screenshot({path:path.join(out,(process.env.DPR?'2x-':'')+(process.env.WEBKIT?'wk-':'')+name+'.jpg'),quality:98})
 const drag=async (dx,dy=0)=>{
  await page.mouse.move(68,180)
  await page.mouse.down()
  await page.mouse.move(68+dx,180+dy,{steps:8})
  await page.mouse.up()
  await page.waitForTimeout(70)
 }
 const first=await page.evaluate(()=>info)
 console.log('Initial frame',first)
 assert.equal(first.corner,0)
 assert.equal(first.center,255)
 const tally=()=>page.evaluate(()=>draws)
 await page.waitForTimeout(100)
 const frozen=await tally()
 await page.waitForTimeout(180)
 assert.equal(await tally(),frozen)
 await capture('initial')
 await drag(73)
 await capture('front')
 await drag(290)
 await capture('side')
 await drag(290)
 await capture('back')
 await drag(508)
 await page.setViewportSize({width:344,height:288})
 await page.waitForTimeout(80)
 await capture('small')
 await page.touchscreen.tap(155,132)
 assert.equal(await page.evaluate(()=>touch),1)
 if(!process.env.WEBKIT){
  const cdp=await page.context().newCDPSession(page)
  const send=(type,x,y)=>cdp.send('Input.dispatchTouchEvent',{type,touchPoints:x?[{x,y}]:[]})
  await send('touchStart',65,71)
  await send('touchMove',131,152)
  await send('touchMove',216,227)
  await send('touchEnd')
  await page.waitForTimeout(90)
  await capture('touch')
  assert.equal(await page.evaluate(()=>touch),2)
 }
 await page.waitForTimeout(100)
 const stopped=await tally()
 assert.ok(stopped>frozen)
 await page.emulateMedia({reducedMotion:'no-preference'})
 await page.waitForTimeout(600)
 const playing=await tally()
 console.log('Idle frames in 600 ms',(playing-stopped)/first.draws)
 assert.ok(playing>stopped)
 await page.evaluate(()=>{abort.abort();duck.dispose()})
 const end=await tally()
 await page.waitForTimeout(180)
 assert.equal(await tally(),end)
 assert.equal(await page.evaluate(()=>ready),1)
 assert.equal(await page.evaluate(()=>canvas.style.touchAction),'')
 assert.deepEqual(errors,[])
 console.log('Passed transparency, resize, rotation, touch, reduced motion, idle, abort, disposal.')
}finally{await b.close()}
