// Query the source scene with screen points taken from a difference image.
import {test,home} from './qa.mjs'
const {ONLY='03-01',TUNE='',POSE,POINTS='864,440 1150,497 707,497'}=process.env
await test(async({page})=>{
  await page.addInitScript(settings=>{window.LIGHT_TUNE=settings},JSON.parse(TUNE||'{}'))
  await page.goto(home+'#model/'+ONLY)
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA,null,{timeout:35000})
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  await frame.waitForFunction(()=>modelQA.plane.canvas.dataset.stream==='complete',null,{timeout:45000})
  if(POSE!=null)await frame.evaluate(v=>{
    const {plane:s,A}=modelQA
    s.assembly?.seek(v)
    s.workshop?.seek(v)
    s.departure?.seek(1+v*(A.departure.frames-1))
    s.draw()
  },+POSE)
  console.log(ONLY)
  for(const pt of POINTS.split(' ')){
    const row=await frame.evaluate(([x,y])=>{
      const {T}=window.roomPriority
      const {plane:s,A}=modelQA,c=s.live
      const r=s.canvas.getBoundingClientRect()
      const ray=new T.Raycaster()
      ray.setFromCamera(new T.Vector2((x-r.x)/r.width*2-1,1-(y-r.y)*2/r.height),c)
      const hits=ray.intersectObjects(s.model.children,false)
      return [...new Set(hits.filter(h=>h.object.visible).map(hit=>{
        const i=hit.object.userData.ids[hit.instanceId||0]
        const item=A.items[i]
        return item.mesh+': '+item.name
      }))].slice(0,5)
    },pt.split(',').map(Number))
    console.log(pt,row.join(' / '))
  }
})
