// TEST=1 build. Real frame cadence and a repeatable camera path through
// the moving (non-progressive) renderer. Keep readbacks out of timing runs.
import {test,home,out} from './qa.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
import {trace} from './pacing-trace.mjs'
import assert from 'node:assert/strict'

const {FRAMES=90,TUNE='{}',SHOTS='1',VIEWS='01-43,24-19,01-35,37-01'}=process.env
const paths={
  '01-43':[['main',.09,-.03],['carpet',-.24,-.03]],
  '24-19':[['ceiling',.25,0],['floor',-.16,0]],
  '01-35':[['wall',0,-.17],['doors',-.33,2.77]],
  '37-01':[['engine',.27,0]]
}
// Smooth sections of the cabin in the 1920 x 1152 walkthrough, x/y/w/h.
const crops={main:[.51,.037,.122,.285],ceiling:[.548,.055,.112,.225],
  wall:[.13,.41,.155,.35,true],doors:[.738,.164,.194,.561,true],carpet:[.412,.61,.063,.225]}
function lines([x,y,w,h,vertical]){
  const gl=modelQA.plane.renderer.getContext(),W=gl.drawingBufferWidth,H=gl.drawingBufferHeight
  const cols=Math.floor(w*W),rows=Math.floor(h*H),bytes=new Uint8Array(4*cols*rows)
  gl.readPixels(Math.floor(x*W),Math.floor((1-y-h)*H),cols,rows,gl.RGBA,gl.UNSIGNED_BYTE,bytes)
  const luma=new Array(vertical?cols:rows).fill(0)
  for(let i=0,k=0;i<rows;++i)for(let j=0;j<cols;++j,k+=4)
    luma[vertical?j:i]+=(.299*bytes[k]+.587*bytes[k+1]+.114*bytes[k+2])/(vertical?rows:cols)
  return luma
}
// Subtract the converged image to remove the real panel lighting, then
// measure row/column error above the local mean in 8-bit display levels.
function stripeError(a,b){
  const delta=a.map((v,i)=>v-b[i])
  const sq=delta.slice(16,-16).map((v,i)=>(v-delta.slice(i,i+33).reduce((x,y)=>x+y)/33)**2)
  return Math.sqrt(sq.reduce((x,y)=>x+y)/sq.length)
}
await test(async({page,shot,width,height})=>{
  const result=[]
  if(process.env.TRACE)await page.addInitScript(trace,{})
  await page.addInitScript(options=>{window.LIGHT_TUNE=options},JSON.parse(TUNE))
  for(const id of VIEWS.split(',')){
    await page.goto(home+'#'+(id.startsWith('sit/')?id:'model/'+id))
    await page.waitForFunction(()=>document.querySelector('iframe')?.contentDocument?.querySelector('#aircraft'))
    const frame=page.frames().find(f=>f.url().includes('model.html'))
    await frame.waitForFunction(id=>window.modelQA&&
      (id.startsWith('sit/')?modelQA.A.items[modelQA.focus?.id]?.props?.seat_id===id.split('/')[1]:modelQA.current===id)&&
      modelQA.plane?.canvas.dataset.stream==='complete'&&
      +modelQA.plane.canvas.dataset.samples===modelQA.plane.finish?.count,id,{timeout:35000})
    const meta=await frame.evaluate(()=>{
      const {plane:p}=modelQA,c=p.live,gl=p.renderer.getContext(),ext=gl.getExtension('WEBGL_debug_renderer_info')
      const at=c.position.clone(),aim=p.orbit.target.clone(),base=c.quaternion.clone()
      window.pathStep=(q,dy=0)=>{
        c.position.copy(at)
        c.quaternion.copy(base)
        if(p.rotor){
          c.rotateY(q)
          c.position.sub(aim).applyQuaternion(c.quaternion.clone().multiply(base.clone().invert())).add(aim)
        }else{
          c.rotateX(q)
          c.rotateY(dy)
          c.zoom=1+Math.abs(q)*.6
          c.updateProjectionMatrix()
        }
        c.updateMatrixWorld(true)
        p.draw()
      }
      return {gpu:gl.getParameter(ext?ext.UNMASKED_RENDERER_WEBGL:gl.RENDERER),w:p.canvas.width,h:p.canvas.height,
        draws:p.canvas.dataset.draws,triangles:p.triangles,msaa:p.finish.target.samples,count:p.finish.count,slow:p.finish.tracking.slow}
    })
    async function run(spin){
      const samples=await frame.evaluate(async({n,spin})=>{
        const p=modelQA.plane,t=p.finish.tracking,times=[]
        if(spin)document.getElementById('rotate').click()
        for(let i=0;i<=n;++i){
          const raf=await new Promise(requestAnimationFrame)
          const now=performance.now()
          if(!spin)pathStep(.24*Math.sin(i/23),.055*Math.sin(i/40))
          times.push({raf,now,cpu:performance.now()-now,tracked:t.active,scale:t.active?t.scale:1})
        }
        if(spin){
          if(!p.rotor.running||!p.rotor.spin.LP)throw Error('Stationary shafts')
          document.getElementById('rotate').click()
        }
        return times
      },{n:+FRAMES,spin})
      const gaps=samples.slice(1).map(({raf},i)=>raf-samples[i].raf)
      const stats=values=>{
        const v=values.slice().sort((a,b)=>a-b),pct=x=>+v[Math.floor(x*(v.length-1))].toFixed(2)
        return {p50:pct(.5),p95:pct(.95),max:pct(1),over20:v.filter(x=>x>20).length,over40:v.filter(x=>x>40).length}
      }
      const summary={id,spin,...meta,fps:Math.round(1000*gaps.length/gaps.reduce((a,b)=>a+b)),gaps:stats(gaps),
        cpu:spin?undefined:stats(samples.map(s=>s.cpu)),tracked:samples.filter(x=>x.tracked).length,
        scale:Math.min(...samples.map(s=>s.scale))}
      console.log(JSON.stringify(summary))
      if(process.env.TRACE)console.log(await frame.evaluate(()=>[__diagnosis.calls.slice(-6),__diagnosis.gaps.slice(-12)]))
      result.push({...summary,samples})
    }
    if(id==='37-01'){
      // Start with a stationary camera and an untouched load detector.
      await run(true)
      await frame.waitForFunction(()=>+modelQA.plane.canvas.dataset.samples===modelQA.plane.finish.count)
      await frame.evaluate(()=>Object.assign(modelQA.plane.rotor.spin,{LP:0,IP:0,HP:0}))
    }
    await run(false)
    if(SHOTS!=='0'){
      const poses=id.startsWith('sit/')?[[id.split('/')[1],.86,-.22]]:paths[id]
      for(const [name,q,dy] of poses){
        const crop=width===1920&&height===1152&&crops[name],profiles=[]
        // Pin the load detector to exercise tracking on a fast test machine too.
        // Leave both temporal samples and the actual projection untouched.
        for(let pass=0;pass<2;pass++){
          const tracked=await frame.evaluate(async({q,dy,pass})=>{
            const f=modelQA.plane.finish,t=f.tracking
            t.step=pass
            for(let i=3;i>=0;--i){
              await new Promise(requestAnimationFrame)
              t.late=8
              t.time=performance.now()-17
              pathStep(q-i*.002+pass*.000001,dy)
              f.cancel()
            }
            return t.active
          },{q,dy,pass})
          assert.equal(!!tracked,JSON.parse(TUNE).tracking!==false)
          if(crop)profiles.push(await frame.evaluate(lines,crop))
          if(SHOTS==='1')await shot(name+(pass?'-alt':''))
        }
        await frame.evaluate(()=>modelQA.plane.finish.settle(modelQA.plane))
        await frame.waitForFunction(()=>+modelQA.plane.canvas.dataset.samples===modelQA.plane.finish.count)
        if(SHOTS==='1')await shot(name+'-rest')
        if(crop){
          const still=await frame.evaluate(lines,crop)
          const rms=Math.max(...profiles.map(profile=>stripeError(profile,still)))
          console.log(name,'banding RMS',rms.toFixed(3))
          assert(rms<2,'Stripes on '+name)
        }
      }
    }
  }
  await fs.writeFile(path.join(out,'frames.json'),JSON.stringify(result))
})
