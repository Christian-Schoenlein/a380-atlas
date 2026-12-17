// Measure cold loading and the first interactive frame separately from
// refining the static illumination. No debug hooks in the deployed viewer.
import {trace} from './pacing-trace.mjs'
import {test,home,out,WEBKIT,MOBILE} from './qa.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
import assert from 'node:assert/strict'
const {RATE,RTT,CPU,LOCAL,NOCACHE,PREVIEW,DRAG,EARLY,PACE,PROFILE,SECS=165}=process.env
const paths=process.argv.slice(2)
await test(async({page,shot,width,height,requests})=>{
  const cdp=WEBKIT?null:await page.context().newCDPSession(page)
  if(cdp){
    await cdp.send('Network.enable')
    if(RATE)await cdp.send('Network.emulateNetworkConditions',{offline:false,latency:+RTT||50,downloadThroughput:+RATE*125000,uploadThroughput:+RATE*31250,connectionType:'cellular4g'})
    if(CPU)await cdp.send('Emulation.setCPUThrottlingRate',{rate:+CPU})
  }
  if(process.env.TUNE)await page.addInitScript(options=>window.LIGHT_TUNE=options,JSON.parse(process.env.TUNE))
  if(process.env.SALT)await page.addInitScript(trace,{salt:+process.env.SALT})
  if(process.env.DECODE)await page.addInitScript(()=>{
    const next=HTMLImageElement.prototype.decode
    HTMLImageElement.prototype.decode=function(...args){
      const name=this.src.slice(-75)
      return next.apply(this,args).catch(e=>{console.warn(location.hash,name,e.message);throw e})
    }
    addEventListener('unhandledrejection',e=>console.warn(location.hash,'unhandled',e.reason?.stack))
    addEventListener('pagehide',()=>console.warn(location.hash,'leaving'))
  })
  if(PROFILE)await page.addInitScript(()=>{
    const api=WebGL2RenderingContext.prototype
    const list=window.__uploads=[]
    for(const key of ['texSubImage2D','texImage2D','texSubImage3D','texImage3D','generateMipmap']){
      const send=api[key]
      api[key]=function(...args){
        const t=performance.now()
        const res=send.apply(this,args)
        const d=performance.now()-t
        if(d>1||key==='texSubImage2D'){
          const src=args.at(-1),q=typeof src==='object'&&src
          list.push([key,Math.round(t),+d.toFixed(2),args[1],q&&(q.src?.split('/').pop()||q.constructor.name),q?.width??args[4],q?.height??args[5],q?.byteLength])
        }
        return res
      }
    }
  })
  await page.addInitScript(()=>{
    const at=()=>performance.timeOrigin+performance.now()
    const trace=window.__stamps={events:[],long:[],frames:[]}
    performance.setResourceTimingBufferSize(4000)
    if(parent===window)addEventListener('message',e=>{
      if(e.data?.app==='A380'&&e.data.action==='tracing'){
        trace.tracing=at()
        requestAnimationFrame(()=>requestAnimationFrame(()=>{trace.guide=at()}))
      }
    })
    addEventListener('skyway:stream',e=>trace.events.push([e.detail.phase,at(),e.detail.view]))
    if(PerformanceObserver.supportedEntryTypes?.includes('longtask')){
      new PerformanceObserver(list=>list.getEntries().forEach(e=>trace.long.push([performance.timeOrigin+e.startTime,e.duration]))).observe({type:'longtask',buffered:true})
    }
    const report=()=>{
      const f=document.getElementById('aircraft')
      trace.frames.push([at(),+(f?.dataset?.samples||0),+(f?.dataset?.revision||0),f?.dataset?.stream])
      requestAnimationFrame(report)
    }
    addEventListener('skyway:stream',()=>requestAnimationFrame(report),{once:true})
  })
  const results=[]
  for(const key of paths){
    await page.goto('about:blank')
    if(cdp&&NOCACHE)await cdp.send('Network.clearBrowserCache')
    const label=key.replaceAll('/','-')
    await page.goto(home+'#'+key)
    const timeout=SECS*1000
    const base=await page.evaluate(()=>performance.timeOrigin)
    await page.waitForFunction(()=>document.querySelector('iframe')?.contentDocument?.querySelector('#aircraft'),null,{timeout:15000})
    const frame=page.frames().find(f=>f.url().includes('model.html'))
    if(process.env.GUIDE){
      await page.waitForTimeout(+process.env.GUIDE)
      console.log(await frame.evaluate(()=>[document.body.className,document.querySelector('#study>div')?.style.maskImage,parent.document.body.dataset,performance.now()]))
      await shot(label+'-entrance')
    }
    await frame.waitForFunction(()=>['preview','complete'].includes(document.querySelector('#aircraft')?.dataset.stream),null,{timeout})
    const preview=await frame.evaluate(()=>window.__stamps.events.at(-1)?.[0])
    if(preview!=='complete'&&!PACE&&!EARLY){
      await page.waitForTimeout(140)
      await shot(label+'-preview')
    }
    if(!PREVIEW&&!EARLY){
      await frame.waitForFunction(()=>document.querySelector('#aircraft')?.dataset.stream==='complete',null,{timeout})
      await page.waitForTimeout(530)
      if(!PACE)await shot(label)
    }
    let drag
    if(DRAG||EARLY){
      if(PROFILE&&cdp){
        await cdp.send('Profiler.enable')
        await cdp.send('Profiler.setSamplingInterval',{interval:400})
        await cdp.send('Profiler.start')
      }
      await frame.evaluate(()=>{
        const frames=window.__stamps.drag=[]
        const step=t=>{frames.push(t);if(!window.__stamps.done)requestAnimationFrame(step)}
        requestAnimationFrame(step)
      })
      await page.mouse.move(width*.60,height*.45)
      await page.mouse.down()
      const start=Date.now()
      const duration=EARLY?Number(EARLY)*1000:3300
      for(let elapsed=0;elapsed<duration;elapsed=Date.now()-start){
        await page.mouse.move(width*(.60+.25*Math.sin(elapsed*.0022)),height*(.45+.118*Math.sin(elapsed*.0038)))
        await page.waitForTimeout(9)
      }
      await page.mouse.up()
      const ft=await frame.evaluate(()=>{window.__stamps.done=true;return window.__stamps.drag})
      if(PROFILE&&cdp){
        const {profile}=await cdp.send('Profiler.stop')
        await cdp.send('Profiler.disable')
        await fs.writeFile(path.join(out,label+'.cpuprofile'),JSON.stringify(profile))
      }
      assert(ft.length>2,'Missing animation callbacks')
      const times=ft.slice(1).map((t,i)=>t-ft[i]).sort((a,b)=>a-b)
      drag={fps:1000*times.length/(ft.at(-1)-ft[0]),p95:times[Math.floor(.95*times.length)],max:times.at(-1)}
      if(!PREVIEW&&EARLY){
        await frame.waitForFunction(()=>document.querySelector('#aircraft')?.dataset.stream==='complete',null,{timeout})
        await page.waitForTimeout(530)
      }
      if(!PACE)await shot(label+'-drag')
    }
    const report=()=>({
      ...window.__stamps,uploads:window.__uploads,diagnosis:window.__diagnosis,
      resources:[...performance.getEntriesByType('navigation'),...performance.getEntriesByType('resource')].map(e=>[e.name.split('/').pop(),performance.timeOrigin+e.startTime,performance.timeOrigin+e.responseEnd,e.transferSize,e.decodedBodySize]),
      state:{...document.querySelector('#aircraft')?.dataset},
      heap:performance.memory?.usedJSHeapSize
    })
    const main=await page.evaluate(report)
    const data=await frame.evaluate(report)
    const resources=[...main.resources,...data.resources].map(([n,s,e,b,d])=>[n,Math.round(s-base),Math.round(e-base),b,d])
    const events=data.events.map(([k,t])=>[k,Math.round(t-base)])
    const ready=events.find(([k])=>k==='preview'||k==='complete')[1]
    const end=events.find(([k])=>k==='complete')?.[1]
    const bytes=to=>Math.round(resources.filter(x=>x[2]<=to).reduce((s,r)=>s+(LOCAL?r[4]:r[3]),0)/1e4)/100
    const guide=main.guide&&Math.round(main.guide-base)
    const result={key,guide,ready,end,first:bytes(ready),total:bytes(Infinity),drag,events}
    console.log(JSON.stringify(result))
    assert(!data.events.some(e=>e[0]==='error'))
    await fs.writeFile(path.join(out,label+'.json'),JSON.stringify({result,resources,main,data,width,height,dpr:process.env.DPR,mobile:MOBILE,rate:RATE,rtt:RTT,base}))
    results.push(result)
  }
  await fs.writeFile(path.join(out,'results.json'),JSON.stringify(results,null,2))
})
