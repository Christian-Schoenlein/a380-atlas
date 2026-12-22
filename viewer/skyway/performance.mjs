// Public, uninstrumented build. Observe UI state, actual canvas size and
// requestAnimationFrame cadence including inter-shot transitions and stalls.
import {trace} from './pacing-trace.mjs'
import {cuts,cue} from './flight/launch.js'
import {parseTake,first,length} from './flight/choices.js'
import fs from 'node:fs/promises'
import path from 'node:path'
import {test,home,out,WEBKIT,MOBILE} from './qa.mjs'
import assert from 'node:assert/strict'
const {RATE,RTT,CPU,THINK,STOP,FAST,PASS=1,SECS=70,SWITCH,ENTER,TAKE,REVEAL_MS}=process.env
const entry=new URL(home)
if(TAKE!==undefined){
  assert.notEqual(parseTake(TAKE),null,'Use 0 for Original or an opening number from 1 to 10')
  entry.searchParams.set('take',TAKE)
}
if(ENTER)entry.hash=ENTER
const direct=entry.hash==='#tour'
const fullTour=!STOP&&(!ENTER||direct)
const view=fullTour?'tour':entry.hash.slice(1).split('/')[0]||'home'
await test(async({page,shot,width,height,device,errors})=>{
  if((RATE||CPU)&&!WEBKIT){
    const cdp=await page.context().newCDPSession(page)
    await cdp.send('Network.enable')
    if(RATE)await cdp.send('Network.emulateNetworkConditions',{offline:false,latency:+RTT||50,downloadThroughput:+RATE*125000,uploadThroughput:+RATE*31250,connectionType:'cellular4g'})
    if(CPU)await cdp.send('Emulation.setCPUThrottlingRate',{rate:+CPU})
  }
  if(process.env.SALT)await page.addInitScript(trace,{salt:+process.env.SALT})
  await page.addInitScript(()=>{
    const trace=window.__stamps={stream:[],activity:[],long:[],ready:0,open:0,transition:0,done:0,samples:[],marks:[]}
    performance.setResourceTimingBufferSize(4000)
    if(PerformanceObserver.supportedEntryTypes?.includes('longtask')){
      new PerformanceObserver(list=>list.getEntries().forEach(e=>trace.long.push([Math.round(e.startTime),Math.round(e.duration)]))).observe({type:'longtask',buffered:true})
    }
    const now=()=>Math.round(performance.now()*10)/10
    let route='',status=false
    document.addEventListener('DOMContentLoaded',()=>{
      const f=document.getElementById('flight'),buf=document.getElementById('buffer'),time=document.getElementById('time')
      if(!f)return
      function measure(){
        const t=now()
        const b=document.body
        const current=b.dataset.view
        if(current!==route){
          trace.stream.push([current,t])
          if(current==='tour')trace.transition=t
          if(current==='flight'&&trace.transition&&!trace.done)trace.done=t
          route=current
        }
        if(!trace.ready&&!b.hasAttribute('data-boot'))trace.ready=t
        if(!trace.open&&trace.ready&&getComputedStyle(document.getElementById('explore')).opacity>.88)trace.open=t
        if(buf.hidden!==status){
          status=buf.hidden
          trace.activity.push([t,status?'clear':'buffer'])
        }
        trace.samples.push([t,f.width,f.height,route,route==='tour'?time.valueAsNumber:0])
        if(!trace.done||t-trace.done<2500)requestAnimationFrame(measure)
      }
      requestAnimationFrame(measure)
    })
  })
  for(let i=1;i<=+PASS;i++){
    const started=Date.now()
    const label='pass-'+i
    page.setDefaultTimeout(75000)
    if(i===1)await page.goto(entry.href,{waitUntil:'domcontentloaded'})
    else await page.reload({waitUntil:'domcontentloaded'})
    const debug=extra=>page.evaluate(()=>{
      const stats=__stamps
      const summary=record=>[record.name.split('/').slice(-2).join('/'),record.initiatorType,Math.round(record.startTime),Math.round(record.responseStart),Math.round(record.responseEnd),record.transferSize,record.decodedBodySize]
      return {...stats,dpr:devicePixelRatio,cores:navigator.hardwareConcurrency,href:location.href,
        diagnosis:window.__diagnosis,metrics:performance.getEntriesByType('resource').map(summary),nav:performance.getEntriesByType('navigation').map(summary),
        heap:performance.memory?.usedJSHeapSize}
    })
    let gfx
    try{
      await page.waitForFunction(()=>!!__stamps.ready)
      if(!ENTER)gfx=await device()
      console.log('Displayed after',await page.evaluate(()=>__stamps.ready),'ms')
      if(!fullTour)await page.waitForTimeout(+STOP||2900)
      else{
        if(!direct){
          await page.waitForTimeout(+THINK||580)
          await page.locator('#explore').click()
        }
        await page.waitForFunction(()=>__stamps.done,null,{timeout:+SECS*1000})
        await page.waitForTimeout(1100)
        if(SWITCH){
          for(const [role,id] of [['cutaway','cutaway'],['assembly','assembly'],['flight','flight']]){
            await page.locator('[data-go='+role+']').click()
            await page.waitForFunction(v=>document.body.dataset.ready===v,id)
            await page.waitForTimeout(2050)
          }
        }
        if(i<+PASS){
          if(direct)await page.evaluate(()=>history.replaceState(null,'','#tour'))
          else{await page.locator('#back').click();await page.waitForFunction(()=>document.body.dataset.ready==='home')}
        }
      }
    }finally{
      const data={...await debug(),width,height,mobile:!!MOBILE,webKit:!!WEBKIT,mbps:RATE,rtt:RTT,cpu:CPU,gfx}
      await fs.writeFile(path.join(out,label+'.json'),JSON.stringify(data))
      const q=data.samples.filter(s=>s[3]===view&&s[0]>=data.ready)
      const delta=q.slice(1).map((a,i)=>a[0]-q[i][0])
      delta.sort((a,b)=>a-b)
      const stat=q=>Math.round(delta[Math.floor(q*delta.length)]*10)/10
      const fps=1000*(q.length-1)/(q.at(-1)?.[0]-q[0]?.[0])
      if(fullTour){
        const at=t=>q.find(sample=>sample[4]>=t)?.[0]
        const span=(a,b)=>Math.round(at(b)-at(a))
        // The decks first appear before the selectable separation. Include
        // the interval that crosses each boundary, even if a frame was late.
        function measure(label,from,to,budget){
          const gaps=[]
          for(let i=1;i<q.length;i++){
            if(q[i][4]<from||q[i-1][4]>to)continue
            gaps.push({ms:q[i][0]-q[i-1][0],at:q[i-1][4]})
          }
          if(!gaps.length){assert(!budget,'Missing '+label+' samples');return}
          gaps.sort((a,b)=>a.ms-b.ms)
          const worst=gaps.at(-1)
          console.log(label,TAKE??'default',{
            frames:gaps.length+1,fps:(1000*gaps.length/gaps.reduce((sum,g)=>sum+g.ms,0)).toFixed(2),
            p95:gaps[Math.floor(gaps.length*.95)].ms.toFixed(1),worst:worst.ms.toFixed(1),at:worst.at
          })
          if(budget)assert(worst.ms<=+budget,`${label} took ${worst.ms.toFixed(1)} ms at ${worst.at} s`)
        }
        measure('Deck reveal',cue(1.84),cue(5.53),REVEAL_MS)
        measure('Opening',cue(first),cue(first+length))
        assert(!data.metrics.some(r=>r[0].endsWith('.mp4')),'Live tour fetched a film')
        console.log('Elapsed ms', {separation:span(cue(5.84),cue(9.4)),fan:span(cuts.engine,cuts.pull),
          pull:span(cuts.pull,cuts.wide),dive:span(cuts.wide,cuts.cockpit),
          scan:span(cuts.section,cuts.aisle),cabin:span(cuts.aisle,cuts.exit)})
      }
      const duration=fullTour?data.done-Math.max(data.transition,data.ready):undefined
      console.log({label,duration,open:data.open,fps:fps.toFixed(2),p50:stat(.5),p95:stat(.95),p99:stat(.99),max:Math.round(delta.at(-1)),long:delta.filter(x=>x>50).length,waits:data.activity,res:[...new Set(q.map(a=>a.slice(1,3).join('×')))],wall:Date.now()-started})
      await shot(label)
      assert(!errors.length&&!data.metrics.some(r=>r[0].includes('share.jpg')))
    }
  }
})
