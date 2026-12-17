// Test the production scene graph with read-only hooks. No runner code,
// local files or model accessors are exposed by the delivered page.
import {chromium,webkit} from 'playwright'
import {inspectPage} from './qa-page.mjs'
import {gpuFlags,device} from './qa-gpu.mjs'
import {pathToFileURL} from 'node:url'
import fs from 'node:fs/promises'
import assert from 'node:assert/strict'
const {EXPLORER='build/Light lab',WEBKIT,MOBILE,OUT='qa/photometry/lighting-regression'}=process.env
const {pageFile,html}=await inspectPage(EXPLORER,'light-regression')
const browser=await (WEBKIT?webkit.launch({headless:true}):chromium.launch({channel:'chromium',headless:true,args:gpuFlags}))
const page=await browser.newPage({offline:true,isMobile:!!MOBILE,hasTouch:!!MOBILE,viewport:MOBILE?{width:390,height:844}:{width:1160,height:840}})
page.setDefaultTimeout(75000)
const issues=[],log={tests:[]}
page.on('pageerror',err=>issues.push(err.message))
page.on('console',m=>{if(m.type()==='error'||m.text().includes('GL_INVALID'))issues.push(m.text().slice(-800))})
page.on('requestfailed',q=>issues.push(q.url().slice(0,200)))
async function load(key){
  if(page.url()==='about:blank')await page.goto(pathToFileURL(pageFile).href+'#'+key,{waitUntil:'domcontentloaded'})
  else await page.evaluate(h=>location.hash=h,key)
  await page.waitForFunction(h=>{
    const a=document.getElementById('aircraft')
    return !a.hidden&&a.dataset.view===h&&+a.dataset.samples>=5&&+a.dataset.triangles>0&&!document.body.hasAttribute('aria-busy')
  },key)
  assert.equal(issues.length,0,issues.join('\n'))
}
try{
  await fs.mkdir(OUT,{recursive:true})
  await fs.writeFile(pageFile,html,{flag:'wx'})
  log.gpu=await device(page)
  await page.addInitScript(()=>{window.LIGHT_TUNE={samples:5,delay:5}})
  const found=new Set()
  for(const key of ['01-43','01-42','01-47','01-21','01-29','01-33','01-36']){
    await load(key)
    const result=await page.evaluate(async()=>{
      const s=window.airframe,items=window.catalogue.items,T=window.Three
      const ray=new T.Raycaster(),vec=new T.Vector3(),p=new T.Vector3(),n=new T.Vector3()
      const batches=s.model.children.filter(o=>o.userData.placards)
      let count=0,rays=0,worst=0
      const ids=new Set()
      for(const mesh of batches){
        const {ids:parts,placards:ends}=mesh.userData
        const g=mesh.geometry,points=g.getAttribute('position')
        const point=i=>new T.Vector3().fromBufferAttribute(points,g.index.getX(i))
        let begin=0
        for(let i=0;i<parts.length;i++){
          const id=parts[i],item=items[id],end=ends[i]
          if(!item.plate||end<=begin)throw Error('Missing placard geometry')
          let area=0,triangle
          for(let j=begin;j<end;j++){
            if(window.pickedPart({object:mesh,faceIndex:j})!==id)throw Error('Misassigned label')
            const t=new T.Triangle(point(3*j),point(3*j+1),point(3*j+2))
            if(t.getArea()>area){area=t.getArea();triangle=t}
            count++
          }
          if(!triangle)throw Error('Zero area label')
          // Aim at the broadest printed triangle. Use the aircraft
          // coordinates of the batch and refine against the individual copy.
          triangle.getMidpoint(p)
          triangle.getNormal(n)
          ray.set(vec.copy(p).addScaledVector(n,.00005),n.negate())
          // Rows outside the current view are culled with a zero layer mask.
          const hits=[]
          mesh.raycast(ray,hits)
          const hit=hits.sort((a,b)=>a.distance-b.distance)[0]
          if(!hit||window.pickedPart(hit)!==id)throw Error('Ray missed '+id+' '+item.name+' got '+(hit?window.pickedPart(hit):'nothing')+' '+p.toArray())
          const exact=await s.refine(id,item.xf.clone(),ray)
          if(!exact||exact.id!==id)throw Error('Lost label '+id)
          worst=Math.max(worst,hit.point.distanceTo(exact.point))
          ids.add(id);rays++;begin=end
        }
        if(begin!==g.index.count/3)throw Error('Unassigned label geometry')
      }
      return {ids:Array.from(ids),count,rays,worst,batches:batches.length}
    })
    for(const i of result.ids)found.add(i)
    delete result.ids
    console.log(key,result)
    // A far proxy can land on the underlying face of a 2 mm raised plate.
    assert(result.rays>0&&result.worst<.0021)
    log.tests.push({key,...result})
  }
  log.placards=found.size
  const missing=await page.evaluate(hit=>window.catalogue.scenes['01'].items.filter(id=>window.catalogue.items[id].plate&&!hit.includes(id)).map(id=>window.catalogue.items[id].name),Array.from(found))
  console.log('Missing',missing.length,missing.slice(0,8))
  assert.equal(missing.length,0)
  for(const key of ['43-08','50-06','44-05','43-04']){
    await load(key)
    const r=await page.evaluate(()=>{
      const s=window.airframe,l=s.radiance.landing,v=s.departure||s.travel
      if(!l.active)return null
      const saved=v.frame,poses=l.frames
      let worst=0,range=0,samples=0
      // Run the two distinct clocks, including their fractional interval.
      const last=s.travel?window.catalogue.travel.frames:window.catalogue.departure.frames
      for(let j=0;j<=2*(last-1);j++){
        v.frame=1+j*.5
        v.moved=true
        v.update()
        l.update()
        const {x,y,z}=l.mix,pos=poses[x]*(1-z)+poses[y]*z
        const u=s.travel?v.frame:1+240*v.gear
        if(!Number.isFinite(pos)||x<0||y!==x+1||y>=poses.length||z<0||z>1)throw Error('Bad travel interval')
        worst=Math.max(worst,Math.abs(pos-u));range=Math.max(range,pos);samples++
      }
      v.seek(saved)
      s.draw()
      const texture=l.uniforms.studyMap.value
      return {samples,worst,range,poses,texture:[texture.image.width,texture.image.height],
        matrices:l.matrices.length,meshes:s.model.children.filter(o=>o.userData.ids.some(id=>window.catalogue.items[id].props?.travel!=null)).length}
    })
    console.log(key,r)
    if(key.startsWith('44'))assert.equal(r,null)
    else assert(r&&r.samples>400&&r.worst<.0001&&Math.abs(r.range-241)<.001&&r.meshes>150)
    log.tests.push({key,...r})
  }
  assert.equal(issues.length,0,issues.join('\n'))
  await fs.writeFile(OUT+'/checks.json',JSON.stringify(log,null,2))
  console.log('PASS',log.placards,'unique placards')
}finally{await fs.unlink(pageFile);await browser.close()}
