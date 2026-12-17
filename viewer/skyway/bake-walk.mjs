// An offline survey of the actually occluded parts of the aircraft along the
// walking line. Nothing displayed to a visitor is recorded here: ID bytes
// encode groups of source triangles, never the light, surface or final RGB.
import {setupSurvey} from './bake-id.mjs'
import {test,home,out} from './qa.mjs'
import {device} from '../qa-gpu.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
import {deflateSync} from 'node:zlib'
const {WIDTH=1488,HEIGHT=2016,FRAME=8,TRI=64,START=0,END=2300,STEP=1,MARGIN=3,SHIFT=0,TIME='',SPHERE}=process.env

await test(async({page})=>{
  const settings={orbital:!!SPHERE,stride:+FRAME,batch:+TRI,step:+STEP,offset:+MARGIN,shift:+SHIFT,w:+WIDTH,h:+HEIGHT}
  await page.addInitScript(()=>{window.LIGHT_TUNE={progressive:false,walkView:false,packAisle:false,stroll:false}})
  await page.goto(home+'#walk/'+START+(TIME?'/'+TIME:''))
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA?.walker)
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  await frame.waitForFunction(()=>document.querySelector('#aircraft').dataset.stream==='complete',null,{timeout:45000})
  await device(frame,'aircraft')
  await frame.evaluate(setupSurvey,settings)
  const info=await frame.evaluate(({stride,step,offset,shift,orbital})=>{
    const s=modelQA.plane,{T}=roomPriority
    const base=new T.Vector3(0,0,-1),vec=new T.Vector3(),q=new T.Quaternion(),r=new T.Quaternion()
    const cube=[[1,0,0],[-1,0,0],[0,1,0],[0,-1,0],[0,0,1],[0,0,-1]]
    window.observeWalk=async t=>{
      const walk=s.walk
      const end=Math.min(walk.last,t+stride)
      walk.seek(.5*(t+end)+shift)
      s.walkTo(walk.pose)
      await s.refresh()
      return measureSurface((cam,draw)=>{
        for(let i=Math.max(0,t-offset);i<=Math.min(end+offset,walk.last);i+=step){
          walk.seek(i)
          const [x,y,z,a,p]=walk.pose
          cam.position.set(x,y,z)
          if(orbital){
            r.setFromEuler(new T.Euler(.221*i,.587*i,.421*i))
            for(const d of cube){
              q.setFromUnitVectors(base,vec.fromArray(d))
              cam.quaternion.multiplyQuaternions(r,q)
              draw()
            }
          }else{
            cam.lookAt(cam.position.clone().add(s.gaze(a,p)))
            draw()
          }
        }
      })
    }
    return {scene:s.activeShot.scene,last:s.walk.last}
  },settings)
  console.log('Walk',info,settings)
  const file=path.join(out,'sight.jsonl')
  await fs.writeFile(file,'')
  const bins={},start=performance.now()
  for(let f=+START;f<=Math.min(+END,info.last);f+=settings.stride){
    const groups=await frame.evaluate(t=>observeWalk(t),f)
    const sum=groups.reduce((tot,[,n,g])=>[tot[0]+n,tot[1]+g.length],[0,0])
    bins[f]=groups
    if(f===+START||f%(settings.stride*10)===0)console.log(f,groups.length,sum[0],sum[1],(sum[1]/sum[0]).toFixed(3),Math.round(performance.now()-start))
    await fs.appendFile(file,JSON.stringify([f,groups])+'\n')
  }
  const bytes=deflateSync(JSON.stringify({...settings,...info,bins}),{level:9})
  console.log('Baked bytes',bytes.length)
  await fs.writeFile(path.join(out,'walk.bin'),bytes)
})
