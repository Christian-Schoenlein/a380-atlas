import {chromium,webkit} from 'playwright'
import {inspectPage} from './qa-page.mjs'
import {device,gpuFlags} from './qa-gpu.mjs'
import {pathToFileURL} from 'node:url'
import path from 'node:path'
import fs from 'node:fs/promises'
import assert from 'node:assert/strict'

// Place a free camera at each set of washroom fittings, including the two
// crew rooms. Check the reflected pass and the ordinary view after a move.
const {EXPLORER='build/Light lab',WEBKIT,MOBILE,OUT='qa/photometry/rooms',MATCH='.'}=process.env
const {pageFile,html}=await inspectPage(EXPLORER,'glass')
const browser=await (WEBKIT?webkit.launch({headless:true}):chromium.launch({channel:'chromium',headless:true,args:gpuFlags}))
const page=await browser.newPage({offline:true,isMobile:!!MOBILE,hasTouch:!!MOBILE,viewport:MOBILE?{width:390,height:844}:{width:1216,height:828}})
const issues=[]
page.on('pageerror',err=>issues.push(err.message))
page.on('console',m=>{if(m.type()==='error'||/GL_INVALID|too many textures/i.test(m.text()))issues.push(m.text().slice(-800))})
page.on('requestfailed',q=>issues.push(q.url().slice(0,200)))
try{
  await fs.mkdir(OUT,{recursive:true})
  await fs.writeFile(pageFile,html,{flag:'wx'})
  const gpu=await device(page)
  await page.goto(pathToFileURL(pageFile).href+'#01-25',{waitUntil:'domcontentloaded'})
  const settled=()=>page.waitForFunction(()=>{
    const s=window.airframe,c=document.getElementById('aircraft')
    return s?.finish&&!s.queue&&!s.initial&&+c.dataset.samples===s.finish.count
  },null,{timeout:85000})
  await settled()
  const rooms=await page.evaluate(()=>{
    const T=window.Three,s=window.airframe,mirrors=s.radiance.mirrors
    const entries={}
    for(const [name,box] of mirrors.rooms){
      const target=new T.Vector3(),eye=new T.Vector3()
      if(name==='crew'){target.set(16.465,.134,4.32);eye.set(16.84,.016,4.26)}
      else if(name==='pilot'){target.set(4.642,-.980,7.36);eye.set(5.154,-1.05,7.325)}
      else{
        const vanity=window.catalogue.items.find(item=>item.props?.lavatory===name&&['Vanity','Rose vanity'].includes(item.props.component))
        const first=vanity.props.component==='Rose vanity'
        target.set(.065,-.14,first?1.44:1.324).applyMatrix4(vanity.xf)
        eye.set(-.043,first?-.966:-.684,first?1.544:1.373).applyMatrix4(vanity.xf)
      }
      entries[name]={target:target.toArray(),eye:eye.toArray(),within:box.containsPoint(eye)}
    }
    return entries
  })
  assert.equal(Object.keys(rooms).length,19)
  for(const [id,room] of Object.entries(rooms)){
    if(!id.match(MATCH))continue
    await page.evaluate(async ({target,eye})=>{
      const s=window.airframe
      s.live.position.fromArray(eye)
      s.orbit.target.fromArray(target)
      s.orbit.update()
      clearTimeout(s.hold)
      await s.refresh()
      s.draw()
    },room)
    await settled()
    const result=await page.evaluate(()=>{
      const s=window.airframe,m=s.radiance.mirrors,r=s.renderer,g=r.getContext()
      let samples=0
      for(const row of r.info.programs){
        const p=row.program
        let n=0
        for(let i=0;i<g.getProgramParameter(p,g.ACTIVE_UNIFORMS);i++){
          const u=g.getActiveUniform(p,i)
          if([g.SAMPLER_2D,g.SAMPLER_2D_ARRAY,g.SAMPLER_2D_SHADOW,g.SAMPLER_3D,g.SAMPLER_CUBE].includes(u.type))n+=u.size
        }
        samples=Math.max(samples,n)
      }
      const tris=(base,all)=>m.local?.reduce((n,o)=>{
        const geom=base?o.geometry:m.refined.get(o.geometry)||o.geometry
        return n+geom.index.count/3*(all&&o.isInstancedMesh?o.count:1)
      },0)
      return {id:m.room,active:m.active.length,leaves:m.surfaces?.length,triangles:[tris(true),tris(false),tris(false,true)],samples,
         lamps:m.u.silverLamp.value.filter((v,k)=>k%16===15&&v===1).length,
         error:g.getError(),preview:m.draft,photo:s.canvas.toDataURL('image/jpeg',.965).split(',')[1]}
    })
    await fs.writeFile(path.join(OUT,id+'.jpg'),Buffer.from(result.photo,'base64'))
    delete result.photo
    console.log(id,room.within,result.id,result.active,result.leaves,result.triangles.join('/'),result.samples,result.lamps,result.error)
    room.result=result
    assert(!issues.length,issues.join('\n'))
  }
  await fs.writeFile(path.join(OUT,'rooms.json'),JSON.stringify({gpu,rooms},null,2))
  for(const [id,room] of Object.entries(rooms)){
    if(!id.match(MATCH))continue
    const result=room.result
    assert.equal(result.id,id)
    assert(room.within&&result.active&&result.leaves&&result.lamps&&!result.error&&!result.preview,id)
    assert(result.samples<=gpu.textures)
  }
}finally{await fs.unlink(pageFile);await browser.close()}
