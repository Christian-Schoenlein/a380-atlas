// Run against a TEST=1 build. Probe both jambs on the loaded aircraft,
// including the close side visible when tilting the rear staircase view.
import assert from 'node:assert/strict'
import {test,home} from '../qa.mjs'

await test(async({page,shot})=>{
  await page.goto(home+'#model/01-35')
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA)
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  await frame.waitForFunction(()=>{
    const s=modelQA.plane
    return s?.canvas.dataset.stream==='complete'&&!document.body.hasAttribute('aria-busy')&&s.live
  })
  const probes=await frame.evaluate(async()=>{
    const {T}=roomPriority,{plane:s,A}=modelQA,c=s.live
    s.orbit.target.copy(c.position).addScaledVector(s.gaze(.849,-.166),.001)
    c.lookAt(s.orbit.target)
    await s.refresh()
    s.draw()
    const meshes=name=>s.model.children.filter(o=>o.userData.ids?.some(id=>A.items[id].name==='WC M5C • '+name))
    const panel=meshes('Side panels'),portal=meshes('Portal')
    const ray=new T.Raycaster(),samples=[]
    for(const side of [-1,1])for(const x of [54.513,54.526,54.539])for(const z of [5.36,6.1,6.61,7.02]){
      ray.ray.origin.set(x,side*1.25,z)
      ray.ray.direction.set(0,-side,0)
      const outer=ray.intersectObjects(panel,false)[0]
      const hits=ray.intersectObjects(portal,false)
      const jamb=hits.find(h=>h.object.geometry.attributes.finish.getX(h.face.a)===212)
      samples.push({side,x,z,outer:outer?.point.y,
        clearance:hits[0]?.distance-outer?.distance,inset:jamb?.distance-outer?.distance})
    }
    return samples
  })
  for(const p of probes){
    assert.ok(Math.abs(p.outer-p.side*.49)<.0001,'Side panel moved '+JSON.stringify(p))
    assert.ok(p.clearance>.001,'Coplanar portal '+JSON.stringify(p))
    assert.ok(Math.abs(p.inset-.01)<.0001,'Jamb should finish inside the wall '+JSON.stringify(p))
  }
  await frame.locator('#study').waitFor({state:'hidden'})
  await shot('aft-seam')
  console.log(probes.length,'aft lavatory probes passed')
})
