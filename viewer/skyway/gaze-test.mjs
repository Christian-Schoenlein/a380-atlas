// Compare identical GPU-sampled views with the interior draw optimizations
// enabled and disabled. A changed visibility mask can be traced to its
// physical batch. Keep those batches unmasked in the shipping export.
import {test,home,out} from './qa.mjs'
import {device} from '../qa-gpu.mjs'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import path from 'node:path'

const {START=0,COUNT=5000,LIST='',RESUME,ANGLES=9,TUNE,PROFILE,SOLVE,SEED=0,PACKED,BOUNDS}=process.env
await test(async({page})=>{
  const log=path.join(out,'compare.jsonl')
  if(!RESUME)await fs.writeFile(log,'')
  const done=new Set((await fs.readFile(log,'utf8')).split('\n').filter(Boolean).map(s=>JSON.parse(s).key))
  const all=(await fs.readdir('build/skyway/dawn/eyes')).filter(s=>s.endsWith('.bin')).map(s=>s.slice(0,-4)).sort()
  const keys=(LIST?LIST.split(' '):PACKED==='ground'?all.filter(k=>/^(01|19|46)-/.test(k)):all).slice(+START,+START + +COUNT)
  await page.addInitScript(settings=>{window.LIGHT_TUNE={tracking:false,progressive:false,...settings}},{...JSON.parse(TUNE||'{}'),...(PACKED&&!['tiles','floor','ground'].includes(PACKED)?{views:false}:{})})
  await page.goto(home+'#model/02-01')
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA)
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  await frame.waitForFunction(()=>modelQA.plane?.canvas.dataset.stream==='complete',null,{timeout:35000})
  await device(frame,'aircraft')
  await frame.evaluate(()=>{
    const {plane:s}=modelQA
    const {T}=roomPriority
    s.request=()=>{}
    s.finish.cancel()
    s.finish.settle=()=>{}
    const gl=s.renderer.getContext(),w=gl.drawingBufferWidth,h=gl.drawingBufferHeight
    const a=new Uint8Array(w*h*4),b=new Uint8Array(w*h*4)
    function grab(data,cull){
      LIGHT_TUNE.packLook=cull
      LIGHT_TUNE.primeLook=cull&&prime
      s.draw()
      gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,data)
    }
    const original=s.renderer.render,draw={}
    const prime=LIGHT_TUNE.primeLook??true
    s.renderer.render=function(scene){
      const ret=original.apply(this,arguments)
      if(scene===s.scene)draw[LIGHT_TUNE.packLook]=[this.info.render.triangles,this.info.render.calls]
      return ret
    }
    function compare(){
      let total=0,bad=0,peak=0,lx=w,ly=h,rx=0,ry=0
      for(let k=0;k<a.length;k+=4){
        const d=Math.max(Math.abs(a[k]-b[k]),Math.abs(a[k+1]-b[k+1]),Math.abs(a[k+2]-b[k+2]))
        if(d){
          total+=d
          if(d>peak)peak=d
          if(d>10){
            bad++
            const x=k/4%w,y=h-1-Math.floor(k/4/w)
            lx=Math.min(lx,x);ly=Math.min(ly,y);rx=Math.max(rx,x);ry=Math.max(ry,y)
          }
        }
      }
      return {bad,peak,mae:total/(w*h),box:bad?[lx,ly,rx,ry]:[]}
    }
    let copy
    window.compareTurns=({key,angles,proof,solve,seed,reference,packed})=>{
      if(reference){copy=[];if(solve)copy.source=s.model.children.slice()}
      const c=s.live,eye=s.eyeline,orientation=c.quaternion.clone()
      const origin=c.position.clone(),up=c.up.clone(),fov=c.fov,zoom=c.zoom
      const north=new T.Vector3(0,0,1),base=new T.Vector3(-1,0,0)
      const probes=[],keep=new Set()
      let failures=0
      for(let j=0;j<angles;j++){
        c.position.copy(origin)
        c.quaternion.copy(orientation)
        c.up.copy(up)
        c.zoom=zoom
        if(j){
          if(j<5){
            const yaw=Math.PI*(.5*j+.031)+seed*.074
            c.rotateOnWorldAxis(c.up,yaw)
            c.rotateX((j-2.5)*.11)
          }else{
            c.up.copy(north)
            const a=(j-5+seed)*2.39996323
            const pitch=Math.asin(2*(j-4.5)/(angles-5)-1)
            const v=base.clone().applyAxisAngle(new T.Vector3(0,1,0),pitch).applyAxisAngle(north,a)
            c.lookAt(origin.clone().add(v))
            c.zoom=[1,.72,1.52,2.4][j%4]
          }
        }
        c.updateProjectionMatrix()
        c.updateMatrixWorld(true)
        if(reference){
          const masked=packed==='tiles'||packed==='match'
          grab(a,masked)
          copy.push({pixels:a.slice(),calls:draw[masked]})
          continue
        }
        if(packed)a.set(copy[j].pixels)
        else grab(a,false)
        grab(b,true)
        const result={j,...compare(),orig:packed?copy[j].calls:draw.false,fast:draw.true}
        probes.push(result)
        if(proof&&result.bad>=(proof==='all'?1:5)&&failures++<2){
          const proof=document.createElement('canvas')
          proof.width=w;proof.height=h
          const ctx=proof.getContext('2d')
          const pair=[]
          for(const src of [a,b]){
            const im=ctx.createImageData(w,h)
            for(let u=0;u<h;u++)im.data.set(src.subarray(u*4*w,(u+1)*4*w),(h-u-1)*4*w)
            ctx.putImageData(im,0,0)
            pair.push(proof.toDataURL('image/png').split(',')[1])
          }
          result.images=pair
        }
        if(solve&&packed&&result.bad>0){
          const ray=new T.Raycaster()
          let k=0
          while(k<a.length&&!(Math.max(Math.abs(a[k]-b[k]),Math.abs(a[k+1]-b[k+1]),Math.abs(a[k+2]-b[k+2]))===result.peak))k+=4
          ray.setFromCamera(new T.Vector2(((k/4%w+.5)/w)*2-1,((Math.floor(k/4/w)+.5)/h)*2-1),c)
          ray.layers.enableAll()
          const hits=meshes=>ray.intersectObjects(meshes,false).slice(0,7).map(e=>{
            const id=e.object.userData.ids?.[e.instanceId??0]
            const m=modelQA.A.items[id]
            return [id,m?.name,m?.mesh,e.object.geometry.userData.prism,Math.round(e.distance*10000),e.point.toArray()]
          })
          result.intersections=[hits(copy.source),hits(s.model.children)]
          if(packed==='tiles')continue
          const compact=s.model.children
          const mesh=m=>{
            const id=m.userData.ids?.[0]
            if(id===undefined||m.geometry.userData.prism===undefined)return null
            return modelQA.A.items[id].mesh+(m.geometry.userData.prism>=64?'h':'l')
          }
          const complete=copy.source
          const keys=[...new Set(complete.map(mesh).filter(Boolean))]
          const reduced=group=>{
            const compactKeys=new Set(group)
            s.model.children=[...complete.filter(m=>!compactKeys.has(mesh(m))),...compact.filter(m=>compactKeys.has(mesh(m)))]
            s.revision++
            grab(b,true)
            return compare().bad>0
          }
          try{
            if(!reduced([])){
              const bisect=keys=>{
                if(!keys.length||!reduced(keys))return
                if(keys.length===1){keep.add(keys[0]);return}
                const pivot=keys.length>>1
                bisect(keys.slice(0,pivot))
                bisect(keys.slice(pivot))
              }
              bisect(keys.filter(key=>!keep.has(key)))
            }else result.depth=true
          }finally{
            s.model.children=compact
            s.revision++
          }
        }
        if(solve&&!packed&&result.bad>0){
          const data=eye.coverage
          const regular=data.masks
          const ids=[...new Set(s.model.children.flatMap(m=>m.userData.ids||[]))]
          const use=group=>{
            const sel=new Set(group)
            data.masks=new Map([...regular].filter(([key])=>sel.has(key>>7)))
            eye.view=null
            grab(b,true)
            return compare().bad>0
          }
          if(!use([])){
            const visit=group=>{
              if(!group.length||!use(group))return
              if(group.length===1){keep.add(group[0]);return}
              const half=group.length>>1
              visit(group.slice(0,half))
              visit(group.slice(half))
            }
            visit(ids.filter(id=>!keep.has(id)))
          }else result.depth=true
          eye.view=null
          data.masks=regular
        }
      }
      c.up.copy(up)
      c.position.copy(origin)
      c.quaternion.copy(orientation)
      c.fov=fov;c.zoom=zoom;c.updateProjectionMatrix();c.updateMatrixWorld(true)
      if(reference)return
      if(packed)copy=null
      return {key,probes,packed:!!s.eyeline?.compact,keep:[...keep],enabled:!!eye.view||solve,ids:eye.coverage.masks.size}
    }
  })
  let n=0,peak=0,bad=0
  for(const key of keys){
    if(done.has(key))continue
    await page.evaluate(k=>flightQA.bookmark.to('model/'+k),key)
    await frame.waitForFunction(key=>{
      const s=modelQA.plane
      return s.activeShot?.id===key&&s.canvas.dataset.stream==='complete'&&s.eyeline?.coverage
    },key,{timeout:24000})
    const checks={key,angles:+ANGLES,proof:PROFILE,solve:!!SOLVE,seed:+SEED,packed:PACKED,bounds:!!BOUNDS}
    if(PACKED==='ground'){
      checks.span=await frame.evaluate(async p=>{
        const s=modelQA.plane,r=s.radiance,f=r.floor
        if(!f.visible||!s.eyeline?.compact)return null
        await Promise.all([...s.source.textures.values()].map(m=>m.userData.settled))
        const bind=[r.current.id,r.meta.aprons,r.meta.pavement,false]
        const angle=r.current.profile.sun.angle
        const original=await f.userData.load(...bind)
        original(angle)
        for(let i=0;i<2;i++)await new Promise(r=>requestAnimationFrame(r))
        compareTurns({...p,reference:true,packed:'tiles'})
        const [apply,maps]=f.userData.trial()
        const show=await apply(...bind,p.key)
        show(angle)
        window.restoreApron=()=>{
          for(const k of ['skyLight','sunshine','stone','rubber','slabFinish','slabBasis','slabSite'])maps[k].value?.dispose()
          original(angle)
        }
        return [r.current.id,maps.slabFit.value.x,maps.stone.value?.image.width]
      },checks)
      if(!checks.span)continue
    }else if(PACKED==='floor'){
      checks.span=await frame.evaluate(async p=>{
        const s=modelQA.plane
        const ground=s.radiance.floor.children.find(g=>g.renderOrder===-51)
        if(!ground?.visible||!s.radiance.floor.visible)return null
        await Promise.all([...s.source.textures.values()].map(m=>m.userData.settled))
        for(let i=0;i<2;i++)await new Promise(r=>requestAnimationFrame(r))
        compareTurns({...p,reference:true,packed:'tiles'})
        ground.visible=false
        return s.activeShot.id
      },checks)
      if(!checks.span)continue
    }else if(PACKED==='tiles'){
      checks.span=await frame.evaluate(async p=>{
        const s=modelQA.plane,c=s.radiance.cabin
        const info=s.radiance.meta.volumes
        if(!c.current||!s.eyeline?.compact)return null
        await Promise.all([...s.source.textures.values()].map(m=>m.userData.settled))
        await c.set(c.current,info,false,false)
        for(let i=0;i<2;i++)await new Promise(r=>requestAnimationFrame(r))
        compareTurns({...p,reference:true})
        const dimensions=()=>[c.u.cabinGrid.value,c.u.strips.value].map(t=>[t.image.width,t.image.height,t.image.depth])
        const full=dimensions()
        if(c.reflectionEye)throw Error('Unexpected limited reflections in free camera mode')
        c.region='change'
        c.reflecting=null
        await c.set(c.current,info,false,true)
        if(c.region!==p.key)throw Error('Missing local field '+p.key)
        return [full,dimensions(),c.reflectionEye||null]
      },checks)
      if(!checks.span){
        console.log('Unrestricted illumination at',key)
        continue
      }
    }else if(PACKED){
      await frame.evaluate(async p=>{
        const s=modelQA.plane
        if(s.eyeline?.compact)throw Error('Missing reference')
        const wait=async()=>{
          await Promise.all([...s.source.textures.values()].map(m=>m.userData.settled))
          for(let i=0;i<3;i++)await new Promise(r=>requestAnimationFrame(r))
        }
        await wait()
        compareTurns({...p,reference:true})
        const signature=m=>m.userData.ids?.[0]+' '+m.geometry.userData.prism
        const base=p.bounds&&new Map(s.model.children.map(m=>[signature(m),m.geometry.boundingSphere?.clone()]))
        LIGHT_TUNE.views=p.packed!=="control"
        s.initial=true
        await s.refresh()
        if(p.packed!=="control"&&!s.eyeline?.compact)throw Error('Missing compact '+s.activeShot.id)
        if(base)for(const m of s.model.children){
          if(!m.geometry.userData.pretrim)continue
          const box=base.get(signature(m))
          if(!box)continue
          m.geometry.boundingSphere=box
          if(m.isInstancedMesh)m.computeBoundingSphere()
        }
        await wait()
        LIGHT_TUNE.views=false
      },checks)
    }
    const row=await frame.evaluate(p=>compareTurns(p),checks)
    if(PACKED==='ground')await frame.evaluate(()=>restoreApron())
    if(PACKED==='floor')await frame.evaluate(()=>{
      modelQA.plane.radiance.floor.children.find(g=>g.renderOrder===-51).visible=true
    })
    if(checks.span)row.span=checks.span
    for(const result of row.probes){
      if(result.images){
        for(const [j,bytes] of result.images.entries())await fs.writeFile(path.join(out,key+'-'+result.j+'-'+j+'.png'),Buffer.from(bytes,'base64'))
        delete result.images
      }
    }
    assert(row.enabled,key)
    await fs.appendFile(log,JSON.stringify(row)+'\n')
    const worst=Math.max(...row.probes.map(q=>q.bad))
    peak=Math.max(peak,...row.probes.map(q=>q.peak))
    bad+=row.probes.reduce((sum,q)=>sum+q.bad,0)
    if(++n%12===0||n<=4||worst>1)console.log(key,n,'worst',worst,'peak',peak,'kept',row.keep.length,'bad',bad)
  }
  console.log('Checked',n,'locations',n*ANGLES,'angles. Peak',peak,'bad',bad)
})
