// Cover fixed interior viewpoints from all directions. Turn two independent
// cubes about the same eye. A third, coarser guard cube samples nearby rays.
import {setupSurvey} from './bake-id.mjs'
import {test,home,out} from './qa.mjs'
import {device} from '../qa-gpu.mjs'
import {deflateSync,inflateSync} from 'node:zlib'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import path from 'node:path'

const {SIDE=1920,TRI=48,LIST,COUNT,START=0,PROBES=3,RESUME}=process.env
await test(async({page})=>{
  const settings={orbital:true,batch:+TRI,w:+SIDE,h:+SIDE}
  const keys=Object.keys(JSON.parse(inflateSync(await fs.readFile('build/skyway/dawn/rooms.bin'))).visible)
    .filter(k=>!k.includes('_')).sort()
  const shots=(LIST?LIST.split(' '):keys).slice(+START,COUNT?+START + +COUNT:Infinity)
  await page.addInitScript(()=>{window.LIGHT_TUNE={progressive:false,around:'audit',packLook:false,primeLook:false}})
  await page.goto(home+'#model/02-01')
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA)
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  await frame.waitForFunction(()=>document.getElementById('aircraft').dataset.stream==='complete',null,{timeout:32000})
  await device(frame,'aircraft')
  await frame.evaluate(setupSurvey,settings)
  const log=path.join(out,'spheres.jsonl')
  if(!RESUME)await fs.writeFile(log,'')
  const bins=Object.fromEntries((await fs.readFile(log,'utf8')).split('\n').filter(Boolean).map(s=>JSON.parse(s)))
  const start=performance.now()
  for(const key of shots){
    if(bins[key])continue
    await page.evaluate(id=>flightQA.bookmark.to('model/'+id),key)
    await frame.waitForFunction(k=>{
      const s=modelQA.plane
      return s.activeShot?.id===k&&s.canvas.dataset.stream==='complete'
    },key,{timeout:60000})
    const data=await frame.evaluate(({key,probes})=>{
      const {T}=roomPriority
      const {plane:s}=modelQA
      if(!s.eyeline?.active||s.activeShot.id!==key)return null
      const base=s.live.position.clone()
      const groups=measureSurface((cam,draw)=>{
        const v=new T.Vector3(),q=new T.Quaternion(),r=new T.Quaternion()
        const directions=[[1,0,0],[-1,0,0],[0,1,0],[0,-1,0],[0,0,1],[0,0,-1]]
        for(let i=0;i<probes;i++){
          cam.position.copy(base)
          if(i>=2)cam.position.addScaledVector(v.set(.0032,-.0046,.0023),i%2===0?1:-1)
          cam.near=s.live.near
          cam.far=s.live.far
          cam.updateProjectionMatrix()
          r.setFromEuler(new T.Euler(.221*i,.587*i,.421*i))
          for(const d of directions){
            q.setFromUnitVectors(new T.Vector3(0,0,-1),v.fromArray(d))
            cam.quaternion.multiplyQuaternions(r,q)
            draw()
          }
        }
      })
      return {eye:base.toArray(),near:s.live.near,groups}
    },{key,probes:+PROBES})
    if(!data)continue
    const sum=data.groups.reduce((tot,[,n,g])=>[tot[0]+n,tot[1]+g.length],[0,0])
    assert(sum[1]>0,key)
    bins[key]=data
    console.log(Object.keys(bins).length,key,data.groups.length,...sum,(sum[1]/sum[0]).toFixed(3),Math.round(performance.now()-start))
    await fs.appendFile(log,JSON.stringify([key,data])+'\n')
  }
  const bytes=deflateSync(JSON.stringify({...settings,probes:+PROBES,bins}),{level:9})
  console.log('Covered',Object.keys(bins).length,'stations, bytes',bytes.length)
  await fs.writeFile(path.join(out,'eyes.bin'),bytes)
})
