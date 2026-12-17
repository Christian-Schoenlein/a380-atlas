import {gpuFlags} from './qa-gpu.mjs'
// Instrument the delivered local file with no network. Measure Cold/Repeated
// scene transitions separately from the time to finish all AA samples.
import {chromium,webkit} from 'playwright'
import {pathToFileURL} from 'node:url'
import fs from 'node:fs/promises'
import path from 'node:path'
import assert from 'node:assert/strict'
const {WEBKIT,MOBILE,EXPLORER='build/Light lab',OUT='qa/photometry/timing',TUNE='',TRACE='',MOVE=''}=process.env
const file=path.resolve(EXPLORER,'Explore A380.html')
const browser=await (WEBKIT?webkit.launch({headless:true}):chromium.launch({channel:'chromium',headless:true,args:gpuFlags}))
const page=await browser.newPage({offline:true,deviceScaleFactor:+(process.env.DPR||1),isMobile:!!MOBILE,hasTouch:!!MOBILE,viewport:MOBILE?{width:390,height:844}:{width:1440,height:960}})
const issues=[]
page.on('pageerror',err=>issues.push(err.message))
page.on('requestfailed',q=>issues.push(q.url().slice(0,200)))
page.on('request',q=>{if(/^https?:/.test(q.url()))issues.push('External resource')})
page.on('console',m=>{if(m.type()==='error'||m.text().includes('GL_INVALID')){issues.push(m.text());console.error(m.text().slice(-450))}})
const result=[]
try{
  await fs.mkdir(path.dirname(OUT),{recursive:true})
  await page.addInitScript(({TUNE,TRACE})=>{
    if(TUNE)window.LIGHT_TUNE=JSON.parse(TUNE)
    const gl=WebGL2RenderingContext.prototype
    let t0=0,stamps=[],totals={},blocks={},last=0,ticks=[]
    const now=()=>performance.now()-t0
    const frame=()=>{const t=now();ticks.push(t-last);last=t;requestAnimationFrame(frame)}
    requestAnimationFrame(frame)
    window.begin=()=>{stamps=[];totals={};blocks={};last=0;ticks=[];t0=performance.now()}
    window.done=()=>({time:now(),stamps,totals,blocks,ticks})
    window.begin()
    if(!TRACE)return
    for(const key of ['createShader','shaderSource','compileShader','getShaderParameter','createProgram','linkProgram','useProgram','getProgramParameter','getProgramInfoLog','getUniformLocation','getActiveUniform','texImage2D','texSubImage2D','texStorage3D','texStorage2D','texSubImage3D','drawArrays','drawElements','drawElementsInstanced','bufferData','readPixels']){
      const proto=gl[key]
      gl[key]=function(...args){
        const t=now()
        const v=proto.apply(this,args)
        const took=now()-t
        const a=totals[key]??=[0,0]
        a[0]+=took;a[1]++
        if(took>3||key==='compileShader'||key==='linkProgram')stamps.push([Math.round(t),key,Math.round(took*10)/10])
        return v
      }
    }
    const add=HTMLHeadElement.prototype.append
    HTMLHeadElement.prototype.append=function(...els){
      for(const e of els)if(e.tagName==='SCRIPT'){
        const data=blocks[e.src.split('/').pop()]=[Math.round(now()),null]
        e.addEventListener('load',()=>{data[1]=Math.round(now())})
      }
      return add.apply(this,els)
    }
    if(typeof Uint8Array.fromBase64==='function'){
      const decode=Uint8Array.fromBase64
      Uint8Array.fromBase64=function(...v){
        const t=now(),out=decode.apply(this,v)
        if(out.length>500000)stamps.push([Math.round(t),'decode '+out.length,Math.round(now()-t)])
        return out
      }
    }
  },{TUNE,TRACE})
  page.setDefaultTimeout(75000)
  for(const key of process.argv.slice(2)){
    if(result.length)await page.evaluate(hash=>{window.begin();location.hash=hash},key)
    else await page.goto(pathToFileURL(file).href+'#'+key,{waitUntil:'domcontentloaded'})
    await page.waitForFunction(k=>{
      const c=document.getElementById('aircraft')
      return c&&!c.hidden&&c.dataset.view===k&&+c.dataset.triangles>0&&!document.body.hasAttribute('aria-busy')
    },key)
    const record=await page.evaluate(()=>window.done())
    const compact=Object.entries(record.totals).filter(([k,a])=>a[0]>7).map(([k,a])=>[k,Math.round(a[0])])
    const slowest=Object.entries(record.blocks).sort((a,b)=>b[1][1]-a[1][1])[0]
    const ms=[record.time,Math.max(...record.ticks),record.ticks.length].map(Math.round)
    console.log(key,...ms,slowest?.[0],slowest?.[1],JSON.stringify(Object.fromEntries(compact)))
    await page.waitForFunction(n=>{const s=document.getElementById('aircraft').dataset.samples;return !s||+s>=n},MOBILE?5:9)
    const quality=await page.evaluate(()=>window.done())
    const sample={key,record,quality}
    if(MOVE){
      const b=await page.locator('#aircraft').boundingBox()
      await page.mouse.move(b.x+b.width*.51,b.y+b.height*.54)
      await page.evaluate(()=>{
        window.held=null
        document.getElementById('aircraft').addEventListener('pointerdown',e=>window.held=e.pointerId,{once:true})
      })
      // OrbitControls uses native pointer capture. Hold an actual button,
      // then feed one movement per animation frame independent of IPC.
      await page.mouse.down()
      const {samples,changed}=await page.evaluate(async()=>{
        if(window.held==null)throw Error('Viewer did not receive mouse down')
        const el=document.getElementById('aircraft')
        const r=el.getBoundingClientRect()
        const cx=r.x+r.width*.51,cy=r.y+r.height*.54
        const count=140,pts=[]
        let changed=0
        const send=(ev,x,y)=>el.dispatchEvent(new PointerEvent(ev,{bubbles:true,clientX:x,clientY:y,
          buttons:1,button:-1,pointerId:window.held,pointerType:'mouse',isPrimary:true}))
        let last=performance.now()
        for(let i=1;i<=count;i++){
          await new Promise(r=>requestAnimationFrame(r))
          let time=performance.now()
          pts.push(time-last)
          last=time
          if(!el.dataset.samples||+el.dataset.samples<=1)changed++
          send('pointermove',cx+.09*r.width*Math.sin(i*Math.PI*2/count),cy+.035*r.height*Math.sin(i*Math.PI*4/count))
        }
        return {samples:pts,changed}
      })
      await page.mouse.up()
      assert(changed>samples.length*.7,'Too many idle frames during movement')
      sample.move=samples
      sample.changed=changed
      const rates=samples.slice(6).sort((a,b)=>a-b)
      console.log('motion',Math.round(1000*rates.length/rates.reduce((a,b)=>a+b)),[.50,.95,.99].map(q=>Math.round(rates[Math.floor(q*rates.length)])))
    }
    result.push(sample)
    await fs.writeFile(OUT+'.json',JSON.stringify(result))
    console.log('  idle',Math.round(quality.time-record.time),'ms')
  }
  assert.equal(issues.length,0,issues.join('\n').slice(-400))
}finally{await browser.close()}
