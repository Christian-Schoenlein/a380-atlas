// Compare the wide departure against the same geometry animated and drawn
// individually. Use the same lighting and an unjittered projection each time.
import {test,home,out} from './qa.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
const {KEY='50-01',START='1',END,STEP='1',EXTRA,TUNE=''}=process.env

await test(async({page})=>{
  await page.addInitScript(settings=>{
    window.LIGHT_TUNE={tracking:false,horizon:'hold',...settings}
  },JSON.parse(TUNE||'{}'))
  await page.goto(home+'#model/'+KEY)
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA,null,{timeout:35000})
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  await frame.waitForFunction(k=>{
    const q=window.modelQA
    return q?.current===k&&!document.body.hasAttribute('aria-busy')&&q.mode==='model'&&q.plane.activeShot?.id===k&&q.plane.canvas.dataset.stream==='complete'
  },KEY,{timeout:59000})
  const total=await frame.evaluate(()=>{
    const {plane:s,A}=modelQA,r=s.renderer,g=r.getContext()
    if(!s.horizon?.airborne?.size)throw new Error('Missing departure batches')
    const w=g.drawingBufferWidth,h=g.drawingBufferHeight
    const a=new Uint8Array(w*h*4),b=new Uint8Array(a.length)
    const capture=(mode,buffer)=>{
      LIGHT_TUNE.horizon=mode
      r.shadowMap.needsUpdate=s.sun.castShadow
      const draw=r.renderBufferDirect
      let calls=0,tris=0
      r.renderBufferDirect=function(camera,scene,geometry,mat,obj){
        calls++
        tris+=(obj.isInstancedMesh?obj.count:1)*Math.min(geometry.drawRange.count,geometry.index?.count??geometry.attributes.position.count)/3
        return draw.apply(this,arguments)
      }
      try{s.draw();s.finish.cancel()}finally{r.renderBufferDirect=draw}
      g.readPixels(0,0,w,h,g.RGBA,g.UNSIGNED_BYTE,buffer)
      return [calls,tris]
    }
    window.compareFrame=at=>{
      s.departure.seek(at)
      const before=capture(false,a)
      const after=capture('hold',b)
      let total=0,large=0,peak=0,atPixel=0,changed=0,sum=0
      for(let j=0;j<a.length;j+=4){
        const diff=Math.max(Math.abs(a[j]-b[j]),Math.abs(a[j+1]-b[j+1]),Math.abs(a[j+2]-b[j+2]))
        if(!diff)continue
        if(peak<diff){peak=diff;atPixel=j/4}
        if(diff>20)large++
        if(diff>5)changed++
        total++
        sum+=diff
      }
      return {at,before,after,mean:sum/(w*h),w,h,large,changed,peak,total,x:atPixel%w,y:h-1-Math.floor(atPixel/w)}
    }
    return A.departure.frames
  })
  const times=[]
  for(let i=+START;i<=+(END||total);i+=+STEP)times.push(i)
  for(const time of (EXTRA||'').split(',').filter(Boolean))times.push(+time)
  const results=[]
  for(let k=0;k<times.length;k+=12){
    const group=await frame.evaluate(list=>list.map(window.compareFrame),times.slice(k,k+12))
    results.push(...group)
    console.log(results.length,group.reduce((a,t)=>a+t.large,0),Math.max(...group.map(q=>q.peak)))
    await fs.writeFile(path.join(out,'compare.json'),JSON.stringify(results))
  }
  const max=name=>Math.max(...results.map(q=>q[name]))
  console.log(results.length,'frames, worst per frame', {large:max('large'),changed:max('changed'),peak:max('peak'),mean:max('mean')})
  if(max('mean')>.01||results.some(r=>r.large>r.w*r.h*.0001))throw Error('Departure appearance changed')
})
