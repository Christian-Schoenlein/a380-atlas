import {chromium,webkit} from 'playwright'
import {gpuFlags,device} from '../../../qa-gpu.mjs'
import {build} from 'esbuild'
import {fileURLToPath} from 'node:url'
import path from 'node:path'
import fs from 'node:fs/promises'
const here=path.dirname(fileURLToPath(import.meta.url)),root=path.resolve(here,'../../../..')
const out=path.resolve(root,process.env.OUT||'qa/skyway/v4-service')
const folder=path.resolve(root,process.env.FOLDER||'build/skyway')
await fs.mkdir(out,{recursive:true})
const script=await build({stdin:{contents:`import * as T from 'three';import {loadDetail} from '../index.js';import {atmosphere} from '../../flight/sky.js';Object.assign(window,{T,loadDetail,atmosphere})`,resolveDir:here},bundle:true,loader:{'.glsl':'text'},format:'iife',platform:'browser',write:false})
const browser=process.env.WEBKIT?await webkit.launch({headless:true}):await chromium.launch({channel:'chromium',headless:true,args:gpuFlags})
try{
const page=await browser.newPage({viewport:{width:1366,height:768}})
page.setDefaultNavigationTimeout(120000)
await page.exposeFunction('saveMask',async(name,uri)=>fs.writeFile(path.join(out,name+'.png'),Buffer.from(uri.split(',')[1],'base64')))
let error
page.on('pageerror',e=>{error=e;console.error(e)})
page.on('console',e=>{
 console.log(e.text().slice(-1500))
 if(e.type()==='error')error=Error(e.text())
})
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
 const pending=loadDetail('galley',{base:location.href+'details/',signal:controller.signal})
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
   const jpg=await page.evaluate(()=>renderer.domElement.toDataURL('image/jpeg',.965))
   await fs.writeFile(capture,Buffer.from(jpg.split(',')[1],'base64'))
  }
 }
 if(process.env.SCRUB)await page.evaluate(()=>{
  // Use the very same camera and update path as the portable film. Seek
  // out of order, with pointer drift, then revisit the identical frames.
  const gl=renderer.getContext(),{width,height}=renderer.domElement
  for(const [w,h] of [[390,844],[844,390],[1380,620]]){
   camera.aspect=w/h;renderer.setSize(w,h)
   const buf=new Uint8Array(w*h*4),samples=new Map()
   for(const i of [25,0,9,38,19,14,39,7,0,25,40,9,14,40,38,7,19,39]){
    const u=i/40
    shot.update(camera,u,u*3.35,{x:Math.cos(i*.5),y:Math.sin(i*.5)})
    sky?.update(camera);renderer.render(scene,camera)
    gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,buf)
    let hash=0
    for(let j=0;j<buf.length;j+=29)hash=Math.imul(hash^buf[j],16777619)
    if(samples.has(i)&&hash!==samples.get(i))throw Error('Different render after seeking to '+u)
    samples.set(i,hash)
   }
   if(new Set(samples.values()).size!==samples.size)throw Error('Repeated frame while scrubbing')
   console.log(w,h,'deterministic forwards and backwards')
  }
  camera.aspect=width/height;renderer.setSize(width,height)
 })
 if(process.env.COVERAGE)await page.evaluate(async name=>{
  const {width,height}=renderer.domElement
  if(sky)sky.sky.visible=false
  const materials=new Set(shot.group.children.map(o=>o.material))
  for(const mat of materials){
   mat.original=mat.fragmentShader
   mat.fragmentShader=mat.original.replace('gl_FragColor=vec4(c,opacity);','gl_FragColor=id==0.?vec4(1.,0.,1.,1.):vec4(0.,0.,0.,1.);')
   if(mat.original===mat.fragmentShader)throw Error('Coverage shader out of date')
   mat.needsUpdate=true
  }
  const gl=renderer.getContext()
  for(const [w,h] of [[320,760],[560,700],[680,540],[720,405],[920,350]]){
   camera.aspect=w/h;renderer.setSize(w,h)
   const data=new Uint8Array(w*h*4)
   let peak=0,uncovered=0,at=0,gap=0,when=0
   for(let i=0;i<=40;i++){
    shot.update(camera,i/40,i*.1,{x:Math.cos(i*.5),y:Math.sin(i*.5)})
    renderer.render(scene,camera)
    gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,data)
    let holes=0,cavity=0
    for(let j=3;j<data.length;j+=4){
     if(!data[j])holes++
     if(data[j-3]>150)cavity++
    }
    if(cavity>gap){gap=cavity;when=i/40}
    if(holes>peak){peak=holes;at=i/40}
    uncovered+=holes
   }
   if(peak)throw Error(w+'x'+h+' uncovered '+uncovered+' pixels, peak '+peak+' at '+at)
   if(gap>100){
    shot.update(camera,when,when*4,{x:Math.cos(when*20),y:Math.sin(when*20)})
    renderer.render(scene,camera)
    await window.saveMask(name+'-mask-'+w,renderer.domElement.toDataURL())
   }
   console.log(w,h,'41 frames covered, maximum trim gap',gap,'pixels at',when)
  }
  camera.aspect=width/height;renderer.setSize(width,height)
  if(sky)sky.sky.visible=true
  for(const mat of materials){mat.fragmentShader=mat.original;mat.needsUpdate=true}
 },name)
 if(process.env.PERF)await page.evaluate(async()=>{
  const cost=[]
  for(let i=0;i<100;i++){
   await new Promise(resolve=>requestAnimationFrame(resolve))
   const now=performance.now()
   shot.update(camera,i/100,i*.03);sky?.update(camera);renderer.render(scene,camera)
   const gl=renderer.getContext();gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array(4))
   if(i>10)cost.push(performance.now()-now)
  }
  const {width,height}=renderer.domElement
  cost.sort((a,b)=>a-b);console.log('Frame ms w/ forced sync',width,height,cost[44],cost[84])
 })
 if(error)throw error
}
}finally{await browser.close()}
