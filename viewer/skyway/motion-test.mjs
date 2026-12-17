// Measure actual display draws and frame intervals during a continuous camera
// move on the public site. No renderer export, debug bundle or video capture.
import {trace} from './pacing-trace.mjs'
import {test,home,out,WEBKIT,MOBILE} from './qa.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
import assert from 'node:assert/strict'
const {RATE,RTT,CPU,EARLY,STEP='walk',START=0,SECONDS=102,STOPPED,TUNE,CPU_LOG}=process.env
const modes={
  walk:['walk/'+START,'#walkPlay','#walkSeek'],
  departure:['model/50-01','#legPlay'],
  landing:['model/44-01','#legPlay'],
  engine:['model/37-01','#rotate'],
  workshop:['model/48-01','#accessPlay'],
  assembly:['model/45-01','#splitPlay']
}
const [view,start,place]=modes[STEP]
await test(async({page,shot,width,height,errors})=>{
  const cdp=WEBKIT?null:await page.context().newCDPSession(page)
  if(cdp&&RATE){
    await cdp.send('Network.enable')
    await cdp.send('Network.emulateNetworkConditions',{offline:false,latency:+RTT||50,downloadThroughput:+RATE*125000,uploadThroughput:+RATE*31250,connectionType:'cellular4g'})
  }
  if(cdp&&CPU)await cdp.send('Emulation.setCPUThrottlingRate',{rate:+CPU})
  await page.addInitScript(()=>{
    performance.setResourceTimingBufferSize(4000)
    window.__measure={count:0,faces:0,heavy:[],alerts:[],initial:[],reset:new Set()}
    if(!window.WebGL2RenderingContext)return
    const frames=__measure
    const proto=WebGL2RenderingContext.prototype
    for(const name of ['drawElements','drawArrays','drawElementsInstanced','drawArraysInstanced']){
      const original=proto[name]
      proto[name]=function(...args){
        frames.count++
        if(args[0]===4){
          const n=name.startsWith('drawArrays')?args[2]:args[1]
          frames.faces+=n*(name.endsWith('Instanced')?args.at(-1):1)/3
        }
        return original.apply(this,args)
      }
    }
    const now=()=>performance.now()
    for(const k of ['texSubImage2D','texSubImage3D','texImage2D','texImage3D','generateMipmap','bufferData','readPixels','compileShader','getShaderParameter','getProgramParameter','clientWaitSync']){
      const desc=proto[k]
      proto[k]=function(...args){
        const at=now()
        const res=desc.apply(this,args)
        const cost=now()-at
        if(cost>4)frames.heavy.push([Math.round(at),k,Math.round(cost),+args[4]||0])
        return res
      }
    }
    for(const event of ['webglcontextlost','contextlost','webglcontextrestored','contextrestored']){
      addEventListener(event,e=>{
        const details=[event,e.target.id,e.target.tagName,e.statusMessage,Math.round(performance.now())]
        if(!frames.playable){
          frames.initial.push(details)
          if(event.endsWith('lost'))frames.reset.add(e.target.id)
          else frames.reset.delete(e.target.id)
        }else frames.alerts.push(details)
      },true)
    }
    addEventListener('skyway:stream',e=>{
      if(e.detail.error)frames.alerts.push(e.detail.error)
      if(['preview','complete'].includes(e.detail.phase))frames.playable=true
    })
    if(PerformanceObserver.supportedEntryTypes?.includes('longtask')){
      new PerformanceObserver(e=>e.getEntries().forEach(x=>frames.heavy.push([Math.round(x.startTime),'long',Math.round(x.duration)]))).observe({type:'longtask',buffered:true})
    }
  })
  if(process.env.TRACE)await page.addInitScript(trace,{salt:+process.env.SALT||0})
  if(TUNE)await page.addInitScript(settings=>{window.LIGHT_TUNE=settings},JSON.parse(TUNE))
  await page.goto(home+'#'+view)
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentDocument?.querySelector('#aircraft'),null,{timeout:35000})
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  await frame.waitForFunction(q=>{
    const f=document.getElementById('aircraft')
    return f.dataset.stream==='complete'||q&&f.dataset.stream==='preview'
  },!!EARLY,{timeout:220000})
  const p=frame.locator(start)
  await p.waitFor()
  if(!EARLY)await page.waitForTimeout(770)
  const ready=await frame.evaluate(()=>[performance.now(),document.querySelector('#aircraft').dataset.stream])
  console.log(view,ready,STEP)
  if(CPU_LOG&&cdp){
    await cdp.send('Profiler.enable')
    await cdp.send('Profiler.setSamplingInterval',{interval:550})
    await cdp.send('Profiler.start')
  }
  await p[MOBILE?'tap':'click']()
  const photos=[]
  let index=0
  if(process.env.STILLS){
    const moments=process.env.STILLS.split(',').map(Number)
    const startTime=Date.now()
    const sample=async()=>{
      if(index===moments.length)return
      const t=moments[index++]
      const pause=startTime+t*1000-Date.now()
      if(pause>0)await page.waitForTimeout(pause)
      const name=STEP+'-'+String(t).padStart(3,'0')
      const progress=await frame.evaluate(({place})=>{
        const f=document.getElementById('aircraft')
        return [performance.now(),+document.querySelector(place).value,f.dataset.stream,f.dataset.revision]
      },{place})
      await shot(name)
      console.log(name,...progress)
      await sample()
    }
    photos.push(sample())
  }
  const capture=await frame.evaluate(async({start,place,seconds,autoEnd})=>{
    const f=document.getElementById('aircraft'),button=document.querySelector(start),range=place?document.querySelector(place):null
    const stamps=[],phase=__measure
    const t0=performance.now()
    let last=t0
    await new Promise(resolve=>{
      function sample(now){
        const dt=now-t0
        stamps.push([+dt.toFixed(2),phase.count,+f.dataset.revision||0,range?+range.value:0,+f.dataset.triangles||0,
          Math.round(performance.memory?.usedJSHeapSize/1e6)||0,f.dataset.position?.slice(0,7),f.dataset.stream,Math.round(phase.faces)])
        phase.faces=0
        phase.count=0
        if(performance.now()-last>10000){
          last=performance.now()
          console.log('advance',Math.round(dt),stamps.length,stamps.at(-1))
        }
        if(dt>=seconds*1000||dt>900&&autoEnd&&button.getAttribute('aria-pressed')==='false')return resolve()
        requestAnimationFrame(sample)
      }
      requestAnimationFrame(sample)
    })
    return {t0,stamps,initial:phase.initial,reset:[...phase.reset],trace:window.__diagnosis,heavy:phase.heavy.filter(x=>x[0]>t0).map(([at,...s])=>[+(at-t0).toFixed(1),...s]),alerts:phase.alerts,
      location:location.hash,position:f.dataset.position,natural:range&&[range.value,range.max],duration:performance.now()-t0}
  },{start,place,seconds:+SECONDS,autoEnd:STEP==='walk'||!!STOPPED})
  await Promise.all(photos)
  if(CPU_LOG&&cdp){
    const {profile}=await cdp.send('Profiler.stop')
    await fs.writeFile(path.join(out,STEP+'.cpuprofile'),JSON.stringify(profile))
  }
  await shot(STEP)
  const summary=await frame.evaluate(()=>({
    url:location.hash,resources:performance.getEntriesByType('resource').map(e=>[e.name.split('/').pop(),Math.round(e.startTime),Math.round(e.responseEnd),e.transferSize]),
    duration:performance.now()
  }))
  const stats=f=>{
    const dt=f.slice(1).map((b,i)=>+(b[0]-f[i][0]).toFixed(2)).sort((a,b)=>a-b)
    const p=f=>dt[Math.floor(dt.length*f)]
    return {frames:f.length,fps:+(1000*dt.length/(f.at(-1)[0]-f[0][0])).toFixed(2),median:p(.5),p95:p(.95),p99:p(.99),worst:dt.at(-1),over25:dt.filter(x=>x>25).length,over50:dt.filter(x=>x>50).length}
  }
  const real=capture.stamps.filter(f=>f[1]>0)
  assert(real.length>=2)
  const results={composited:stats(real),refresh:stats(capture.stamps),count:new Set(real.map(f=>f[2])).size}
  console.log(STEP,JSON.stringify(results),capture.natural,capture.alerts)
  const rec={ready,width,height,rate:RATE,mobile:!!MOBILE,webkit:!!WEBKIT,results,...capture,...summary}
  await fs.writeFile(path.join(out,STEP+'.json'),JSON.stringify(rec))
  if(capture.initial.length)console.log('First graphics submission',capture.initial)
  assert.deepEqual(capture.reset,[],'A context did not recover before first frame')
  assert.deepEqual(capture.alerts,[],'Renderer failure after entry')
  if(STEP==='walk'){
    const map=await frame.evaluate(()=>{
      const f=document.getElementById('walkDrawing')
      const pixels=f.getContext('2d').getImageData(0,0,f.width,f.height).data
      let inside=0
      for(let i=3;i<pixels.length;i+=4)inside+=pixels[i]>0
      return inside
    })
    console.log('Deck map pixels',map)
    assert(map>4000,'Deck map did not survive the first GPU submission')
  }
  if(STEP==='walk'&&+SECONDS>95)assert.equal(capture.natural[0],capture.natural[1])
})
