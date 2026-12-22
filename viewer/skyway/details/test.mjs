import {chromium,webkit} from 'playwright'
import {gpuFlags,device} from '../../qa-gpu.mjs'
import {build} from 'esbuild'
import {fileURLToPath} from 'node:url'
import path from 'node:path'
import fs from 'node:fs/promises'
const here=path.dirname(fileURLToPath(import.meta.url)),root=path.resolve(here,'../../..')
const out=path.resolve(root,process.env.OUT||'qa/skyway/details')
const folder=path.resolve(root,process.env.FOLDER||'build/skyway')
await fs.mkdir(out,{recursive:true})
const script=await build({stdin:{contents:`import * as T from 'three';import {loadDetail} from './index.js';import {atmosphere} from '../flight/sky.js';Object.assign(window,{T,loadDetail,atmosphere})`,resolveDir:here},bundle:true,loader:{'.glsl':'text'},format:'iife',platform:'browser',write:false})
const browser=process.env.WEBKIT?await webkit.launch({headless:true}):await chromium.launch({channel:'chromium',headless:true,args:gpuFlags})
try{
const page=await browser.newPage({viewport:{width:1366,height:768}})
page.on('pageerror',console.error)
page.on('console',e=>console.log(e.text().slice(-1500)))
await page.route('https://skyway.test/**',r=>{
 const key=decodeURIComponent(new URL(r.request().url()).pathname.slice(1))
 return key?r.fulfill({path:path.join(folder,key)}):r.fulfill({contentType:'text/html',body:'<!doctype html><body style="margin:0"><script>'+script.outputFiles[0].text.replaceAll('</script','<\\/script')+'</script>'})
})
await page.goto('https://skyway.test/')
await device(page)
await page.evaluate(async useSky=>{
 const renderer=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true,alpha:true})
 document.body.appendChild(renderer.domElement)
 const scene=new T.Scene(),camera=new T.PerspectiveCamera()
 document.body.style.background='linear-gradient(#5f789b,#ffe4c7,#7f89a1)'
 const sky=useSky?await atmosphere(location.href+'air/',new AbortController().signal):null
 if(sky)scene.add(sky.sky)
 Object.assign(window,{renderer,camera,scene,sky})
},!!process.env.SKY)
await page.evaluate(async()=>{
 const controller=new AbortController()
 const pending=loadDetail('engine',{base:location.href+'details/',signal:controller.signal})
 controller.abort()
 try{await pending;throw Error('Did not abort')}catch(e){if(e.name!=='AbortError')throw e}
})
for(const name of process.argv.slice(2)){
 await page.evaluate(async name=>{
  if(window.shot){scene.remove(shot.group);shot.dispose()}
  const start=performance.now()
  window.shot=await loadDetail(name,{base:location.href+'details/'})
  console.log(name,'load',Math.round(performance.now()-start))
  scene.add(shot.group)
 },name)
 for(const size of (process.env.SIZES||'1280x720 390x844').split(' ')){
  const [width,height]=size.split('x').map(Number)
  await page.setViewportSize({width,height})
  for(const t of (process.env.TIMES||'0 .5 1').split(' ').map(Number)){
   await page.evaluate(({width,height,t})=>{
    renderer.setSize(width,height);camera.setViewOffset(width,height,12,16,75,64);camera.aspect=width/height
    shot.update(camera,t,t*3.2)
    if(camera.view?.enabled||camera.aspect!==width/height)throw Error('Reused camera still cropped')
    sky?.update(camera);renderer.render(scene,camera)
    if(!t)console.log(JSON.stringify(renderer.info.render))
   },{width,height,t})
   const capture=path.join(out,(process.env.SKY?'sky-':'')+(process.env.WEBKIT?'wk-':'')+name+'-'+width+'-'+t+'.jpg')
   if(name==='crew'||name==='cargo'){
    const jpg=await page.evaluate(()=>renderer.domElement.toDataURL('image/jpeg',.965))
    await fs.writeFile(capture,Buffer.from(jpg.split(',')[1],'base64'))
   }else await page.screenshot({path:capture,quality:96})
  }
 }
 if(process.env.COVERAGE&&(name==='crew'||name==='cargo'))await page.evaluate(()=>{
  const {width,height}=renderer.domElement
  if(sky)sky.sky.visible=false
  const gl=renderer.getContext()
  for(const [w,h] of [[320,760],[560,700],[680,540],[720,405],[920,350]]){
   camera.aspect=w/h;renderer.setSize(w,h)
   const data=new Uint8Array(w*h*4)
   let peak=0,uncovered=0,at=0
   for(let i=0;i<=40;i++){
    shot.update(camera,i/40,i*.1,{x:Math.cos(i*.5),y:Math.sin(i*.5)})
    renderer.render(scene,camera)
    gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,data)
    let holes=0
    for(let j=3;j<data.length;j+=4)if(!data[j])holes++
    if(holes>peak){peak=holes;at=i/40}
    uncovered+=holes
   }
   if(peak)throw Error(w+'x'+h+' uncovered '+uncovered+' pixels, peak '+peak+' at '+at)
   console.log(w,h,'41 frames covered')
  }
  camera.aspect=width/height;renderer.setSize(width,height)
  if(sky)sky.sky.visible=true
 })
 if(process.env.PERF)await page.evaluate(async()=>{
  const cost=[]
  for(let i=0;i<100;i++){
   await new Promise(resolve=>requestAnimationFrame(resolve))
   const now=performance.now()
   shot.update(camera,i/100,i*.03);sky?.update(camera);renderer.render(scene,camera)
   const gl=renderer.getContext();gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array(4))
   if(i>10)cost.push(performance.now()-now)
  }
  cost.sort((a,b)=>a-b);console.log('Frame ms w/ forced sync',camera.aspect,cost[44],cost[84])
 })
}
}finally{await browser.close()}
