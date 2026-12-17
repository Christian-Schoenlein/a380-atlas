// Isolate shader, geometry, and presentation costs without vsync. Keep the
// native draw size and camera. Synchronize via one actual readback per run.
import {test,home,out} from './qa.mjs'
import {device} from '../qa-gpu.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
const {EYE=1680,ROUTE='walk/'+EYE,TUNE,STEPS=24,CYCLES=3}=process.env
await test(async({page})=>{
  await page.addInitScript(settings=>{window.LIGHT_TUNE={tracking:false,progressive:false,prime:false,...settings}},JSON.parse(TUNE||'{}'))
  await page.goto(home+'#'+ROUTE)
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA?.plane)
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  await frame.waitForFunction(()=>document.querySelector('#aircraft').dataset.stream==='complete',null,{timeout:45000})
  await device(frame,'aircraft')
  await page.waitForTimeout(1000)
  const result=await frame.evaluate(({n,c})=>{
    const {plane:s}=modelQA
    const {T}=roomPriority
    s.request=()=>{}
    s.finish.cancel()
    s.finish.settle=()=>{}
    const r=s.renderer,gl=r.getContext()
    const {drawingBufferWidth:w,drawingBufferHeight:h}=gl
    const original=r.render,buf=new Uint8Array(4)
    let draw
    const read=()=>gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,buf)
    const cheap=new T.MeshBasicMaterial({side:T.DoubleSide})
    const depth=new T.MeshBasicMaterial({side:T.DoubleSide,colorWrite:false})
    s.draw()
    read()
    const results={w,h}
    for(const mode of ['unrestricted','view','plain','composite','bare','front','prez','view']){
      const off=mode==='bare'||mode==='composite'
      LIGHT_TUNE.packAisle=mode!=='unrestricted'
      s.scene.overrideMaterial=mode==='plain'?cheap:null
      r.setOpaqueSort(mode==='front'?((a,b)=>a.groupOrder-b.groupOrder||a.renderOrder-b.renderOrder||a.z-b.z||a.id-b.id):null)
      r.render=function(scene,eye){
        if(mode==='bare'||scene===s.scene&&off)return
        if(scene===s.scene&&mode==='prez'){
          for(const obj of s.model.children){
            if(obj.material?.transparent||obj.material?.alphaTest||Array.isArray(obj.material)){
              obj.userData.show=obj.visible
              obj.visible=false
            }
          }
          scene.overrideMaterial=depth
          original.call(r,scene,eye)
          scene.overrideMaterial=null
          for(const obj of s.model.children)if(obj.userData.show!==undefined)obj.visible=obj.userData.show
          r.autoClear=false
        }
        original.call(r,scene,eye)
        r.autoClear=true
        if(scene===s.scene)draw=[this.info.render.triangles,this.info.render.calls]
      }
      s.draw()
      read()
      const numbers=[]
      for(let j=0;j<c;j++){
        const start=performance.now()
        for(let i=0;i<n;i++)s.draw()
        const before=performance.now()
        read()
        const after=performance.now()
        numbers.push([+((after-start)/n).toFixed(2),+((before-start)/n).toFixed(2)])
      }
      const median=numbers.map(a=>a[0]).sort((a,b)=>a-b)[Math.floor(c/2)]
      if(!results[mode])results[mode]=[]
      results[mode].push({numbers,median,draw})
    }
    return results
  },{n:+STEPS,c:+CYCLES})
  console.log(ROUTE,result.w,result.h)
  for(const [key,sets] of Object.entries(result))if(Array.isArray(sets))console.log(key,sets.map(r=>r.median),sets[0].draw)
  await fs.writeFile(path.join(out,'timing.json'),JSON.stringify(result))
})
