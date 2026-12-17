// Census of the full walk. Report the exact source meshes actually needed
// by the camera, before and after the conservative first-draw survey.
import {test,home,out} from './qa.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
const {STRIDE=12,LOCATION='walk/0'}=process.env
await test(async({page})=>{
  await page.goto(home+'#'+LOCATION)
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA)
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  await frame.waitForFunction(()=>modelQA.plane?.canvas.dataset.stream==='complete',null,{timeout:35000})
  const result=await frame.evaluate(stride=>{
    const {plane:s,A}=modelQA
    s.finish.cancel()
    s.request=()=>{}
    s.refresh=async()=>{}
    const walk=s.walk,files={},stops=[]
    for(let i=0;i<walk.last+stride;i+=stride){
      walk.seek(Math.min(walk.last,i))
      const [x,y,z,a,p]=walk.pose
      const cam=s.live
      cam.position.set(x,y,z)
      s.orbit.target.copy(cam.position).addScaledVector(s.gaze(a,p),.001)
      cam.lookAt(s.orbit.target)
      const state=s.selection()
      const map=()=>[...state.selections.values()].map(({key,id,level,items})=>{
        files[key]??=A.meshes[id][level+'f']?.[0]
        return [key,...items]
      })
      const all=map()
      roomPriority.roomFirst(s,state,A)
      const first=map()
      stops.push({i:walk.elapsed,pose:walk.pose.slice(),first,all})
    }
    return {files,stops}
  },+STRIDE)
  const sizes={}
  for(const name of new Set(Object.values(result.files)))if(name)sizes[name]=(await fs.stat('build/skyway/Atlas/stream/'+name+'.bin')).size
  await fs.writeFile(path.join(out,'walk.json'),JSON.stringify({...result,sizes}))
  console.log(Object.keys(result.files).length,'meshes',Object.keys(sizes).length,'files',Object.values(sizes).reduce((a,b)=>a+b,0))
})
