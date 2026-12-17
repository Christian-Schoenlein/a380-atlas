// Compare the finished WebGL pixels with and without the route's guarded
// cluster lists. Uses the real world matrices, camera, shaders and lens.
import {test,home,out} from './qa.mjs'
import {device} from '../qa-gpu.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
import assert from 'node:assert/strict'

const {START=0,END=2300,STEP=3,ORIGIN=.31,UPDATE=14,TUNE,FLIGHT='',PROFILE}=process.env
await test(async({page})=>{
  const log=path.join(out,'compare.jsonl')
  await fs.writeFile(log,'')
  await page.addInitScript(settings=>{window.LIGHT_TUNE={tracking:false,progressive:false,...settings}},JSON.parse(TUNE||'{}'))
  await page.goto(home+'#walk/'+START+(FLIGHT?'/'+FLIGHT:''))
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA?.walker)
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  await frame.waitForFunction(()=>document.querySelector('#aircraft').dataset.stream==='complete',null,{timeout:45000})
  await device(frame,'aircraft')
  await frame.waitForFunction(()=>window.aisleSurvey?.length,null,{timeout:12000})
  await frame.evaluate(()=>{
    const {plane:s}=modelQA
    const {T}=roomPriority
    s.request=()=>{}
    s.finish.cancel()
    s.finish.settle=()=>{}
    const gl=s.renderer.getContext(),w=gl.drawingBufferWidth,h=gl.drawingBufferHeight
    const a=new Uint8Array(w*h*4),b=new Uint8Array(w*h*4)
    function grab(data,cull){
      LIGHT_TUNE.packAisle=cull
      LIGHT_TUNE.prime=cull&&prime
      s.draw()
      const triangles=s.renderer.info.render.triangles
      gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,data)
      return triangles
    }
    const original=s.renderer.render,draw={}
    const prime=LIGHT_TUNE.prime??true
    s.renderer.render=function(scene){
      const ret=original.apply(this,arguments)
      if(scene===s.scene)draw[LIGHT_TUNE.packAisle]=[this.info.render.triangles,this.info.render.calls]
      return ret
    }
    window.compare=async(t,reselect,proof=false)=>{
      s.walk.seek(t)
      s.lastWalk.fromArray(s.walk.pose)
      s.walkTo(s.walk.pose)
      if(reselect)await s.refresh()
      s.live.updateMatrixWorld()
      grab(a,false)
      grab(b,true)
      let total=0,bad=0,peak=0,lx=w,ly=h,rx=0,ry=0
      for(let k=0;k<a.length;k+=4){
        const d=Math.max(Math.abs(a[k]-b[k]),Math.abs(a[k+1]-b[k+1]),Math.abs(a[k+2]-b[k+2]))
        if(d){
          total+=d
          if(d>peak)peak=d
          if(d>10){
            bad++
            const x=k/4%w,y=h-1-Math.floor(k/4/w)
            lx=Math.min(lx,x);ly=Math.min(ly,y);rx=Math.max(rx,x);ry=Math.max(ry,y)
          }
        }
      }
      const result={t,bad,peak,mae:total/(w*h),box:bad?[lx,ly,rx,ry]:[],orig:draw.false,fast:draw.true}
      if(proof&&bad>10){
        const proof=document.createElement('canvas')
        proof.width=w;proof.height=h
        const ctx=proof.getContext('2d')
        result.images=[a,b].map(src=>{
          const im=ctx.createImageData(w,h)
          for(let j=0;j<h;j++)im.data.set(src.subarray(j*4*w,(j+1)*4*w),(h-j-1)*4*w)
          ctx.putImageData(im,0,0)
          return proof.toDataURL('image/png').split(',')[1]
        })
      }
      return result
    }
  })
  let last=-1e6,count=0,worst=0,total=0
  for(let i=+START;i<=+END;i+=+STEP){
    const t=Math.min(+END,i+(+ORIGIN)),update=t-last>=+UPDATE
    const row=await frame.evaluate(([t,update,proof])=>compare(t,update,proof),[t,update,!!PROFILE])
    if(update)last=t
    if(row.images){
      for(const [j,bytes] of row.images.entries())await fs.writeFile(path.join(out,t+'-'+j+'.png'),Buffer.from(bytes,'base64'))
      delete row.images
    }
    await fs.appendFile(log,JSON.stringify(row)+'\n')
    worst=Math.max(worst,row.bad)
    total+=row.bad
    if(++count%50===0||count<=2||row.bad>300)console.log(count,row.t,row.bad,row.mae.toFixed(5),row.orig,row.fast)
  }
  console.log(count,'comparisons, pixels > 10 worst',worst,'mean',total/count)
  assert.ok(count>0)
})
