// Compare the initial packet mask to the complete model with identical
// matrices, lighting, texture residency and sampling. The camera can also
// make two short turns before the background download has caught up.
import {test,home,out} from './qa.mjs'
import {device} from '../qa-gpu.mjs'
import {inflateSync} from 'node:zlib'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import path from 'node:path'

const {START=0,COUNT=5000,LIST='',RESUME,ANGLES,SEATS,RASTER,SOLVE}=process.env
await test(async({page,errors})=>{
  const log=path.join(out,'coverage.jsonl')
  if(!RESUME)await fs.writeFile(log,'')
  const done=new Set((await fs.readFile(log,'utf8')).trim().split('\n').filter(Boolean).map(s=>JSON.parse(s).key))
  const rooms=JSON.parse(inflateSync(await fs.readFile('build/skyway/dawn/rooms.bin')))
  const all=Object.keys(rooms.visible).flatMap(k=>{
    if(!k.includes('_'))return SEATS?[]:['model/'+k]
    if(!SEATS)return []
    const [scene,chair]=k.split('_')
    if(chair.startsWith('w'))return []
    const mode=scene==='46'||scene==='47'?'bed/':'sit/'
    const base=mode+chair
    if(scene==='47')return [base+'/24-01',base+'/27-01']
    return [base+({24:'/24-01',27:'/27-01'}[scene]||'')]
  })
  if(SEATS)all.sort((a,b)=>(a.split('/')[2]||'').localeCompare(b.split('/')[2]||''))
  const keys=(LIST?LIST.split(','):all).slice(+START,+START + +COUNT)
  await page.addInitScript(()=>{window.LIGHT_TUNE={progressive:false}})
  await page.goto(home+'#model/02-01')
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA,null,{timeout:24000})
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  await frame.waitForFunction(()=>document.querySelector('#aircraft')?.dataset.stream==='complete',null,{timeout:30000})
  await device(frame,'aircraft')
  let n=0
  for(const key of keys){
    if(done.has(key))continue
    try{
      const rev=await frame.evaluate(()=>modelQA.plane.revision)
      await page.evaluate(k=>flightQA.bookmark.to(k),key)
      await frame.waitForFunction(rev=>{
        const el=document.getElementById('aircraft')
        return modelQA.plane.revision>rev&&!document.body.hasAttribute('aria-busy')&&modelQA.mode==='model'&&el.dataset.stream==='complete'
      },rev,{timeout:22000})
      await frame.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))))
      const stats=await frame.evaluate(async ({turns,raster,solve})=>{
        const plane=modelQA.plane
        const camera=plane.live
        await roomPriority.prepareRoom(plane)
        const state=plane.selection()
        const original=state.selections
        roomPriority.roomFirst(plane,state,modelQA.A)
        const selection=new Set(Array.from(state.selections.values()).flatMap(b=>b.items))
        const dropped=plane.model.children.filter(obj=>obj.userData.ids?.length&&obj.visible&&
          obj.userData.ids.every(id=>!selection.has(id)))
        const s={initial:state.selections.size,all:original.size,omitted:dropped.length,angles:[],
          camera:plane.activeShot.id,seat:plane.seated&&modelQA.A.items[plane.pickInfo.id]?.props?.seat_id,
          bed:!!plane.pickInfo?.lying,ambient:plane.night?'27':plane.clouds?'24':'01'}
        const gl=plane.renderer.getContext(),w=gl.drawingBufferWidth,h=gl.drawingBufferHeight
        const image=()=>{
          plane.draw()
          const buf=new Uint8Array(w*h*4)
          gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,buf)
          return buf
        }
        // Identify the exact primitive batches exposed by a change in
        // physical camera position, even on a lens with a large film shift.
        const additions=new Set()
        const identify=()=>{
          const {T}=roomPriority
          const objects=plane.model.children
          const clip=new T.WebGLRenderTarget(w,h)
          const view=new T.Scene()
          const ids={value:new T.Vector3()}
          const shader=view.overrideMaterial=new T.ShaderMaterial({
            uniforms:{code:ids},side:T.DoubleSide,toneMapped:false,
            vertexShader:`void main(){
              vec4 p=vec4(position,1.);
              #ifdef USE_INSTANCING
                p=instanceMatrix*p;
              #endif
              gl_Position=projectionMatrix*modelViewMatrix*p;
            }`,
            fragmentShader:'uniform vec3 code;void main(){gl_FragColor=vec4(code,1.);}'
          })
          const present=objects.map(obj=>[obj.visible,obj.onBeforeRender])
          for(const [k,obj] of objects.entries()){
            const m=obj.material
            obj.visible=obj.visible&&!Array.isArray(m)&&!m.transparent
            obj.onBeforeRender=()=>{
              ids.value.set((k+1)%256,Math.floor((k+1)/256),0).multiplyScalar(1/255)
              shader.uniformsNeedUpdate=true
            }
          }
          view.children=[plane.model]
          const r=plane.renderer,old=r.getRenderTarget()
          const data=new Uint8Array(w*h*4)
          try{
            r.setRenderTarget(clip)
            r.render(view,camera)
            r.readRenderTargetPixels(clip,0,0,w,h,data)
          }finally{
            r.setRenderTarget(old)
            objects.forEach((obj,i)=>{[obj.visible,obj.onBeforeRender]=present[i]})
            shader.dispose()
            clip.dispose()
          }
          const mask=new Uint8Array(objects.length+1)
          for(let j=0;j<data.length;j+=4)mask[data[j]+256*data[j+1]]=1
          objects.forEach((obj,i)=>{
            if(mask[i+1]&&dropped.includes(obj)&&obj.userData.ids?.length)additions.add(obj.userData.ids[0])
          })
        }
        const originalPose=camera.quaternion.clone()
        const originalEye=camera.position.clone()
        for(const a of turns?[0,.14,-.185]:[0]){
          camera.position.copy(originalEye)
          camera.quaternion.copy(originalPose)
          if(a){
            const turn=camera.up.clone().normalize()
            camera.position.sub(plane.orbit.target).applyAxisAngle(turn,a).add(plane.orbit.target)
            camera.rotateOnWorldAxis(turn,a)
          }
          camera.updateMatrixWorld(true)
          const b=image()
          for(const obj of dropped)obj.visible=false
          const c=image()
          for(const obj of dropped)obj.visible=true
          let total=0,bad=0,peak=0,lx=w,ly=h,rx=0,ry=0
          for(let k=0;k<b.length;k+=4){
            const d=Math.max(Math.abs(c[k]-b[k]),Math.abs(c[k+1]-b[k+1]),Math.abs(c[k+2]-b[k+2]))
            if(d){
              total+=d
              peak=Math.max(peak,d)
              if(d>22){
                bad++
                const x=k/4%w,y=h-1-Math.floor(k/4/w)
                lx=Math.min(lx,x);ly=Math.min(ly,y);rx=Math.max(rx,x);ry=Math.max(ry,y)
              }
            }
          }
          s.angles.push({a,bad,peak,mae:total/(w*h),box:bad?[lx,ly,rx,ry]:[]})
          if(raster&&bad>0)identify()
          // An ID pass ignores alpha and laminate materials, so a hidden
          // fitting can be visible through a texel even when it loses the
          // opaque depth test. Verify against the full light pass as well.
          if(solve&&bad>0){
            const differs=group=>{
              for(const obj of group)obj.visible=false
              const d=image()
              for(const obj of group)obj.visible=true
              for(let i=0;i<d.length;i++)if(Math.abs(b[i]-d[i])>22)return true
              return false
            }
            if(differs([]))throw Error('Non-deterministic visibility pass')
            const include=group=>{
              if(!group.length||!differs(group))return
              if(group.length===1){additions.add(group[0].userData.ids[0]);return}
              const half=Math.floor(group.length/2)
              include(group.slice(0,half))
              include(group.slice(half))
            }
            include(dropped.filter(obj=>!obj.userData.ids.some(id=>additions.has(id))))
          }
        }
        camera.position.copy(originalEye)
        camera.quaternion.copy(originalPose)
        plane.draw()
        s.additions=[...additions]
        return s
      },{turns:!!ANGLES,raster:!!RASTER,solve:!!SOLVE})
      if(errors.length)throw Error(errors.at(-1))
      const [mode,target,source]=key.split('/')
      if(mode==='model')assert.equal(stats.camera,target)
      else{
        assert.equal(stats.seat,target)
        assert.equal(stats.bed,mode==='bed')
        assert.equal(stats.ambient,source?.slice(0,2)||'01')
      }
      const record={key,...stats}
      await fs.appendFile(log,JSON.stringify(record)+'\n')
      if(++n%15===0||n<=5||record.angles[0].bad>90)console.log(key,n,stats.initial,stats.all,stats.angles.map(q=>q.bad))
    }catch(error){
      console.error('Error on camera',key,String(error),await frame.evaluate(()=>[location.hash,modelQA.current,modelQA.mode,document.body.className,document.querySelector('#aircraft')?.dataset]).catch(()=>null))
      await page.screenshot({path:path.join(out,'error.png')}).catch(()=>{})
      throw error
    }
  }
  console.log('Checked',n,'locations')
})
