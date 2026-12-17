// Compare moving and inspection geometry with the same unjittered projection.
// A separate depth-tested ID draw assigns visible differences to part numbers.
import {test,home,out} from './qa.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
const {ONLY='02-01 03-01 45-01 48-01 50-01 25-21',POSES='0,.5,1',BATCH,RAW,PROOF}=process.env
await test(async({page})=>{
  const queue=ONLY.split(' ')
  await page.addInitScript(settings=>{window.LIGHT_TUNE={tracking:false,horizon:true,...settings}},{batches:!!BATCH})
  await page.goto(home+'#model/'+queue[0])
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA,null,{timeout:35000})
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  const results=[]
  for(const key of queue){
    if(key!==queue[0])await page.evaluate(k=>flightQA.bookmark.to('model/'+k),key)
    await frame.waitForFunction(k=>{
      const q=window.modelQA
      return q?.current===k&&!document.body.hasAttribute('aria-busy')&&q.mode==='model'&&q.plane.activeShot?.id===k&&q.plane.canvas.dataset.stream==='complete'
    },key,{timeout:59000})
    const poses=/^(45|48|50)-/.test(key)?POSES.split(',').map(Number):[null]
    for(const pos of poses){
      const label=key+(pos===null?'':'-'+Math.round(pos*1000))
      const report=await frame.evaluate(({pos,raw,proof})=>{
        const {plane:s,A}=modelQA,r=s.renderer,gl=r.getContext()
        const {T}=window.roomPriority
        if(!s.horizon)throw Error('Missing second pass for '+s.activeShot.id)
        if(pos!==null){
          s.assembly?.seek(pos)
          s.workshop?.seek(pos)
          s.departure?.seek(1+pos*(A.departure.frames-1))
        }
        const w=gl.drawingBufferWidth,h=gl.drawingBufferHeight
        const direct=wide=>{
          LIGHT_TUNE.horizon=wide
          r.shadowMap.needsUpdate=s.sun.castShadow
          s.draw()
          s.finish.cancel()
          const buf=new Uint8Array(w*h*4)
          gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,buf)
          return buf
        }
        const a=direct(false),b=direct(true)
        const loss=new Uint8Array(w*h)
        const pick=new T.ShaderMaterial({
          uniforms:{id:{value:new T.Vector3()}},side:T.DoubleSide,
          vertexShader:`
            #include <common>
            #include <morphtarget_pars_vertex>
            void main(){
              #include <morphinstance_vertex>
              #include <begin_vertex>
              #include <morphtarget_vertex>
              #include <project_vertex>
            }`,
          fragmentShader:'uniform vec3 id;void main(){gl_FragColor=vec4(id,1.);}'
        })
        pick.onBeforeRender=(renderer,scene,cam,g,obj)=>{
          const id=(obj.userData.ids?.[0]??-1)+1
          pick.uniforms.id.value.set((id&255)/255,((id>>8)&255)/255,((id>>16)&255)/255)
          pick.uniformsNeedUpdate=true
        }
        const scene=new T.Scene()
        scene.overrideMaterial=pick
        const buffer=new T.WebGLRenderTarget(w,h)
        const ids=group=>{
          const visible=group.visible
          scene.children=[group]
          group.visible=true
          r.setRenderTarget(buffer)
          r.render(scene,s.live)
          const res=new Uint8Array(w*h*4)
          r.readRenderTargetPixels(buffer,0,0,w,h,res)
          r.setRenderTarget(null)
          group.visible=visible
          return res
        }
        const front=ids(s.model),detail=ids(s.horizon)
        pick.dispose()
        buffer.dispose()
        const bag={},table=[]
        let n=0,large=0,total=0
        for(let i=0,k=0;i<loss.length;i++,k+=4){
          const d=Math.max(Math.abs(a[k]-b[k]),Math.abs(a[k+1]-b[k+1]),Math.abs(a[k+2]-b[k+2]))
          total+=d
          if(d>45)large++
          loss[i]=d
        }
        const id=(p,k)=>(p[k]|p[k+1]<<8|p[k+2]<<16)-1
        for(let k=w+1;k<loss.length-w-1;k++){
          const d=loss[k]
          if(d<30)continue
          const v=d*4+2*(loss[k-1]+loss[k+1]+loss[k-w]+loss[k+w])+loss[k+1+w]+loss[k+1-w]+loss[k-1+w]+loss[k-1-w]
          const smooth=v/16
          if(smooth<24&&!raw)continue
          ++n
          const from=id(front,k*4),to=id(detail,k*4)
          const key=from+'>'+to
          if(!bag[key]){
            const mesh=i=>A.items[i]?A.items[i].mesh+' '+A.items[i].name:'-'
            table.push(bag[key]={from:mesh(from),to:from===to?'':mesh(to),count:0,sum:0,peak:0})
          }
          const q=bag[key]
          q.count++
          q.sum+=smooth
          if(smooth>q.peak){q.peak=smooth;q.xy=[k%w,h-1-Math.floor(k/w)]}
        }
        const images=[]
        if(proof){
          const canvas=document.createElement('canvas')
          canvas.width=w;canvas.height=h
          const ctx=canvas.getContext('2d')
          for(const data of [a,b]){
            const im=ctx.createImageData(w,h)
            for(let j=0;j<h;j++)im.data.set(data.subarray(j*4*w,(j+1)*4*w),(h-1-j)*w*4)
            ctx.putImageData(im,0,0)
            images.push(canvas.toDataURL('image/png').split(',')[1])
          }
        }
        return {mean:total/loss.length,bad:n,large,w,h,table:table.sort((a,b)=>b.sum-a.sum),images}
      },{pos,raw:!!RAW,proof:!!PROOF})
      for(const [i,image] of report.images.entries())await fs.writeFile(path.join(out,label+'-'+i+'.png'),Buffer.from(image,'base64'))
      delete report.images
      console.log(label,report.w,report.h,report.bad,report.large,report.mean.toFixed(5),report.table[0]?.from)
      results.push({label,...report})
      await fs.writeFile(path.join(out,'fidelity.json'),JSON.stringify(results))
    }
  }
})
