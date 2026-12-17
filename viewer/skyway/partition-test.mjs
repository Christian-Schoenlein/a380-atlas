import {test,home,out} from './qa.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
import assert from 'node:assert/strict'

await test(async({page,shot,width,height,device})=>{
  await page.goto(home+'rushes.html?partition')
  await page.waitForFunction(()=>window.markers,null,{timeout:15000})
  await device()
  const records=[]
  for(const [phase,times] of [
    ['bank',[0,.2,.4,.51]],
    ['decks',[.65,1.1,1.36,1.63,1.805]],
    ['far',[.65,1,1.38,1.7,1.9,2.1,2.5,2.9,3.3,3.7,4.1,4.36,4.7,4.98,5.3,5.52]],
    ['ribs',[3,5.35,5.62,5.84,5.99,6.12]]
  ]){
    async function check(action){
      return await page.evaluate(({action,times,phase})=>{
        const {stage,shot}=window
        if(action==='load')return stage.prepare(phase)
        const gl=stage.renderer.getContext()
        const w=gl.drawingBufferWidth,h=gl.drawingBufferHeight
        if(action==='before')window.reference=[]
        return times.map((t,i)=>{
          const a=new Uint8Array(4*w*h)
          const [draws,triangles]=shot(t)
          if(action==='before')reference.push({a,draws,triangles})
          gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,a)
          if(action==='before')return
          const {a:b,draws:oldDraws,triangles:oldTriangles}=reference[i],cells={}
          let sum=0,changed=0,outliers=0,peak=0,worst=0
          for(let k=0;k<a.length;k+=4){
            const d=Math.max(Math.abs(a[k]-b[k]),Math.abs(a[k+1]-b[k+1]),Math.abs(a[k+2]-b[k+2]))
            if(d>0){
              changed++
              sum+=d;peak=Math.max(peak,d)
              if(d>=40){
                ++outliers
                const key=(Math.floor(k/4/w/8)*10000+Math.floor((k/4%w)/8))
                const v=cells[key]=(cells[key]||0)+1
                worst=Math.max(worst,v)
              }
            }
          }
          return {phase,t,sum,changed,peak,outliers,worst,mae:sum/(w*h),draws,triangles,oldDraws,oldTriangles}
        })
      },{action,times,phase})
    }
    await check('before')
    await check('load')
    const results=await check('after')
    console.log(phase,results.sort((a,b)=>b.sum-a.sum)[0])
    if(phase==='decks'){
      for(const row of results){
        assert.equal(row.changed,0,'Cabin leaked through the closed aircraft')
        assert.equal(row.triangles,row.oldTriangles,'Hidden cabin still draws in cruise')
        assert.equal(row.draws,row.oldDraws,'Hidden deck draw calls')
      }
    }
    records.push(...results)
  }
  await fs.writeFile(path.join(out,'difference.json'),JSON.stringify(records,null,2))
})
