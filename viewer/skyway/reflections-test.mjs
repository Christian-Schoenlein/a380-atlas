// Compare every RGBA texel and the uniform addresses of the full probe
// atlas after the upload, including depth, physical fittings and padding.
import {test,home,out} from './qa.mjs'
import {device} from '../qa-gpu.mjs'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import path from 'node:path'

await test(async({page})=>{
  await page.addInitScript(()=>{window.LIGHT_TUNE={tracking:false,progressive:false,shine:false}})
  await page.goto(home+'#model/01-42')
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA)
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  await frame.waitForFunction(()=>modelQA.plane?.canvas.dataset.stream==='complete',null,{timeout:35000})
  await device(frame,'aircraft')
  const keys=await frame.evaluate(()=>{
    const s=modelQA.plane,c=s.radiance.cabin
    s.request=()=>{}
    s.finish.cancel()
    s.finish.settle=()=>{}
    c.surface.set=c.flight.set=()=>Promise.resolve()
    window.readTexture=async(key,worker,fittings)=>{
      LIGHT_TUNE.glossWorker=worker
      LIGHT_TUNE.fittings=fittings
      c.current=c.reflecting=null
      await c.set(key,s.radiance.meta.volumes,false,false)
      const tex=c.u.cabinGloss.value
      if(!!tex.userData.window!==worker)throw Error('Incorrect decoder '+key+' '+worker)
      const {width:w,height:h}=tex.image
      const renderer=s.renderer,gl=renderer.getContext()
      renderer.initTexture(tex)
      const buffer=new Uint8Array(4*w*h)
      const f=gl.createFramebuffer(),previous=gl.getParameter(gl.READ_FRAMEBUFFER_BINDING)
      try{
        gl.bindFramebuffer(gl.READ_FRAMEBUFFER,f)
        const target=renderer.properties.get(tex).__webglTexture
        gl.framebufferTexture2D(gl.READ_FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,target,0)
        if(gl.checkFramebufferStatus(gl.READ_FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)throw Error('No texture')
        gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,buffer)
      }finally{
        gl.bindFramebuffer(gl.READ_FRAMEBUFFER,previous)
        gl.deleteFramebuffer(f)
      }
      const hash=await crypto.subtle.digest('SHA-256',buffer)
      return {dim:[w,h],uniforms:['glossShape','glossOrigin','glossDimensions','closeField'].map(k=>c.u[k].value.toArray()),
        bytes:buffer.length,hash:[...new Uint8Array(hash)].map(v=>v.toString(16).padStart(2,'0')).join('')}
    }
    return Object.keys(s.radiance.meta.reflection)
  })
  const results={}
  let bytes=0
  for(const key of [...keys,keys[0]]){
    const fittings=key!==keys[0]||!(key in results)
    const get=worker=>frame.evaluate(args=>readTexture(...args),[key,worker,fittings])
    const slow=await get(false),fast=await get(true)
    assert.deepEqual(fast,slow,key+' reflection codes')
    bytes+=slow.bytes
    results[fittings?key:'no-fittings']=fast
    console.log(key,fast.dim,fast.hash.slice(0,12))
  }
  console.log(Object.keys(results).length,'fields;',bytes,'bytes checked')
  await fs.writeFile(path.join(out,'hashes.json'),JSON.stringify(results,null,2))
})
