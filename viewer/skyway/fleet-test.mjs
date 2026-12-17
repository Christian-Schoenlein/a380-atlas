// Compare the wide engineering shots before and after the distance pass.
// Keep the camera, poses and temporal accumulation fixed between visits.
import {test,home,out} from './qa.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
const {ONLY='02-01 03-01 45-01 48-01 50-01 25-21',TUNE='',SCAN,PROFILE,MONO,POSES='0,.5,1'}=process.env
await test(async ({page,shot,requests})=>{
  const queue=ONLY.split(' ')
  await page.addInitScript(settings=>{window.LIGHT_TUNE=settings},JSON.parse(TUNE||'{}'))
  const start=Date.now()
  await page.goto(home+'#model/'+queue[0])
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA,null,{timeout:35000})
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  const records={},timing=[]
  for(const key of queue){
    if(key!==queue[0])await page.evaluate(k=>flightQA.bookmark.to('model/'+k),key)
    await frame.waitForFunction(k=>{
      const q=window.modelQA
      return q?.current===k&&!document.body.hasAttribute('aria-busy')&&q.mode==='model'&&q.plane.activeShot?.id===k&&q.plane.canvas.dataset.stream==='complete'
    },key,{timeout:59000})
    const meta=await frame.evaluate(()=>{
      const {plane:s,A}=modelQA,c=s.live,state=s.selection(),items=[]
      for(const b of state.selections.values()){
        items.push([b.key,b.items])
      }
      const result={width:state.width,scale:s.canvas.width,eye:c.position.toArray(),items,
        count:s.model.children.length,tris:s.triangles}
      return result
    })
    if(process.env.DRAWLIST){
      const inventory=await frame.evaluate(()=>{
        const {plane,A}=modelQA
        const rows=[]
        for(const [name,model] of [['fixed',plane.model],['moving',plane.horizon]]){
          if(!model)continue
          for(const o of model.children){
            const g=o.geometry,m=o.material,id=o.userData.ids[0]
            const {props:p,path}=A.items[id]
            const type=A.departure.drives[id]?'pod':p?.travel!=null?'leg':p?.shapes?'skin':o.userData.rigid?'block':p?.departure?'rest':'-'
            rows.push({name,id,type,label:A.items[id].name,parent:path[0],parts:o.userData.ids.length,matrix:o.matrix.elements,
              group:m.id,key:m.customProgramCacheKey?.(),map:m.map?.id,cast:o.castShadow,receive:o.receiveShadow,
              gate:p?.gate??null,targets:o.morphTargetInfluences?.length??0,attributes:Object.keys(g.attributes),
              travel:p?.travel,drive:A.departure.drives[id]?.[0],shape:p?.shapes,
              n:g.attributes.position.count,i:g.index.count,inverted:o.matrix.determinant()<0,visible:o.visible,
              render:o.isInstancedMesh||false, alpha:m.transparent,isArray:Array.isArray(m)})
          }
        }
        return rows
      })
      await fs.writeFile(path.join(out,'objects-'+key+'.json'),JSON.stringify(inventory))
    }
    records[key]=meta
    await fs.writeFile(path.join(out,'selection.json'),JSON.stringify(records))
    const bytes=requests.filter(r=>r.name.endsWith('.bin')).reduce((n,r)=>n+r.size,0)
    console.log(key,Math.round(meta.width),meta.scale,meta.count,meta.tris,Math.round(bytes/1000),'KB',Date.now()-start)
    if(SCAN)continue
    if(process.env.UNLIT)await frame.evaluate(()=>{modelQA.plane.sun.castShadow=false})
    for(const pos of (!MONO&&/^(43|45|48|50)-/.test(key)?POSES.split(',').map(Number):[null])){
      const name=key+(pos===null?'':'-'+Math.round(pos*100))
      if(pos!==null)await frame.evaluate(v=>{
        const {plane:s,A}=modelQA
        if(s.assembly)s.assembly.seek(v)
        if(s.workshop)s.workshop.seek(v)
        if(s.travel)s.travel.seek(1+v*(A.travel.frames-1))
        if(s.departure)s.departure.seek(1+v*(A.departure.frames-1))
      },pos)
      await frame.evaluate(async()=>{
        const s=modelQA.plane
        let n=0
        for(let i=0;i<180&&n<6;i++){
          await new Promise(requestAnimationFrame)
          n=+s.canvas.dataset.samples>=s.finish.count?n+1:0
        }
      })
      await shot(name)
      if(!PROFILE)continue
      const info=await frame.evaluate(async()=>{
        const s=modelQA.plane,r=s.renderer,g=r.getContext()
        const paints=[],draw=r.renderBufferDirect
        let p
        r.renderBufferDirect=function(camera,scene,geo,mat,obj){
          const j=camera===s.live?0:1
          p.calls[j]++
          p.tris[j]+=(obj.isInstancedMesh?obj.count:1)*Math.min(geo.drawRange?.count??Infinity,geo.index?.count??geo.attributes.position.count)/3
          return draw.apply(this,arguments)
        }
        try{
          const pixel=new Uint8Array(4)
          for(let i=0;i<7;i++){
            p={calls:[0,0],tris:[0,0]}
            const t=performance.now()
            r.shadowMap.needsUpdate=s.sun.castShadow
            s.draw()
            p.cpu=performance.now()-t
            s.finish.cancel()
            g.readPixels(0,0,1,1,g.RGBA,g.UNSIGNED_BYTE,pixel)
            p.ms=performance.now()-t
            paints.push(p)
          }
        }finally{r.renderBufferDirect=draw}
        return paints
      })
      console.log('  ',name,info.slice(2).sort((a,b)=>a.ms-b.ms)[2])
      timing.push({name,info})
      await fs.writeFile(path.join(out,'timing.json'),JSON.stringify(timing))
    }
  }
})
