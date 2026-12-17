import {measure} from './qa-gl.mjs'
import {test,home,out} from './qa.mjs'
import {device} from '../qa-gpu.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'

const {HOLD=415,BASE,COLD,GC,PERIOD=80}=process.env
const keys=process.argv.slice(2)
await test(async({page})=>{
  const cdp=GC&&await page.context().newCDPSession(page)
  await page.addInitScript(measure)
  if(process.env.TUNE)await page.addInitScript(t=>window.LIGHT_TUNE=t,JSON.parse(process.env.TUNE))
  if(BASE)await page.addInitScript(()=>window.LIGHT_TUNE={bitmaps:false})
  const log=[]
  let frame
  for(const key of keys){
    if(COLD||!frame||frame!==page&&frame.isDetached()){
      await page.goto('about:blank')
      await page.goto(home+'#'+key)
      if(/^(home|tour|flight|cutaway|assembly)$/.test(key)){
        frame=page
        await page.waitForFunction(()=>window.flightQA?.player?.act)
      }else{
        await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA)
        frame=page.frames().find(f=>f.url().includes('model.html'))
      }
    }else{
      await page.evaluate(k=>flightQA.bookmark.to(k),key)
      await page.waitForTimeout(+PERIOD)
    }
    if(frame!==page){
      await frame.waitForFunction(()=>modelQA.plane&&!document.body.hasAttribute('aria-busy')&&document.querySelector('#aircraft').dataset.stream==='complete',null,{timeout:35000})
    }else{
      await frame.waitForFunction(k=>flightQA.player.act===k&&flightQA.player.isReady&&
        (k!=='tour'||flightQA.player.loaded.includes('crew')),key)
    }
    await page.waitForTimeout(+HOLD)
    if(GC)await cdp.send('HeapProfiler.collectGarbage')
    const row=await frame.evaluate(()=>({
      gpu:readGL(),
      heap:performance.memory?.usedJSHeapSize,
      geometry:globalThis.modelQA?.plane?.source?.bytes,
      glerr:(globalThis.modelQA?.plane||globalThis.flightQA?.player?.stage)?.renderer.getContext().getError()
    }))
    if(process.env.REPORT&&frame!==page)row.report=await frame.evaluate(()=>{
      const {plane,A}=modelQA
      const tex=plane.source.textures
      const maps=new Map([...tex].map(([key,t])=>[t,{key,w:t.image?.width,h:t.image?.height,model:0,wide:0}]))
      const old=new Map()
      for(const [key,model] of [['model',plane.model],['wide',plane.horizon]]){
        if(!model)continue
        for(const o of model.children){
          const id=o.geometry.id
          let entry=old.get(id)
          if(!entry)old.set(id,entry={model:0,wide:0})
          entry[key]++
          for(const mat of [o.material].flat())if(maps.has(mat.map)){
            const sheet=maps.get(mat.map)
            sheet[key]++
            const uv=o.geometry.attributes.uv?.array
            if(!uv||!sheet.w||sheet.w<1300)continue
            const f=sheet.bound??=[1,1,0,0]
            const used=sheet.mask??=Array(32*32).fill(0)
            for(let j=0;j<uv.length;j+=2){
              const u=uv[j],v=uv[j+1]
              f[0]=Math.min(f[0],u);f[1]=Math.min(f[1],v);f[2]=Math.max(f[2],u);f[3]=Math.max(f[3],v)
            }
            const ids=o.geometry.index.array
            for(let j=0;j<ids.length;j+=3){
              const a=ids[j]*2,b=ids[j+1]*2,c=ids[j+2]*2
              const x0=Math.max(0,Math.floor(Math.min(uv[a],uv[b],uv[c])*32-1)),x1=Math.min(31,Math.ceil(Math.max(uv[a],uv[b],uv[c])*32))
              const y0=Math.max(0,Math.floor(Math.min(uv[a+1],uv[b+1],uv[c+1])*32-1)),y1=Math.min(31,Math.ceil(Math.max(uv[a+1],uv[b+1],uv[c+1])*32))
              for(let y=y0;y<=y1;y++)for(let x=x0;x<=x1;x++)used[y*32+x]=1
            }
          }
        }
      }
      const bytes={both:0,model:0,wide:0,parked:0}
      const usage=[]
      for(const [key,m] of plane.source.parts)for(const {g,weight} of m.parts){
        const used=old.get(g.id)
        const owner=used?.model?(used.wide?'both':'model'):(used?.wide?'wide':'parked')
        bytes[owner]+=weight
        const n=g.morphAttributes.position?.length
        usage.push([key,owner,weight,n?g.attributes.position.count*n:0])
      }
      return {textures:[...maps.values()],bytes,usage,
        geos:plane.renderer.info.memory.geometries, tex:plane.renderer.info.memory.textures}
    })
    if(row.glerr||!row.gpu.length)throw Error(key+' GL '+JSON.stringify(row))
    log.push({key,...row})
    const part=row.gpu.at(-1)
    console.log(key,...[part.live,part.peak,row.heap,row.geometry].map(d=>Math.round(d/1e6)||'-'),Object.entries(part.groups).sort((a,b)=>b[1]-a[1]).slice(0,6).map(([k,b])=>k+'='+Math.round(b/1e6)).join(' '))
    await fs.writeFile(path.join(out,'storage.json'),JSON.stringify(log))
  }
})
