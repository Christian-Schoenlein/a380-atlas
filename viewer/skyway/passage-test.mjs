import {test,home,out} from './qa.mjs'
import {cuts,duration,sequence,overlap,studies} from './flight/itinerary.js'
import {strict as assert} from 'node:assert'
import fs from 'node:fs/promises'
import path from 'node:path'

const {FPS=60,FROM=0,TO=duration}=process.env
await test(async({page,device})=>{
  await page.goto(home+'rushes.html')
  await page.waitForFunction(()=>window.markers,null,{timeout:30000})
  await device()
  const markers=await page.evaluate(()=>window.markers)
  for(const key of sequence)assert.ok(markers[key])
  assert.equal(markers.end,duration)
  const check=await page.evaluate(({cuts,overlap,studies})=>{
    const canvas=stage.renderer.domElement
    const down=document.createElement('canvas'),ctx=down.getContext('2d',{willReadFrequently:true})
    down.width=120;down.height=76
    window.sample=(t,age=t+1.91,held=false)=>{
      const {calls,triangles}=stage.draw(stage.direct(t,age),age,{held})
      if(!calls||!triangles)throw Error('Empty frame '+t)
      return readGrey()
    }
    function readGrey(){
      ctx.drawImage(canvas,0,0,120,76)
      const rgba=ctx.getImageData(0,0,120,76).data
      const grey=new Uint8Array(120*76)
      for(let i=0;i<grey.length;i++)grey[i]=(rgba[4*i]*3+rgba[4*i+1]*6+rgba[4*i+2])/10
      return grey
    }
    window.compare=(a,b)=>{
      let sum=0,sq=0,delta=0,changed=0
      for(let i=0;i<a.length;i++){
        sum+=a[i];sq+=a[i]*a[i]
        let d=Math.abs(a[i]-b[i]);delta+=d
        if(d>22)changed++
      }
      const m=sum/a.length
      return {mean:m,std:Math.sqrt(sq/a.length-m*m),delta:delta/a.length,changed:changed/a.length}
    }
    const beats=studies.slice(1).map(k=>cuts[k]).concat(cuts.exit)
    const transitions=beats.flatMap(t=>[t-overlap,t])
    const boundaries=[5.74,9.4,cuts.engine,cuts.core,cuts.pull,cuts.join,cuts.wide,cuts.board,cuts.cockpit,...transitions]
    const test=Object.fromEntries(boundaries.map(t=>{
      const a=sample(t-1e-6,t),b=sample(t,t)
      return [t,compare(a,b).delta]
    }))
    const points=[3.78,5.84,6.41,7.09,7.53,8.24,8.72,9.12,9.72,10.33,10.4,10.49,10.93,11.28,12.407,14.458,16.57,17.955,18.55,19.36,20.72,23.12,
      ...beats.flatMap(t=>[t-.5*overlap,t+1.23])]
    const before=points.map(t=>sample(t))
    let max=0,time
    // Rewind across the shared camera, focus pulls and isolated port wing.
    const order=points.map((_,i)=>i).sort((a,b)=>Math.cos(1.7*a)-Math.cos(1.7*b))
    for(const i of order){
      const delta=compare(before[i],sample(points[i])).delta
      if(delta>max){max=delta;time=points[i]}
    }
    // Freeze while crossing a fast pan. A held frame must match a
    // direct, sharp render. Playback must resume from the identical pose.
    const exposures=[7.04,8.23,9.15,10.4,11.31,13.43,17.74,18.94,20.56,22.07,26.5].map(t=>{
      const age=t+1.91,raw=stage.direct(t,age)
      const live=sample(t,age),held=sample(t,age,true)
      const again=sample(t,age)
      const active=!!raw.shutter
      delete raw.shutter
      stage.draw(raw,age)
      const direct=readGrey()
      return [t,active,compare(live,held).delta,compare(direct,held).delta,compare(live,again).delta]
    })
    return {test,max,time,exposures}
  },{cuts,overlap,studies})
  console.log('Cut boundaries',JSON.stringify(check))
  const frames=[]
  const total=Math.ceil((TO-FROM)*FPS)
  for(let f=0;f<=total;f+=40){
    const records=await page.evaluate(({start,end,from,hz})=>{
      const result=[]
      for(let i=start;i<=end;i++){
        const t=from+i/hz,now=sample(t)
        if(window.prev)result.push({t,...compare(now,window.prev)})
        window.prev=now
      }
      return result
    },{start:f,end:Math.min(f+39,total),from:+FROM,hz:+FPS})
    frames.push(...records)
  }
  await fs.writeFile(path.join(out,'progress.json'),JSON.stringify({check,frames}))
  const top=(key,s=1)=>[...frames].sort((a,b)=>s*(b[key]-a[key])).slice(0,6).map(f=>[+f.t.toFixed(3),+f[key].toFixed(3)])
  console.log('Adjacent changes',JSON.stringify(top('delta')))
  console.log('Lowest contrast',JSON.stringify(top('std',-1)))
  for(const [t,active,difference,held,replay] of check.exposures){
    assert.equal(active,t===17.74||t===20.56)
    assert.ok(active?difference>.01:difference<.01,'Shutter timing at '+t)
    assert.ok(held<.01&&replay<.01,'Held or resumed frame drift at '+t)
  }
  assert.ok(check.max<.4,'Rewinding must restore the same camera and geometry')
  for(const [t,d] of Object.entries(check.test))assert.ok(d<1.6,'Abrupt handoff at '+t)
  assert.ok(frames.every(f=>f.std>6&&f.delta<44),'Frame continuity')
})
