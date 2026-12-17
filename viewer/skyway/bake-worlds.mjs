// Read Three's physical sky convolution once on the render machine. Each
// texel is a linear half-float. Do not color-map the library of reflections.
import {test,home,out} from './qa.mjs'
import {device} from '../qa-gpu.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'

const {DEST=out}=process.env
await fs.mkdir(DEST,{recursive:true})
await test(async({page})=>{
  await page.addInitScript(()=>{window.LIGHT_TUNE={worlds:false}})
  await page.goto(home+'#model/02-01')
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA)
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  await frame.waitForFunction(()=>document.querySelector('#aircraft')?.dataset.stream==='complete',null,{timeout:30000})
  await device(frame,'aircraft')
  const sources=await frame.evaluate(()=>{
    const backdrops=new Set()
    for(const [id,p] of Object.entries(modelQA.plane.radiance.meta.stages)){
      const floor=p.kind==='airfield'?'airfield':p.kind==='backdrop'?id==='02'?'carbon':'mist':''
      backdrops.add([p.sky,floor].join(':'))
    }
    return [...backdrops].sort()
  })
  for(const name of sources){
    const [sky,floor]=name.split(':')
    const result=await frame.evaluate(async ([sky,floor])=>{
      const s=modelQA.plane,r=s.renderer,g=r.getContext()
      const m=await projectEnvironment(s.radiance.engine,sky,floor)
      const t=m.texture
      const w=m.width,h=m.height
      const data=new Uint16Array(w*h*4)
      const old=r.getRenderTarget()
      try{
        r.setRenderTarget(m)
        g.readPixels(0,0,w,h,g.RGBA,g.HALF_FLOAT,data)
        const err=g.getError()
        if(err)throw Error('Half-float read failed '+err)
        const bytes=new Uint8Array(data.buffer)
        let raw=''
        for(let i=0;i<bytes.length;i+=32768)raw+=String.fromCharCode(...bytes.subarray(i,i+32768))
        return {settings:[w,h,t.type,t.mapping,t.minFilter,t.magFilter,t.flipY,t.generateMipmaps,t.colorSpace],image:btoa(raw)}
      }finally{r.setRenderTarget(old);m.dispose()}
    },[sky,floor])
    const raw=Buffer.from(result.image,'base64')
    assert.equal(raw.length,result.settings[0]*result.settings[1]*8)
    const key=[sky,floor].filter(Boolean).join('-')
    const sha=createHash('sha256').update(raw).digest('hex')
    await fs.writeFile(path.join(DEST,key+'.rgba16'),raw)
    console.log(key,JSON.stringify(result.settings),sha)
  }
})
