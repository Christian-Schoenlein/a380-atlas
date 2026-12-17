import {readOptics} from './gl-camera.mjs'
import {Matrix4,Vector3} from 'three'
import {gpuFlags,device} from './qa-gpu.mjs'
// Read-only exercise of the extracted aircraft in an offline WebGL context.
import {chromium,webkit} from 'playwright'
import fs from 'node:fs/promises'
import path from 'node:path'
import {pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {inflateSync} from 'node:zlib'
const {REFERENCES,FOLDER='build/Light lab',OUT='qa/photometry/pax',SAMPLES=0,WEBKIT,MOBILE,QUICK,RESUME,MODE='all'}=process.env
const file=pathToFileURL(path.resolve(FOLDER,'Explore A380.html')).toString()
const manifest=await fs.readFile(path.join(FOLDER,'Atlas/catalogue.js'),'utf8')
const model=JSON.parse(inflateSync(Buffer.from(JSON.parse(manifest.slice(manifest.indexOf('=')+1)),'base64')))
const urlHash=createHash('sha256').update(manifest).digest('hex')
const digest=x=>createHash('sha256').update(x).digest('hex')
const config={manifest:urlHash,web:digest(await fs.readFile(path.join(FOLDER,'Explore A380.html'))),engine:WEBKIT?'WebKit':'Chromium',width:MOBILE?390:1280,height:MOBILE?844:1000,mode:MODE,samples:+SAMPLES,references:!!REFERENCES,light:await fs.readFile(path.join(FOLDER,'Atlas/radiance.js')).then(digest,e=>{if(e.code==='ENOENT')return null;throw e})}
assert.equal(Object.keys(model.eyes).length,509)
assert.equal(Object.keys(model.beds.eyes).length,86)
const records=path.join(OUT,'frames.jsonl')
const known=new Map()
if(!RESUME){
  await fs.mkdir(OUT,{recursive:false})
  await fs.writeFile(path.join(OUT,'configuration.json'),JSON.stringify(config,null,2))
  await fs.writeFile(records,'')
}else{
  const c=JSON.parse(await fs.readFile(path.join(OUT,'configuration.json'),'utf8'));assert.deepEqual(c,config)
  for(const s of (await fs.readFile(records,'utf8')).split('\n').filter(Boolean)){
    const r=JSON.parse(s)
    assert.equal(digest(await fs.readFile(path.join(OUT,r.name+'.jpg'))),r.sha256)
    known.set(r.name,r)
  }
}
const browser=WEBKIT?await webkit.launch({headless:true}):await chromium.launch({channel:'chromium',headless:true,args:gpuFlags})
const view={width:config.width,height:config.height}
const page=await browser.newPage({viewport:view,isMobile:!!MOBILE,hasTouch:!!MOBILE,offline:true})
const problems=[]
page.on('pageerror',e=>problems.push(e.message))
page.on('requestfailed',q=>problems.push(q.url().slice(0,120)))
page.on('request',q=>{if(/^https?:/.test(q.url()))problems.push('External resource')})
page.on('console',m=>{if(m.type()==='error'||/GL_INVALID/.test(m.text()))problems.push(m.text().slice(0,120))})
page.setDefaultTimeout(45000)
const sorted=Object.keys(model.eyes).sort((a,b)=>parseInt(a)-parseInt(b)||a.localeCompare(b))
const beds=sorted.filter(k=>model.beds.eyes[k])
const stages=config.light?JSON.parse(inflateSync(Buffer.from((await fs.readFile(path.join(FOLDER,'Atlas/radiance.js'),'utf8')).split('"')[3],'base64'))).stages:null
const all=[]
const skies={airfield:'',cruise:'24-01',twilight:'25-01',night:'27-01'}
for(const light of Object.keys(skies))for(const posture of ['sit','bed']){
 let list=posture==='sit'?sorted:beds
 if(REFERENCES&&light!=='airfield'&&!(light==='night'&&posture==='bed'))continue
 if(QUICK)list=posture==='sit'?['1A','14D','54C','71A','76E','99D']:['1D','21G']
 for(const k of list){
   const code=posture+'/'+k+(skies[light]?'/'+skies[light]:'')
   const shot=skies[light]||(model.eyes[k].deck==='Main'?'06-02':'05-02')
   const name=light+'-'+posture+'-'+k
   if(MODE!=='all'&&MODE!==posture&&!name.startsWith(MODE))continue
   all.push({light,posture,k,code,shot,name})
 }
}
const started=Date.now()
console.log('Quality pass',config,all.length,'rendered',known.size)
try{
 if(!process.env.COLD)await device(page)
 await page.addInitScript(readOptics,null)
 await page.goto(file,{waitUntil:'domcontentloaded'})
 await page.waitForFunction(()=>+document.getElementById('aircraft').dataset.triangles>0&&!document.body.hasAttribute('aria-busy'))
 if(process.env.COLD)await device(page,'aircraft')
 let lastVisit,lastClick=0
 const pause=+process.env.INTERVAL||0
 for(const job of all){
    const {light,posture,k,code,shot,name}=job
    if(known.has(name))continue
    const step=!!process.env.NEXT && light===lastVisit?.light && posture===lastVisit?.posture && !QUICK
    if(pause&&lastClick+pause>Date.now())await new Promise(r=>setTimeout(r,lastClick+pause-Date.now()))
    lastClick=Date.now()
    const old=await page.evaluate(({h,step})=>{
       const prev=document.getElementById('aircraft').dataset.revision
       window.renderPairs.clear()
       if(step)document.getElementById('next').click()
       else location.hash=h
       return prev
    },{h:code,step})
    lastVisit=job
    await page.waitForFunction(([expected,old,title,light])=>{
       const c=document.getElementById('aircraft')
       return !c.hidden&&c.dataset.view===expected&&c.dataset.revision!==old&&+c.dataset.triangles>0&&!document.body.hasAttribute('aria-busy')&&c.dataset.illumination===light&&document.getElementById('shot').textContent===title
    },[shot,old,(posture==='sit'?'View from ':'Bed ')+k,light])
    if(+SAMPLES)await page.waitForFunction(n=>+document.getElementById('aircraft').dataset.samples>=n,+SAMPLES)
    const meta=await page.evaluate(async()=>{
       const raf=()=>new Promise(r=>requestAnimationFrame(r))
       await raf();await raf()
       const c=document.getElementById('aircraft')
       return {exposure:window.observedExposure,pairs:[...window.renderPairs].filter(p=>p[0]&&p[1]),triangles:+c.dataset.triangles,draws:+c.dataset.draws,label:document.getElementById('partName').textContent}
    })
    if(process.env.ASSERT_URL)assert.equal((await page.evaluate(()=>location.hash)),'#'+code,name)
    assert(meta.triangles>40000 && meta.draws>25,name)
    if(stages?.['46']?.pillows){
      const meters={airfield:1.74,cruise:1.68,twilight:1.97,night:2.77}
      const expected=posture==='sit'?meters[light]:light==='night'?stages['47'].pillows[k]:
        stages['46'].pillows[k]+meters[light]-meters.airfield
      assert(Math.abs(meta.exposure-expected)<.00001,name+' exposure '+meta.exposure+' expected '+expected)
    }
    assert(meta.label.startsWith((posture==='sit'?'Seat ':'Bed ')+k+' · '),meta.label)
    const pose=(posture==='sit'?model.eyes:model.beds.eyes)[k]
    const native=new Matrix4().lookAt(new Vector3().fromArray(pose.eye),
       new Vector3().fromArray(pose.eye).add(new Vector3().fromArray(pose.direction)),new Vector3(0,0,1))
    const best=meta.pairs.map(([v,p])=>{
       const live=new Matrix4().fromArray(v).invert()
       const origin=new Vector3().setFromMatrixPosition(live).distanceTo(new Vector3().fromArray(pose.eye))
       const error=[0,1,2].map(i=>new Vector3().setFromMatrixColumn(live,i).angleTo(new Vector3().setFromMatrixColumn(native,i)))
       return {delta:origin+Math.max(...error),p}
    }).sort((a,b)=>a.delta-b.delta)[0]
    delete meta.pairs
    assert(best&&best.delta<.001,name+' bad camera '+best?.delta)
    const p=best.p,span=view.width*18*p[0]/pose.lens
    meta.camera=best.delta
    meta.crop=[(1-p[8])*view.width/2-span/2,(1+p[9])*view.height/2-span*.575/2,span,span*.575]
    if(light==='airfield'||(light==='night'&&posture==='bed'))
       meta.reference=posture==='sit'?pose.photo:pose[light==='night'?'night':'day']
    const pixels=await page.screenshot({type:'jpeg',quality:94,style:'body > :not(#stage), #stage > :not(#aircraft){visibility:hidden !important;}'})
    assert.equal(problems.length,0,JSON.stringify(problems.slice(-5)))
    const item={...job,...meta,sha256:digest(pixels),bytes:pixels.length,access:step?'Next seat':'URL'}
    const saved=path.join(OUT,name+'.jpg')
    await fs.writeFile(saved,pixels,{flag:'wx'})
    await fs.appendFile(records,JSON.stringify(item)+'\n')
    known.set(name,item)
    if(QUICK||known.size%25===0||known.size===1)console.log(known.size,'/',all.length,name,meta.triangles,pixels.length,Math.round((Date.now()-started)/1000),'s')
 }
 assert.equal(known.size,all.length)
 assert.deepEqual(problems,[])
 for(const light of Object.keys(skies))for(const posture of ['sit','bed']){
    const k=[...known.values()].filter(q=>q.light===light&&q.posture===posture)
    assert.equal(new Set(k.map(q=>q.sha256)).size,k.length,light+' '+posture)
 }
 console.log('PASS',known.size,'viewports, distinct within each cabin state, no network requests or WebGL errors.')
}catch(e){
 console.error(page.url(),(await page.locator('#partName').textContent()),problems.slice(-3))
 await page.screenshot({path:path.join(OUT,'failure-'+Date.now()+'.png')}).catch(()=>{})
 throw e
}finally{await browser.close()}
