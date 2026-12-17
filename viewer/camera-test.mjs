import {gpuFlags} from './qa-gpu.mjs'
// Read the actual world-to-camera matrices passed to WebGL by the offline viewer.
import {chromium,webkit} from 'playwright'
import {Matrix4,Vector3} from 'three'
import {inflateSync} from 'node:zlib'
import {createHash} from 'node:crypto'
import {fileURLToPath,pathToFileURL} from 'node:url'
import fs from 'node:fs/promises'
import path from 'node:path'
import assert from 'node:assert/strict'

const root=path.dirname(path.dirname(fileURLToPath(import.meta.url)))
const {EXPLORER='output',OUT='qa/camera-pass',MATCH='',WEBKIT,MOBILE,RECORD,PROBE,SIZE}=process.env
const base=path.resolve(root,EXPLORER)
const out=path.resolve(root,OUT)
const file=path.join(base,'Explore A380.html')
const catalog=await fs.readFile(path.join(base,'Atlas/catalogue.js'),'utf8')
const model=JSON.parse(inflateSync(Buffer.from(JSON.parse(catalog.slice(catalog.indexOf('=')+1)),'base64')))
const views=Object.entries(model.scenes).flatMap(([s,{cameras}])=>cameras.map(({frame,world})=>({
  key:s+'-'+String(frame).padStart(2,'0'),world
}))).filter(v=>v.key.match(MATCH))
assert(views.length>0)
const hash=s=>createHash('sha256').update(s).digest('hex')
const stats={bundle:hash(await fs.readFile(file)),catalogue:hash(catalog),engine:WEBKIT?'WebKit':'Chromium',views:{}}
await fs.mkdir(out,{recursive:false})
const browser=WEBKIT?await webkit.launch({headless:true}):await chromium.launch({channel:'chromium',headless:true,args:gpuFlags})
const [width,height]=(SIZE||(MOBILE?'390x844':'1440x900')).split('x').map(Number)
stats.viewport=[width,height]
const page=await browser.newPage({offline:true,isMobile:!!MOBILE,hasTouch:!!MOBILE,viewport:{width,height}})
const errors=[]
page.on('pageerror',err=>errors.push(err.message))
page.on('requestfailed',q=>errors.push(q.url().slice(0,100)))
page.on('request',q=>{if(/^https?:/.test(q.url()))errors.push('External resource')})
page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,100))})
page.setDefaultTimeout(35000)
try{
  await page.addInitScript(()=>{
    const gl=WebGL2RenderingContext.prototype
    // A cabin-only program can reuse its last matrix across several
    // exterior shots. Check the uniforms of programs that actually drew
    // this frame, including those for which no new upload was necessary.
    const active=new WeakMap(),use=gl.useProgram
    window.drawn=new Set()
    gl.useProgram=function(program){
      active.set(this,program)
      return use.apply(this,arguments)
    }
    for(const name of ['drawArrays','drawArraysInstanced','drawElements','drawElementsInstanced']){
      const draw=gl[name]
      gl[name]=function(){
        const p=active.get(this)
        if(p&&this.canvas.id==='aircraft')window.drawn.add(p)
        return draw.apply(this,arguments)
      }
    }
  })
  let last=0
  for(const [j,{key,world}]of views.entries()){
    if(WEBKIT&&Date.now()-last<102)await new Promise(r=>setTimeout(r,102+last-Date.now()))
    last=Date.now()
    const old=j?await page.evaluate(h=>{
      const c=document.getElementById('aircraft')
      const r=c.dataset.revision
      window.drawn.clear()
      location.hash=h
      return r
    },key):''
    if(!j)await page.goto(pathToFileURL(file).href+'#'+key,{waitUntil:'domcontentloaded'})
    await page.waitForFunction(([key,prev])=>{
      const c=document.getElementById('aircraft')
      return c&&!c.hidden&&c.dataset.view===key&&+c.dataset.triangles>0&&c.dataset.revision!==prev&&!document.body.hasAttribute('aria-busy')
    },[key,old]).catch(async err=>{
      const state=await page.evaluate(()=>({
        hash:location.hash,busy:document.body.getAttribute('aria-busy'),
        canvas:{...document.getElementById('aircraft').dataset},
        notice:document.body.innerText.slice(0,250)
      })).catch(()=>null)
      console.error('Camera did not open',j,key,old,state,errors.slice(0,5))
      throw err
    })
    const pairs=await page.evaluate(async()=>{
      await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))
      const gl=document.getElementById('aircraft').getContext('webgl2')
      const lenses=[]
      for(const p of window.drawn){
        if(!gl.isProgram(p))continue
        const v=gl.getUniformLocation(p,'viewMatrix'),q=gl.getUniformLocation(p,'projectionMatrix')
        if(v&&q)lenses.push([Array.from(gl.getUniform(p,v)),Array.from(gl.getUniform(p,q))])
      }
      return lenses
    })
    assert(pairs.length>0,key+' received no view and projection pair')
    const frames=pairs.map(p=>p[0])
    const native=new Matrix4().fromArray(world)
    const eye=new Vector3().setFromMatrixPosition(native)
    const axis=(m,i)=>new Vector3().setFromMatrixColumn(m,i).normalize()
    const candidates=frames.map((f,index)=>{
      const live=new Matrix4().fromArray(f).invert()
      const origin=new Vector3().setFromMatrixPosition(live).distanceTo(eye)
      const axes=[0,1,2].map(i=>axis(native,i).angleTo(axis(live,i))*180/Math.PI)
      return {index,mm:origin*1000,right:axes[0],up:axes[1],forward:axes[2]}
    })
    const {index,...best}=candidates.sort((a,b)=>a.mm-b.mm)[0]
    stats.views[key]=best
    if(!PROBE&&(key==='21-03'||key==='21-05')){
      const screen=await page.evaluate(()=>({
        top:document.getElementById('modes').getBoundingClientRect().bottom,
        bottom:document.getElementById('navigation').getBoundingClientRect().top
      }))
      const lens=pairs[index][1]
      assert.equal(lens[15],1,'No orthographic camera')
      assert(Math.abs(lens[5]/lens[0]-width/height)<.00001)
      const toClip=new Matrix4().fromArray(lens).multiply(new Matrix4().fromArray(frames[index]))
      const limits=[model.dimensions.Length,model.dimensions.Span].flatMap(d=>[d.minimum,d.maximum])
      const points=limits.map(t=>new Vector3().fromArray(t.point).applyMatrix4(toClip))
      const x=points.map(t=>(1+t.x)*width/2),y=points.map(t=>(1-t.y)*height/2)
      const clearance=[Math.min(...x),width-Math.max(...x),Math.min(...y)-screen.top,screen.bottom-Math.max(...y)]
      console.log(key,'screen margins',clearance.map(v=>v.toFixed(2)).join(', '))
      assert(Math.min(...clearance)>6,'Body and wingtips must fit in the free viewport')
      assert(Math.max((Math.max(...x)-Math.min(...x))/width,(Math.max(...y)-Math.min(...y))/(screen.bottom-screen.top))>.85)
      stats.margins??={}
      stats.margins[key]=clearance
    }
    if(PROBE||best.mm>.02||best.up>.02||best.forward>.02||j%50===49)console.log(key,Object.values(best).map(d=>+d.toFixed(5)).join('  '))
    if(RECORD&&key.match(RECORD==='1'?'^50-':RECORD)){
      await page.waitForTimeout(330)
      await page.screenshot({path:path.join(out,key+'.png')})
    }
    assert.equal(errors.length,0,JSON.stringify(errors.slice(0,4)))
  }
  const metrics=Object.values(stats.views)
  for(const k of ['mm','right','up','forward'])stats[k]=Math.max(...metrics.map(v=>v[k]))
  await fs.writeFile(path.join(out,'results.json'),JSON.stringify(stats,null,2))
  const {views:omit,...summary}=stats
  console.log(views.length,'camera positions',JSON.stringify(summary))
  if(!PROBE){
    assert(stats.mm<.02)
    assert(Math.max(stats.right,stats.up,stats.forward)<.02)
  }
}finally{await browser.close()}
