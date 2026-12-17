// Inventory the camera packets at opening and full detail. Only projection,
// position, light rig and geometry selection matter for the packing test.
import {test,home,out} from './qa.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
await test(async({page})=>{
  const all=(await fs.readdir('build/skyway/dawn/eyes')).filter(s=>s.endsWith('.bin')).map(s=>s.slice(0,-4)).sort()
  await page.goto(home+'#model/01-42')
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA)
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  await frame.waitForFunction(()=>modelQA.plane?.canvas.dataset.stream==='complete',null,{timeout:35000})
  const result=await frame.evaluate(keys=>{
    const {plane:s}=modelQA
    s.finish.cancel()
    s.request=()=>{}
    s.refresh=async()=>{}
    const output={}
    const plan=m=>Array.from(m.values(),b=>[b.key,...b.items])
    for(const k of keys){
      window.LIGHT_TUNE={around:true}
      s.setShot(k)
      if(!s.eyeline?.active)throw Error('Missing position '+k)
      const state=s.selection()
      const complete=plan(state.selections)
      roomPriority.roomFirst(s,state,modelQA.A)
      const preview=plan(state.selections)
      window.LIGHT_TUNE.around=false
      const prior=s.selection()
      roomPriority.roomFirst(s,prior,modelQA.A)
      window.LIGHT_TUNE.around='audit'
      output[k]={complete,preview,prior:plan(prior.selections),sphere:plan(s.selection().selections)}
    }
    return output
  },all)
  await fs.writeFile(path.join(out,'list.json'),JSON.stringify(result))
  console.log(all.length,'eyes')
})
