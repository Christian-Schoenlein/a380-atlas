// Static samples along the cabin walk. Record real draw batches and compare
// them with the set of object IDs present in the finished image.
import {test,home,out} from './qa.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
const {EYES='0,260,490,810,1080,1270,1470,1570,1670,1800,1940,2110',TUNE}=process.env
await test(async({page,shot,width,height})=>{
  if(TUNE)await page.addInitScript(settings=>{window.LIGHT_TUNE=settings},JSON.parse(TUNE))
  const times=EYES.split(',').map(Number)
  await page.goto(home+'#walk/'+times[0])
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA?.walker)
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  await frame.waitForFunction(()=>document.querySelector('#aircraft').dataset.stream==='complete',null,{timeout:35000})
  const result={}
  for(const time of times){
    await frame.evaluate(t=>{
      const w=modelQA.walker
      w.model.seek(t)
      w.sync(true)
    },time)
    await frame.waitForFunction(()=>!document.body.hasAttribute('aria-busy')&&modelQA.plane.canvas.dataset.stream==='complete')
    await page.waitForTimeout(380)
    await frame.waitForFunction(()=>+modelQA.plane.canvas.dataset.samples>=7,null,{timeout:1850}).catch(()=>{})
    await shot('walk-'+time)
    const profile=await frame.evaluate(async()=>{
      const {T}=window.roomPriority
      const {plane:s,A}=modelQA
      const cam=s.live,r=s.renderer
      const raw=r.renderBufferDirect
      const draws=[]
      const frustum=new T.Frustum().setFromProjectionMatrix(new T.Matrix4().multiplyMatrices(cam.projectionMatrix,cam.matrixWorldInverse))
      const q=new T.Matrix4(),b=new T.Box3()
      r.renderBufferDirect=function(camera,scene,g,m,obj,group){
        const ids=obj.userData.ids
        if(camera===cam&&ids&&g.index){
          if(!g.boundingBox)g.computeBoundingBox()
          const count=obj.isInstancedMesh?obj.count:1
          const a=A.items[ids[0]]
          let seen=0,close=0,inside=0
          let src=[]
          for(let i=0;i<count;i++){
            if(obj.isInstancedMesh){obj.getMatrixAt(i,q);q.premultiply(obj.matrixWorld)}
            else q.copy(obj.matrixWorld)
            b.copy(g.boundingBox).applyMatrix4(q)
            if(frustum.intersectsBox(b)){
              const d=b.distanceToPoint(cam.position)
              seen++
              if(d<5)close++
              if(d<2.8)inside++
              src.push([ids[i],+d.toFixed(2)])
            }
          }
          draws.push({name:a.name,item:ids[0],cat:a.path[0],units:Math.min(g.index.count,g.drawRange.count)/3,count,seen,close,inside,src})
        }
        return raw.apply(this,arguments)
      }
      try{s.draw()}finally{r.renderBufferDirect=raw}
      return {pose:cam.position.toArray(),raw:draws,totals:['count','seen','close','inside'].map(k=>draws.reduce((sum,d)=>sum+d[k]*d.units,0))}
    })
    result[time]=profile
    console.log(time,profile.raw.length,profile.totals)
  }
  await fs.writeFile(path.join(out,'visibility.json'),JSON.stringify(result))
})
