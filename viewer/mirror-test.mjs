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
// FOLDER points at an instrumented Flight build (TEST=1). Both editions
// exercise the same room, reflected camera and shader checks below.
if(process.env.FOLDER){
  const {test,home,aircraftFrame}=await import('./skyway/qa.mjs')
  await test(async({page,errors})=>{
    await page.goto(home+'#model/01-25',{waitUntil:'domcontentloaded'})
    await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA)
    const frame=aircraftFrame(page)
    await frame.waitForFunction(()=>modelQA.plane.canvas.dataset.stream==='complete'&&!modelQA.plane.initial)
    await frame.evaluate(()=>{
      const {plane,A}=modelQA
      if(plane.eyeline?.active)plane.eyeline.set(false)
      Object.assign(window,{airframe:plane,catalogue:A,Three:roomPriority.T})
    })
    await verify(frame,errors)
  })
}else{
  const {pageFile,html}=await inspectPage(EXPLORER,'glass')
  const browser=await (WEBKIT?webkit.launch({headless:true}):chromium.launch({channel:'chromium',headless:true,args:gpuFlags}))
  const page=await browser.newPage({offline:true,isMobile:!!MOBILE,hasTouch:!!MOBILE,viewport:MOBILE?{width:390,height:844}:{width:1216,height:828}})
  const issues=[]
  page.on('pageerror',err=>issues.push(err.message))
  page.on('console',m=>{if(m.type()==='error'||/GL_INVALID|too many textures/i.test(m.text()))issues.push(m.text().slice(-800))})
  page.on('requestfailed',q=>issues.push(q.url().slice(0,200)))
  try{
    await fs.writeFile(pageFile,html,{flag:'wx'})
    await page.goto(pathToFileURL(pageFile).href+'#01-25',{waitUntil:'domcontentloaded'})
    await verify(page,issues)
  }finally{await fs.unlink(pageFile);await browser.close()}
}

async function verify(page,issues){
  await fs.mkdir(OUT,{recursive:true})
  const gpu=await device(page,'aircraft')
  const settled=()=>page.waitForFunction(()=>{
    const s=window.airframe,c=s?.canvas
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
      let samples=0,proxies=0
      for(const row of r.info.programs){
        const p=row.program
        let n=0
        for(let i=0;i<g.getProgramParameter(p,g.ACTIVE_UNIFORMS);i++){
          const u=g.getActiveUniform(p,i)
          if(/^(silverLamp|leafOptics)\b/.test(u.name))proxies++
          if([g.SAMPLER_2D,g.SAMPLER_2D_ARRAY,g.SAMPLER_2D_SHADOW,g.SAMPLER_3D,g.SAMPLER_CUBE].includes(u.type))n+=u.size
        }
        samples=Math.max(samples,n)
      }
      const tris=all=>m.local.reduce((n,o)=>n+o.geometry.index.count/3*(all&&o.isInstancedMesh?o.count:1),0)
      const planes=m.surfaces.map(p=>[...p.n,p.n.dot(p.center)].map(x=>Math.round(x*1e4)).join(','))
      // All planes are flat. The virtual eye must be the same distance
      // behind the last active one. Verify the sampler's world-to-atlas
      // coordinates against the physical corner projection at any crop.
      const camera=m.camera,eye=s.live.position
      const surface=m.surfaces.find(p=>eye.clone().addScaledVector(p.n,-2*p.distance).distanceTo(camera.position)<1e-5)
      const slot=m.u.silverPlane.value.findLastIndex(p=>Math.hypot(p.x,p.y,p.z)>.9)
      const tiles=m.u.silverTile.value.slice(0,slot+1).map(p=>p.toArray())
      let error=0
      if(surface&&slot>=0){
        const {Vector4}=window.Three
        const u=m.u.silverX.value[slot],v=m.u.silverY.value[slot]
        const {center,x,width,height}=surface
        for(const a of [-1,1])for(const b of [-1,1]){
          const point=center.clone().addScaledVector(x,a*width*.5)
          point.z+=b*height*.5
          const site=new Vector4(...point,1)
          point.project(camera)
          error=Math.max(error,Math.abs(point.x-2*u.dot(site)+1),Math.abs(point.y-2*v.dot(site)+1))
        }
      }
      return {id:m.room,active:m.active.length,leaves:planes.length,triangles:[tris(false),tris(true)],samples,
         lamps:s.radiance.current.profile.vanities[m.room].length,proxies,
         unique:new Set(planes).size,projection:surface&&slot>=0?error:null,tiles,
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
    assert.equal(result.proxies,0,id+' visible area helper')
    assert.equal(result.unique,result.leaves,id+' split a coplanar reflection')
    assert(result.leaves<=3&&result.triangles[0]>0,id)
    for(const [i,[x,y,w,h]] of result.tiles.entries()){
      assert(x>=0&&y>=0&&w>0&&h>0&&x+w<=1&&y+h<=1,id+' mirror size')
      for(const [u,v,r,t] of result.tiles.slice(i+1)){
        assert(x+w<=u||u+r<=x||y+h<=v||v+t<=y,id+' overlapping mirrors')
      }
    }
    assert(result.projection!==null&&result.projection<1e-4,id+' non-planar reflection')
  }
}
