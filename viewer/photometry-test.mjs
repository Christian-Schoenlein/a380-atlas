import {readOptics} from './gl-camera.mjs'
import {gpuFlags,device} from './qa-gpu.mjs'
// Compare the real camera render with the same sensor rectangle from Cycles.
// All images are captured from the self-contained file with networking disabled.
import {chromium,webkit} from 'playwright'
import {inflateSync} from 'node:zlib'
import {createHash} from 'node:crypto'
import {fileURLToPath,pathToFileURL} from 'node:url'
import fs from 'node:fs/promises'
import path from 'node:path'
import assert from 'node:assert/strict'
import {Matrix4,Vector3} from 'three'

const root=path.dirname(path.dirname(fileURLToPath(import.meta.url)))
const {EXPLORER='output/A380 Atlas',OUT='qa/photometry/before',SIZE='1280x1000',WEBKIT,MOBILE,MATCH,RESUME,UI,SAMPLES,SETTLE='155',STRESS,FULLSIZE,TUNE}=process.env
const base=path.resolve(root,EXPLORER),out=path.resolve(root,OUT)
const file=path.join(base,'Explore A380.html')
const catalog=await fs.readFile(path.join(base,'Atlas/catalogue.js'),'utf8')
const model=JSON.parse(inflateSync(Buffer.from(JSON.parse(catalog.slice(catalog.indexOf('=')+1)),'base64')))
const views=Object.entries(model.scenes).flatMap(([s,{cameras}])=>cameras.map(v=>({...v,
 key:s+'-'+String(v.frame).padStart(2,'0')
}))).filter(v=>!MATCH||v.key.match(MATCH)).sort((a,b)=>a.key.localeCompare(b.key))
const order=process.argv.slice(2)
const shots=order.length?order.map(id=>views.find(v=>v.key===id)):views
assert(shots.length>0&&shots.every(Boolean))
const engine=WEBKIT?'WebKit':'Chromium',hash=buf=>createHash('sha256').update(buf).digest('hex')
const [width,height]=(MOBILE?'390x844':SIZE).split('x').map(Number)
const light=await fs.readFile(path.join(base,'Atlas/radiance.js')).then(hash,e=>{if(e.code==='ENOENT')return null;throw e})
const manifest={engine,light,model:hash(catalog),source:hash(await fs.readFile(file)),viewport:[width,height],views:{}}
await fs.mkdir(out,{recursive:!!RESUME})
if(RESUME){
 const q=JSON.parse(await fs.readFile(path.join(out,'run.json')))
 for(const k of ['engine','light','source','model','viewport'])assert.deepEqual(q[k],manifest[k])
 manifest.views=q.views
}
const browser=WEBKIT?await webkit.launch({headless:true}):await chromium.launch({channel:'chromium',headless:true,args:gpuFlags})
const page=await browser.newPage({offline:true,isMobile:!!MOBILE,hasTouch:!!MOBILE,viewport:{width,height}})
const errors=[]
page.on('pageerror',err=>{errors.push(err.message);console.error(err.message)})
page.on('requestfailed',q=>errors.push(q.url().slice(0,200)))
page.on('request',q=>{if(/^https?:/.test(q.url()))errors.push('External resource')})
page.on('console',m=>{if(m.type()==='error'||m.text().includes('GL_INVALID')||m.text().includes('A380 debug')){console.log(m.text().slice(-1350));if(m.type()==='error')errors.push(m.text().slice(0,250))}})
page.setDefaultTimeout(45000)
try{
 if(!process.env.COLD)manifest.gpu=await device(page)
 await page.addInitScript(readOptics,TUNE)
 let first=true
 for(const s of shots){
   const {key,world,sx,sy,ortho,lens}=s
   if(manifest.views[key])continue
   const start=Date.now()
   const old=first?'':await page.evaluate(h=>{
     const rev=document.querySelector('#aircraft').dataset.revision
     window.renderPairs.clear()
     location.hash=h;return rev
   },key)
   if(first)await page.goto(pathToFileURL(file).href+'#'+key,{waitUntil:'domcontentloaded'})
   first=false
   await page.waitForFunction(([expected,old])=>{
     const a=document.getElementById('aircraft')
     return !a.hidden&&a.dataset.view===expected&&a.dataset.revision!==old&&+a.dataset.triangles>0&&!document.body.hasAttribute('aria-busy')
   },[key,old])
   const opened=Date.now()-start
   if(!manifest.gpu)manifest.gpu=await device(page,'aircraft')
   if(+SETTLE)await page.waitForTimeout(+SETTLE)
   if(SAMPLES)await page.waitForFunction(count=>+document.getElementById('aircraft').dataset.samples>=count,+SAMPLES)
   await page.evaluate(async()=>{await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))})
   const {pairs,meta}=await page.evaluate(()=>({pairs:[...window.renderPairs].filter(p=>p[0]&&p[1]),meta:{...document.querySelector('#aircraft').dataset}}))
   const native=new Matrix4().fromArray(world),eye=new Vector3().setFromMatrixPosition(native)
   const best=pairs.map(([v,p])=>{
      const live=new Matrix4().fromArray(v).invert()
      const origin=new Vector3().setFromMatrixPosition(live).distanceTo(eye)
      const error=[0,1,2].map(i=>new Vector3().setFromMatrixColumn(live,i).angleTo(new Vector3().setFromMatrixColumn(native,i)))
      return {delta:origin+Math.max(...error),p}
   }).sort((a,b)=>a.delta-b.delta)[0]
   assert(best&&best.delta<.001,key+' bad camera '+best?.delta)
   const p=best.p
   const span=(ortho?ortho*p[0]/2:18*p[0]/lens)*width
   const x=(1+(ortho?p[12]:-p[8]))*width/2+span*(sx-.5)
   const y=(1-(ortho?p[13]:-p[9]))*height/2-span*(sy+.575/2)
   const crop=[x,y,span,span*.575]
   const ui=!!UI&&key.match(UI)
   if(ui)await page.screenshot({path:path.join(out,'ui-'+key+'.png')})
   const clean=await page.screenshot({type:'jpeg',quality:96,style:'body > :not(#stage), #stage > :not(#aircraft){visibility:hidden !important;}'})
   await fs.writeFile(path.join(out,key+'.jpg'),clean)
   if(FULLSIZE){
     const encoded=await page.evaluate(()=>document.getElementById('aircraft').toDataURL().split(',')[1])
     await fs.writeFile(path.join(out,'rgba-'+key+'.png'),Buffer.from(encoded,'base64'))
   }
   const captured={...meta,opened,crop,camera:best.delta,hash:hash(clean)}
   if(STRESS){
     const pt=[width*.49,height*.4]
     await page.mouse.move(...pt)
     await page.mouse.down()
     const time=Date.now()
     await page.mouse.move(pt[0]+width*.22,pt[1]+40,{steps:32})
     await page.mouse.up()
     captured.dragMs=Date.now()-time
     await page.waitForTimeout(600)
     await page.screenshot({path:path.join(out,'orbit-'+key+'.jpg'),quality:96})
   }
   manifest.views[key]=captured
   console.log(key,opened,meta.illumination,meta.triangles,captured.dragMs||'',meta.lighting||'',meta.pass||'')
   await fs.writeFile(path.join(out,'run.json'),JSON.stringify(manifest,null,2))
   assert.deepEqual(errors,[])
 }
 console.log('PASS',engine,width,height,Object.keys(manifest.views).length,'camera captures with original projection data, offline')
}finally{await browser.close()}
