// Opening every camera in a single renderer catches stale light fields,
// cancellation errors, memory growth and missing regional tiles.
import {measure} from './qa-gl.mjs'
import {test,home,out} from './qa.mjs'
import {device} from '../qa-gpu.mjs'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import path from 'node:path'

const {START=0,COUNT=485,LIST='',RESUME,ONE_SHOT,TUNE,PNG}=process.env
await test(async({page,errors,requests})=>{
  const cdp=process.env.GC&&await page.context().newCDPSession(page)
  if(process.env.CHECK_GPU)await page.addInitScript(measure)
  if(TUNE)await page.addInitScript(options=>window.LIGHT_TUNE=options,JSON.parse(TUNE))
  const log=path.join(out,'camera.jsonl')
  if(!RESUME)await fs.writeFile(log,'')
  const done=RESUME?new Set((await fs.readFile(log,'utf8')).trim().split('\n').filter(Boolean).map(s=>JSON.parse(s).key)):new Set()
  await page.addInitScript(()=>{
    window.failures=[]
    addEventListener('webglcontextlost',e=>{
      const phase=e.target.dataset.stream
      console.warn('Context change',phase,location.hash,Math.round(performance.now()))
      if(window.inspectionStarted)failures.push('context lost')
    },true)
    addEventListener('skyway:stream',({detail})=>{
      if(detail.error)failures.push(String(detail.error))
    })
  })
  let frame
  async function enter(key){
    await page.goto(home+'#model/'+key)
    await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA,null,{timeout:24000})
    frame=page.frames().find(f=>f.url().includes('model.html'))
    await frame.waitForFunction(()=>document.querySelector('#aircraft')?.dataset.stream==='complete',null,{timeout:30000})
    await device(frame,'aircraft')
    await frame.evaluate(()=>window.inspectionStarted=true)
  }
  await enter('02-01')
  const cameras=await frame.evaluate(()=>Object.keys(modelQA.shots).sort())
  assert.equal(cameras.length,485)
  const keys=LIST?LIST.split(','):cameras.slice(+START,+START + +COUNT)
  let n=0
  for(const key of keys){
    if(done.has(key))continue
    const t=Date.now(),pos=requests.length
    if(ONE_SHOT)await enter(key)
    else await page.evaluate(k=>flightQA.bookmark.to('model/'+k),key)
    try{
      await frame.waitForFunction(k=>{
        const q=window.modelQA,el=document.getElementById('aircraft')
        return q?.current===k&&!document.body.hasAttribute('aria-busy')&&q.mode==='model'&&q.plane.activeShot?.id===k&&el.dataset.stream==='complete'
      },key,{timeout:30000})
      const loaded=Date.now()-t
      await frame.waitForFunction(()=>!document.querySelector('#aircraft').dataset.samples||Number(document.querySelector('#aircraft').dataset.samples)>=4,null,{timeout:1900}).catch(()=>{})
      // Late 4K artwork can restart the temporal accumulation after the initial pass.
      await frame.evaluate(async()=>{
        const canvas=document.querySelector('#aircraft')
        let idle=0
        for(let i=0;i<145&&idle<4;i++){
          await new Promise(r=>requestAnimationFrame(r))
          idle=+canvas.dataset.samples>=modelQA.plane.finish.count?idle+1:0
        }
      })
      if(cdp)await cdp.send('HeapProfiler.collectGarbage')
      const stats=await frame.evaluate(()=>{
        const el=document.getElementById('aircraft')
        return {shot:modelQA.plane.activeShot.id,stream:el.dataset.stream,samples:+el.dataset.samples,
          triangles:+el.dataset.triangles,draws:+el.dataset.draws,light:el.dataset.lighting,
          controls:[...document.querySelectorAll('#conditions,#legs,#shafts,#assembly,#workshop,#part')].filter(k=>k.offsetWidth).map(k=>k.id),
          gpu:window.readGL?.().at(-1),geometry:modelQA.plane.source.bytes,failed:window.failures,heap:performance.memory?.usedJSHeapSize}
      })
      const shot=path.join(out,key+(PNG?'.png':'.jpg'))
      await page.screenshot(PNG?{path:shot}:{path:shot,type:'jpeg',quality:92})
      const record={key,loaded,ms:Date.now()-t,requests:requests.length-pos,bytes:requests.slice(pos).reduce((sum,r)=>sum+r.size,0),...stats}
      assert.equal(record.shot,key)
      assert.equal(stats.failed.length,0,String(stats.failed))
      if(errors.length)throw Error(errors.at(-1))
      await fs.appendFile(log,JSON.stringify(record)+'\n')
      if(++n%10===0||n<=5)console.log(key,n,loaded,record.ms,record.bytes,record.samples,record.heap)
    }catch(error){
      console.error('Error on camera',key,String(error),await frame.evaluate(()=>[location.hash,modelQA?.current,modelQA?.mode,document.body.className,document.querySelector('#aircraft')?.dataset,window.failures]).catch(()=>null))
      await page.screenshot({path:path.join(out,'error.png')}).catch(()=>{})
      throw error
    }
  }
  console.log('Checked',n,'cameras')
})
