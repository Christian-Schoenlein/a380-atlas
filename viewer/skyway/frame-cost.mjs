// Run sustained off-vsync bursts against the real animation and its drawing
// buffer. A fence measures time until GPU completion. This is a throughput
// test, separate from the public edition's real-time presentation test.
import {test,home,out} from './qa.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
import assert from 'node:assert/strict'

const {REPS=4,BURST=17,CASES='home bank reveal assembly core blades spool return reassembly boarding cockpit splice aisle galley washroom cabin window cargo crew orbit'}=process.env
async function costs({n,N,list,model}){
    const stage=model?modelQA.plane:window.stage
    const gl=stage.renderer.getContext()
    const {drawingBufferWidth:w,drawingBufferHeight:h}=gl
    const ext=gl.getExtension('EXT_disjoint_timer_query_webgl2')
    const now=()=>performance.now()
    const tasks=new MessageChannel()
    // Yield to the browser between polls. Never synchronously read pixels.
    function drained(){
      const sync=gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE,0)
      gl.flush()
      const start=now()
      return new Promise((resolve,reject)=>{
        function poll(){
          const status=gl.clientWaitSync(sync,0,0)
          if(status===gl.TIMEOUT_EXPIRED&&now()-start<8000)tasks.port2.postMessage(null)
          else{
            gl.deleteSync(sync)
            if(status===gl.WAIT_FAILED||status===gl.TIMEOUT_EXPIRED)reject(Error('GPU fence failure'))
            else resolve()
          }
        }
        tasks.port1.onmessage=poll
        tasks.port2.postMessage(null)
      })
    }
    const scenes={home:0,bank:1.04,reveal:3.71,wings:6.9,shells:7.32,assembly:8.6,swing:9.08,transfer:10.305,intake:10.68,core:12.9,blades:14.33,spool:16.5,return:17.2,reassembly:18.08,boarding:20.81,cockpit:22.78,splice:24.08,aisle:26.3,galley:30.02,washroom:33.69,cabin:36.87,window:41,cargo:44.24,crew:47.26,orbit:52.19}
    const draws={}
    function render(id,i=0){
      if(model){
        stage.draw()
        stage.finish.cancel()
        if(!i)draws[id]={calls:+stage.canvas.dataset.draws,triangles:+stage.canvas.dataset.triangles}
        return
      }
      const offset=i/60
      const t=scenes[id]+(id==='home'?0:offset)
      const view=stage.direct(t,scenes[id]+offset)
      const {calls,triangles}=stage.draw(view,scenes[id]+offset,{preview:id==='home'})
      if(!i)draws[id]={calls,triangles}
    }
    for(const id of list){
      render(id)
      render(id,1)
      await drained()
    }
    const records=[]
    for(let j=0;j<n;j++){
      for(const id of (j%2?[...list].reverse():list)){
        await new Promise(r=>requestAnimationFrame(r))
        const q=ext&&gl.createQuery()
        if(q)gl.beginQuery(ext.TIME_ELAPSED_EXT,q)
        const start=now()
        for(let i=0;i<N;i++)render(id,i)
        const submitted=now()
        if(q)gl.endQuery(ext.TIME_ELAPSED_EXT)
        await drained()
        const end=now()
        const gpu=q&&gl.getQueryParameter(q,gl.QUERY_RESULT_AVAILABLE)&&!gl.getParameter(ext.GPU_DISJOINT_EXT)
           ?gl.getQueryParameter(q,gl.QUERY_RESULT)/1e6/N:null
        if(q)gl.deleteQuery(q)
        records.push({id,j,...draws[id],submit:(submitted-start)/N,total:(end-start)/N,gpu})
      }
    }
    tasks.port1.close();tasks.port2.close()
    return {w,h,N,n,ext:!!ext,records}
}

await test(async({page,device})=>{
  const {INSIDE,TUNE}=process.env
  if(TUNE)await page.addInitScript(options=>window.LIGHT_TUNE=options,JSON.parse(TUNE))
  let gfx,profile
  if(!INSIDE){
    await page.goto(home+'rushes.html')
    await page.waitForFunction(()=>window.markers,null,{timeout:30000})
    gfx=await device()
    profile=await page.evaluate(costs,{n:+REPS,N:+BURST,list:CASES.split(' ')})
  }else{
    const shots=INSIDE.split(' ')
    await page.goto(home+'#model/'+shots[0])
    await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA)
    const frame=page.frames().find(f=>f.url().includes('model.html'))
    for(const key of shots){
      if(profile)await page.evaluate(k=>flightQA.bookmark.to('model/'+k),key)
      await frame.waitForFunction(k=>{
        const {plane:s}=modelQA
        return s.activeShot?.id===k&&s.canvas.dataset.stream==='complete'&&+s.canvas.dataset.samples>=s.finish.count
      },key,{timeout:40000})
      if(!gfx)gfx=await (await import('../qa-gpu.mjs')).device(frame,'aircraft')
      await page.waitForTimeout(330)
      const block=await frame.evaluate(costs,{n:+REPS,N:+BURST,model:true,list:[key]})
      if(!profile)profile=block
      else profile.records.push(...block.records)
    }
  }
  console.log(profile.w,profile.h,'GPU timestamp',profile.ext)
  assert(profile.records.length>0)
  const group=Object.groupBy(profile.records,x=>x.id)
  for(const [scene,values] of Object.entries(group)){
    const metric=k=>{
      const v=values.map(d=>d[k]).filter(t=>t!==null).sort((a,b)=>a-b)
      return v.length?Number(v[Math.floor(v.length/2)].toFixed(2)):null
    }
    console.log(scene,values[0].calls,values[0].triangles,metric('submit'),metric('total'),metric('gpu'))
  }
  await fs.writeFile(path.join(out,'costs.json'),JSON.stringify({...profile,gfx},null,2))
})
