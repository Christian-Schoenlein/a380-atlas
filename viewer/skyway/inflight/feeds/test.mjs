import {fixture} from './fixture.mjs'
await fixture(`import * as T from 'three';import {makeView} from './scene.js';import {createFeed} from './index.js';Object.assign(window,{T,makeView,createFeed})`,async page=>{
 await page.evaluate(async({prefix,times,w,perf})=>{
  const canvas=document.querySelector('canvas'),renderer=new T.WebGLRenderer({canvas,antialias:true,preserveDrawingBuffer:true})
  const compact=matchMedia('(pointer:coarse)').matches
  console.log('Compact',compact)
  const film=await makeView(new AbortController().signal,compact)
  renderer.outputColorSpace=T.LinearSRGBColorSpace
  renderer.setSize(w,w*9/16)
  const gl=renderer.getContext()
  for(const view of ['tail','forward','down']){
   for(const time of times){
    film.draw(renderer,view,time)
    await save(prefix+view+'-'+w+'-'+time+'.jpg',canvas.toDataURL('image/jpeg',.97).split(',')[1])
   }
   console.log(view,JSON.stringify(renderer.info.render))
   if(perf){
    const costs=[]
    for(let i=0;i<80;i++){
     await new Promise(resolve=>requestAnimationFrame(resolve))
     const start=performance.now()
     film.draw(renderer,view,i*.17)
     gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array(4))
     if(i>9)costs.push(performance.now()-start)
    }
    costs.sort((a,b)=>a-b)
    console.log(w,view,'forced GPU readback p50/p95 ms',costs[35],costs[66])
   }
  }
  film.dispose()
  renderer.dispose()
 },{prefix:process.env.WEBKIT?'wk-':'',times:(process.env.TIMES||'0 5 15 24').split(' ').map(Number),w:+(process.env.WIDTH||960),perf:!!process.env.PERF})
})
if(process.env.LIFECYCLE)await fixture(`import {createFeed} from './index.js';window.createFeed=createFeed`,async page=>{
 await page.evaluate(async()=>{
  const canvas=document.querySelector('canvas'),abort=new AbortController()
  let draws=0,ready=0,errors=0
  const gl=canvas.getContext('webgl2',{antialias:true})
  const render=gl.drawElements.bind(gl)
  gl.drawElements=(...args)=>{draws++;render(...args)}
  const delay=ms=>new Promise(r=>setTimeout(r,ms))
  const assert=(ok,msg)=>{if(!ok)throw Error(msg)}
  const waitFor=async fn=>{for(let i=0;i<200;i++){if(fn())return;await delay(25)}throw Error('timed out')}
  const onError=e=>{errors++;console.error(e.message)}
  const onReady=()=>{ready++}
  const bad=new AbortController()
  createFeed(canvas,{signal:bad.signal,onError,onReady})
  bad.abort()
  const feed=createFeed(canvas,{signal:abort.signal,onError,onReady})
  feed.select('forward')
  await waitFor(()=>ready)
  for(const name of ['tail','forward','down']){
    feed.select(name)
    const n=draws
    await delay(350)
    console.log(name,'draws in 350 ms',draws-n)
    assert(draws>n,'no draws')
  }
  feed.suspend(true)
  let n=draws
  await delay(120)
  assert(draws===n,'suspend still drawing')
  canvas.style.width='425px'
  feed.suspend(false)
  await waitFor(()=>draws>n)
  const expected=devicePixelRatio===2?848:432
  assert(canvas.width===expected&&canvas.height===expected*9/16,'resize')
  abort.abort()
  n=draws
  feed.dispose();feed.select('forward');feed.suspend(false)
  await delay(120)
  assert(draws===n&&ready===1&&!errors,'abort race or error')
  const next=createFeed(canvas,{onError,onReady})
  await waitFor(()=>ready===2)
  next.dispose()
  assert(!errors,'reuse failed')
  console.log('Lifecycle passed')
 })
})
if(process.env.LIFECYCLE)await fixture(`import {createFeed} from './index.js';window.createFeed=createFeed`,async page=>{
 await page.route('https://feed.test/air/tail.bin',route=>route.fulfill({status:404,body:''}))
 await page.evaluate(async()=>{
  const canvas=document.querySelector('canvas')
  await new Promise((resolve,reject)=>{
   const timer=setTimeout(()=>reject(Error('missing error callback')),2000)
   createFeed(canvas,{onReady:()=>reject(Error('ready on 404')),onError:e=>{
    clearTimeout(timer)
    if(!e.message.includes('404'))reject(e)
    else resolve()
   }})
  })
  console.log('Missing asset passed')
 })
})
