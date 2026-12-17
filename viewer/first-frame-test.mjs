// Each link starts in a new browser process. Do not warm the GPU in about:blank.
import {chromium,webkit} from 'playwright'
import {gpuFlags,device} from './qa-gpu.mjs'
import {createHash} from 'node:crypto'
import fs from 'node:fs/promises'
import path from 'node:path'
import {pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
const {EXPLORER='build/delivery/A380 Light',OUT='qa/photometry/startup',WEBKIT,MOBILE,INTERRUPT}=process.env
const home=path.resolve(EXPLORER,'Explore A380.html')
const browser=WEBKIT?webkit:chromium
const tests=process.argv.slice(2)
if(!tests.length)tests.push('02-01','10-01','25-21','01-25','sit/71F','bed/22K/27-01','pano/01-48')
const report={web:createHash('sha256').update(await fs.readFile(home)).digest('hex'),
  engine:browser.name(),interrupt:!!INTERRUPT,views:{}}
await fs.mkdir(OUT,{recursive:true})
for(const key of tests){
  const b=await browser.launch(WEBKIT?{headless:true}:{channel:'chromium',headless:true,args:gpuFlags})
  try{
    const page=await b.newPage({offline:true,isMobile:!!MOBILE,hasTouch:!!MOBILE,
      viewport:MOBILE?{width:390,height:844}:{width:1440,height:900}})
    const errors=[]
    page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(-320))})
    page.on('requestfailed',q=>errors.push(q.url().slice(0,125)))
    page.on('request',q=>{if(/^https?:/.test(q.url()))errors.push(q.url().slice(0,125))})
    page.on('pageerror',e=>errors.push(e.message))
    await page.addInitScript(interrupt=>{
      window.drops=[]
      for(const type of ['webglcontextlost','webglcontextrestored'])
        window.addEventListener(type,e=>window.drops.push([e.target.id,type]),true)
      // Use the real browser extension to exercise the driver restore path
      // on systems where the first context would normally be stable.
      if(interrupt){
        const create=HTMLCanvasElement.prototype.getContext
        HTMLCanvasElement.prototype.getContext=function(type,...args){
          const context=create.call(this,type,...args)
          if(type==='webgl2'&&context){
            HTMLCanvasElement.prototype.getContext=create
            const ext=context.getExtension('WEBGL_lose_context')
            this.addEventListener('webglcontextlost',()=>setTimeout(()=>ext.restoreContext(),150),{once:true})
            queueMicrotask(()=>ext.loseContext())
          }
          return context
        }
      }
    },!!INTERRUPT)
    const time=Date.now(),id=key.startsWith('pano/')?'sphere':'aircraft'
    await page.goto(pathToFileURL(home).href+'#'+key,{waitUntil:'domcontentloaded'})
    await page.waitForFunction(id=>{
      const c=document.getElementById(id)
      return (!c.hidden&&!!c.dataset.view&&!document.body.hasAttribute('aria-busy')&&
        (id==='sphere'||+c.dataset.samples>=5))||location.hash.startsWith('#photo/')
    },id,{timeout:45000})
    const meta=await page.evaluate(id=>({route:location.hash.slice(1),drops:window.drops,...document.getElementById(id).dataset}),id)
    assert.equal(meta.route,key,JSON.stringify({meta,errors}))
    if(id==='aircraft')assert(+meta.triangles>40000)
    if(INTERRUPT)assert(meta.drops.length>0)
    assert.equal(meta.drops.filter(e=>e[1]==='webglcontextlost').length*2,meta.drops.length)
    const renderer=await device(page,id)
    const image=await page.screenshot({path:path.join(OUT,key.replaceAll('/','-')+'.jpg'),quality:95})
    assert(image.length>12000)
    assert.deepEqual(errors,[])
    report.views[key]={...meta,renderer,ms:Date.now()-time,sha256:createHash('sha256').update(image).digest('hex')}
    console.log(key,meta.view,meta.drops.length/2,'restored',Date.now()-time,'ms')
  }finally{await b.close()}
}
await fs.writeFile(path.join(OUT,'start.json'),JSON.stringify(report,null,2)+'\n')
