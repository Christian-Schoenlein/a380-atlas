// Compare every position on the rail against the original atlas at the
// same pose. The two draws share lighting, GL state and material textures.
import {test,home,out} from './qa.mjs'
import {device} from '../qa-gpu.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
import assert from 'node:assert/strict'
const {START=0,END=2300,STEP=12,OFFSET=.39,ANGLES=1,SEED=0,PROFILE,LIST,SOLVE}=process.env
await test(async({page})=>{
  const log=path.join(out,'compare.jsonl')
  await fs.writeFile(log,'')
  await page.addInitScript(()=>window.LIGHT_TUNE={ahead:false,tracking:false,progressive:false})
  await page.goto(home+'#walk/'+START)
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA?.walker)
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  await frame.waitForFunction(()=>modelQA.plane.canvas.dataset.stream==='complete',null,{timeout:45000})
  await device(frame,'aircraft')
  await frame.waitForFunction(()=>window.aisleSurvey?.length&&modelQA.plane.course?.trimmed,null,{timeout:15000})
  await frame.evaluate(async()=>{
    const s=modelQA.plane
    const rail=s.course.index
    s.request=()=>{}
    s.finish.cancel();s.finish.settle=()=>{}
    const gl=s.renderer.getContext(),w=gl.drawingBufferWidth,h=gl.drawingBufferHeight
    const draw=s.draw.bind(s)
    s.draw=()=>{}
    s.source.trim=()=>{}
    const wait=()=>Promise.all([...s.source.textures.values()].map(m=>m.userData.settled))
    const image=src=>{
      const c=document.createElement('canvas')
      c.width=w;c.height=h
      const x=c.getContext('2d')
      const d=x.createImageData(w,h)
      for(let j=0;j<h;j++)d.data.set(src.subarray(j*4*w,(j+1)*4*w),(h-j-1)*4*w)
      x.putImageData(d,0,0)
      return c.toDataURL('image/png').split(',')[1]
    }
    const plot=(state,k)=>{
      const [x,y,z,a,p]=s.walk.pose
      const yaw=k?a+Math.PI*(.25+1.2360679775*k):a
      const pitch=k?Math.sin(k*1.6131)*.86:p
      s.walk.pose[3]=yaw
      s.walk.pose[4]=pitch
      s.walkTo(s.walk.pose)
      s.live.updateMatrixWorld()
      draw()
      s.walk.pose[3]=a
      s.walk.pose[4]=p
      gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,state)
    }
    const outputs=[]
    window.matchRoute=async(t,n,seed,images,solve)=>{
      s.walk.seek(t)
      s.lastWalk.fromArray(s.walk.pose)
      s.walkTo(s.walk.pose)
      const apply=async (compressed,plan=rail)=>{
        s.walkTo(s.walk.pose)
        s.live.updateMatrixWorld()
        s.course.index=compressed?plan:null
        await s.refresh()
        if(!!s.course.trimmed!==compressed)throw Error('Incorrect selection at '+t)
        await s.radiance.state.walkLight
        await wait()
      }
      await apply(false)
      const keys=solve?[...new Set([...s.selection().selections.values()].map(q=>q.key).filter(k=>rail.table[k]||rail.skip.has(k)))]:[]
      const frames=[0]
      for(let i=1;i<n;i++)frames.push(seed+Math.floor(t)*n+i)
      for(let i=0;i<n;i++)plot(outputs[i]??=new Uint8Array(w*h*4),frames[i])
      await apply(true)
      const comparisons=[]
      const b=outputs[n]??=new Uint8Array(w*h*4)
      for(let i=0;i<n;i++){
        const a=outputs[i]
        plot(b,frames[i])
        let delta=0,peak=0,bad=0,x0=w,y0=h,x1=0,y1=0
        for(let j=0;j<b.length;j+=4){
          const d=Math.max(Math.abs(a[j]-b[j]),Math.abs(a[j+1]-b[j+1]),Math.abs(a[j+2]-b[j+2]))
          if(!d)continue
          delta+=d
          peak=Math.max(peak,d)
          if(d>10){
            bad++
            const x=j/4%w,y=h-1-Math.floor(j/(4*w))
            x0=Math.min(x,x0);x1=Math.max(x,x1)
            y0=Math.min(y,y0);y1=Math.max(y,y1)
          }
        }
        const row={t,i,peak,bad,delta,angle:frames[i],box:bad?[x0,y0,x1,y1]:[],w,h}
        if(images&&bad>10)row.images=[image(a),image(b)]
        comparisons.push(row)
      }
      if(solve)for(const row of comparisons)if(row.bad>=Number(solve)){
        const a=outputs[row.i]
        const solveSet=async keys=>{
          if(!keys.length)return []
          const table={},skip=new Set()
          for(const k of keys){
            if(rail.skip.has(k))skip.add(k)
            else table[k]=rail.table[k]
          }
          await apply(true,{...rail,table,skip})
          plot(b,row.angle)
          let bad=0
          for(let j=0;j<a.length;j+=4){
            if(Math.abs(a[j]-b[j])>10||Math.abs(a[j+1]-b[j+1])>10||Math.abs(a[j+2]-b[j+2])>10)bad++
          }
          if(bad<Number(solve))return []
          if(keys.length===1)return keys
          const at=Math.floor(keys.length/2)
          return [...await solveSet(keys.slice(0,at)),...await solveSet(keys.slice(at))]
        }
        row.protect=await solveSet(keys)
      }
      if(gl.getError())throw Error('GL error at '+t)
      return comparisons
    }
  })
  let count=0,total=0,max=0,proofs=0
  const checkpoints=LIST?LIST.split(' ').map(Number):Array.from({length:Math.floor((+END-START)/STEP)+1},(_,i)=>Math.min(+END,i*STEP+(+START)+(+OFFSET)))
  for(const time of checkpoints){
    const rows=await frame.evaluate(options=>matchRoute(...options),[time,+ANGLES,+SEED,!!PROFILE&&proofs<20,SOLVE])
    for(const row of rows){
      if(row.images){
        for(const [j,bytes] of row.images.entries())await fs.writeFile(path.join(out,row.t+'-'+row.i+'-'+j+'.png'),Buffer.from(bytes,'base64'))
        delete row.images
        proofs++
      }
      if(row.protect)console.log(row.t,row.i,'protect',row.protect)
      await fs.appendFile(log,JSON.stringify(row)+'\n')
      max=Math.max(max,row.bad)
      total+=row.bad
      if(++count%50===0||count<=2||row.bad>300)console.log(count,row.t,row.i,row.peak,row.bad,row.box)
    }
  }
  console.log(count,'comparisons, pixels > 10 worst',max,'total',total)
  assert.ok(count>0)
})
