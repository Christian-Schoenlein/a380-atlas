// Regress the 04:54 walk-through at row 22. The four mounting pins fix the
// camera. Measure the rendered navy finish in metres, independent of DPR,
// lens shift and aspect ratio. Run against a TEST=1 build.
import assert from 'node:assert/strict'
import {test,home,out} from './qa.mjs'
import {device} from '../qa-gpu.mjs'
import path from 'node:path'

await test(async({page})=>{
  await page.goto(home+'#walk/u45.01,-.97,2.758/25-01')
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA)
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  await frame.waitForFunction(()=>modelQA.plane?.canvas.dataset.stream==='complete',null,{timeout:35000})
  await device(frame,'aircraft')
  await frame.evaluate(()=>{
    const plane=modelQA.plane
    plane.walkTo([45.015239,-.971857,9.446,2.758355,-.333307])
  })
  await frame.waitForFunction(()=>{
    const s=modelQA.plane,{samples,illumination,stream}=s.canvas.dataset
    return !s.queue&&illumination==='twilight'&&stream==='complete'&&+samples>=s.finish.count
  })
  const image=await page.screenshot({path:path.join(out,'row-22.png')})
  const result=await frame.evaluate(async png=>{
    const im=new Image()
    im.src='data:image/png;base64,'+png
    await im.decode()
    const canvas=document.createElement('canvas'),ctx=canvas.getContext('2d')
    const w=canvas.width=im.width,h=canvas.height=im.height
    ctx.drawImage(im,0,0)
    const pixels=ctx.getImageData(0,0,w,h).data
    const {live:camera,radiance}=modelQA.plane
    const origin=radiance.cabin.u.glossOrigin.value
    if(!origin.w)throw Error('Missing cabin reflections')
    const point=camera.position.clone()
    const luminance=(x,y)=>{
      const i=4*(x+y*w)
      return .2126*pixels[i]+.7152*pixels[i+1]+.0722*pixels[i+2]
    }
    function sample(y,z){
      point.set(42.7205,y,z).project(camera)
      const u=(point.x*.5+.5)*w-.5,v=(.5-point.y*.5)*h-.5
      const x=Math.floor(u),j=Math.floor(v),a=u-x,b=v-j
      return (1-b)*((1-a)*luminance(x,j)+a*luminance(x+1,j))+
        b*((1-a)*luminance(x,j+1)+a*luminance(x+1,j+1))
    }
    const ramp=(a,b,n)=>Array.from({length:n},(_,i)=>a+(b-a)*i/(n-1))
    // Stay on the paint, clear of the raised crane, the four pins and the
    // rolled edges. Sample a 10 mm step across each old nearest-cell seam
    // and subtract the average slope on the 10 mm either side of it.
    const ys=[...ramp(-.536,-.245,86),...ramp(.245,.536,86)]
    const zs=ramp(9.145,9.635,130),residuals=[]
    function crossing(y,z,dy,dz){
      const [a,b,c,d]=[-.015,-.005,.005,.015].map(t=>sample(y+dy*t,z+dz*t))
      residuals.push(Math.abs((c-b)-.5*((b-a)+(d-c))))
    }
    const boundary=(x,base)=>base+(Math.floor((x-base)*origin.w)+.5)/origin.w
    for(const y of [-.5,-.34,.3,.46])for(const z of zs)crossing(boundary(y,origin.y),z,1,0)
    for(const z of [9.29,9.45,9.61])for(const y of ys)crossing(y,boundary(z,origin.z),0,1)
    const levels=ys.flatMap(y=>zs.map(z=>sample(y,z))).sort((a,b)=>a-b)
    residuals.sort((a,b)=>a-b)
    const p=(a,q)=>a[Math.round(q*(a.length-1))]
    return {w,h,crossings:residuals.length,p95:p(residuals,.95),p99:p(residuals,.99),
      contrast:p(levels,.95)-p(levels,.05)}
  },image.toString('base64'))
  console.log(result)
  assert(result.p95<3&&result.p99<4,'Reflection selector boundaries visible on the panel')
  assert(result.contrast>36,'Broad reflected highlights disappeared')
})
