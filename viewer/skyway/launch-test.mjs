// Sweep the entire range of the opening camera, including both extremes of
// the pointer parallax and the first half-second of the camera move.
import {test,home,out} from './qa.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
const {DENSE,FINAL}=process.env
await test(async({page})=>{
  await page.goto(home+'rushes.html?partition')
  await page.waitForFunction(()=>window.markers,null,{timeout:15000})
  const result=await page.evaluate(async({dense,last})=>{
    const {stage}=window
    const g=stage.renderer.getContext(),w=g.drawingBufferWidth,h=g.drawingBufferHeight
    const sizes=[w,h]
    const positions=[[0,0,0,0],[.5,.51,0,0],[50,0,1,-1],[8.9,.2,-1,1],[9.67,0,-1,-1],[16.4,.51,1,1]]
    const n=+dense||0
    for(let i=0;i<n;i++)positions.push([i*9.739,i%2?.51:0,i&2?1:-1,i&4?1:-1])
    const buffer=new Uint8Array(4*w*h)
    const images=[],scores=[]
    let tris=0,calls=0
    for(const [age,t,x,y] of positions){
      const info=stage.draw(stage.direct(t,age,x,y),age)
      tris=info.triangles;calls=info.calls
      g.readPixels(0,0,w,h,g.RGBA,g.UNSIGNED_BYTE,buffer)
      // A stable portable, lossless hash of the actual display pixels.
      images.push(Array.from(new Uint32Array(await crypto.subtle.digest('SHA-256',buffer))))
    }
    const original=[]
    if(last)for(const p of ['bank','far'])await stage.prepare(p)
    for(let i=0;i<6;i++){
      const [age,t,x,y]=positions[i]
      stage.draw(stage.direct(t,age,x,y),age)
      g.readPixels(0,0,w,h,g.RGBA,g.UNSIGNED_BYTE,buffer)
      original.push(buffer.slice())
      const canvas=document.createElement('canvas'),ctx=canvas.getContext('2d')
      canvas.width=w;canvas.height=h
      const im=ctx.createImageData(w,h)
      for(let j=0;j<h;j++)im.data.set(buffer.subarray(j*4*w,(j+1)*4*w),(h-1-j)*w*4)
      ctx.putImageData(im,0,0)
      scores.push(canvas.toDataURL('image/png').split(',')[1])
    }
    const compare=[]
    for(const phase of last?[]:['bank','far']){
      await stage.prepare(phase)
      let total=0,bad=0,max=0,local=0
      for(let i=0;i<6;i++){
        const [age,t,x,y]=positions[i]
        stage.draw(stage.direct(t,age,x,y),age)
        g.readPixels(0,0,w,h,g.RGBA,g.UNSIGNED_BYTE,buffer)
        const b=original[i],bins=new Map()
        for(let k=0;k<buffer.length;k+=4){
          const d=Math.max(Math.abs(buffer[k]-b[k]),Math.abs(buffer[k+1]-b[k+1]),Math.abs(buffer[k+2]-b[k+2]))
          if(!d)continue
          total+=d
          if(d>max)max=d
          if(d>=32){
            ++bad
            const bucket=Math.floor(k/4/w/8)*10000+Math.floor((k/4%w)/8)
            const c=1+(bins.get(bucket)||0)
            bins.set(bucket,c)
            local=Math.max(local,c)
          }
        }
      }
      compare.push({phase,mean:total/(w*h*6),bad,max,local})
    }
    return {sizes,tris,calls,images,scores,compare}
  },{dense:DENSE,last:FINAL})
  for(const [i,image] of result.scores.entries())await fs.writeFile(path.join(out,'drift-'+i+'.png'),Buffer.from(image,'base64'))
  delete result.scores
  await fs.writeFile(path.join(out,'launch.json'),JSON.stringify(result))
  console.log(result.sizes,result.tris,result.calls,result.compare)
})
