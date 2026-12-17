// Read the actual world-space positions from the production vertex program
// and compare to the inspection hierarchy's CPU evaluation of each pose.
import {test,home,out} from './qa.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
const {AT='1',KEY='50-01'}=process.env
await test(async({page})=>{
  await page.addInitScript(()=>{window.LIGHT_TUNE={tracking:false,horizon:'hold',retainCPU:true}})
  await page.goto(home+'#model/'+KEY)
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA,null,{timeout:35000})
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  await frame.waitForFunction(k=>{
    const q=window.modelQA
    return q?.current===k&&!document.body.hasAttribute('aria-busy')&&q.mode==='model'&&q.plane.activeShot?.id===k&&q.plane.canvas.dataset.stream==='complete'
  },KEY,{timeout:59000})
  const records=await frame.evaluate(({pos})=>{
    const {plane:s,A}=modelQA,r=s.renderer,g=r.getContext()
    const {T}=window.roomPriority
    s.departure.seek(pos)
    s.draw()
    s.finish.cancel()
    const target=new T.WebGLRenderTarget(1024,512,{type:T.FloatType,depthBuffer:false})
    function read(o){
      const shape=o.geometry,copy=new T.BufferGeometry()
      for(const [name,attr] of Object.entries(shape.attributes))copy.setAttribute(name,attr)
      copy.morphAttributes=shape.morphAttributes
      copy.morphTargetsRelative=shape.morphTargetsRelative
      const m=o.material.clone(),original=o.material.onBeforeCompile,key=o.material.customProgramCacheKey()
      m.customProgramCacheKey=()=>key+'-trace'
      m.onBeforeCompile=(shader,renderer)=>{
        original(shader,renderer)
        shader.vertexShader=shader.vertexShader.replace(/}\s*$/,`
          vec2 centered=(vec2(float(gl_VertexID%1024),float(gl_VertexID/1024))+.5)/vec2(1024.,512.);
          gl_Position=vec4(centered*2.-1.,0.,1.);gl_PointSize=1.;
        }`)
        shader.fragmentShader=shader.fragmentShader.replace('void main() {',`
        void main() {
          gl_FragColor=vec4(vSurface,1.);return;
        `)
      }
      const point=new T.Points(copy,m)
      point.matrix.copy(o.matrix);point.matrixAutoUpdate=false;point.frustumCulled=false
      if(o.morphTargetInfluences)point.morphTargetInfluences=o.morphTargetInfluences
      const scene=new T.Scene()
      scene.add(point)
      const n=shape.attributes.position.count,h=Math.ceil(n/1024)
      const values=new Float32Array(4096*h)
      r.setRenderTarget(target)
      r.render(scene,s.live)
      r.readRenderTargetPixels(target,0,0,1024,h,values)
      r.setRenderTarget(null)
      m.dispose()
      return values
    }
    const items=[],p=new T.Vector3(),a=new T.Vector3()
    for(const entry of s.horizon.airborne.values()){
      if(!entry.store.flex||!entry.mesh.visible)continue
      const b=read(entry.mesh)
      const {geometry,pixels}=entry.store
      let v=0
      for(const [j,id] of entry.store.ids.entries()){
        const ctl=s.model.children.find(o=>o.userData.ids[0]===id&&o.morphTargetInfluences?.length&&o.geometry.attributes.uv==null)
        const stride=entry.store.data.image.width*4
        const n=pixels[stride*j+30]
        if(!ctl||n!==ctl.geometry.attributes.position.count){v+=n;continue}
        let err=0,max=0,error=0,base=0
        const direct=read(ctl)
        let sample=null,sample0=null,idx=0
        for(let l=0;l<n;l++){
          ctl.getVertexPosition(l,p).applyMatrix4(ctl.matrix)
          a.fromArray(b,4*(v+l))
          const current=p.distanceTo(a)
          if(current>max){
            sample=[p.toArray(),a.toArray(),Array.from(direct.slice(4*l,4*l+3)),Array.from(geometry.attributes.position.array.slice(3*(v+l),3*(v+l)+3))]
            max=current;idx=l
          }
          err+=current
          a.fromArray(direct,4*l)
          error+=p.distanceTo(a)
          base=Math.max(base,p.distanceTo(a))
        }
        items.push({id,n,name:A.items[id].name,frame:pos,index:idx,sample,expected:Array.from(ctl.morphTargetInfluences),
          weights:ctl.morphTargetInfluences.map((_,t)=>pixels[j*stride+35+t*4]),
          mean:err/n,original:error/n,max,base})
        v+=n
      }
    }
    target.dispose()
    return items
  },{pos:+AT})
  await fs.writeFile(path.join(out,'positions.json'),JSON.stringify(records))
  if(!records.length||records.some(r=>r.max>.0001||r.base>.0001))throw Error('Departure vertex mismatch')
  console.log('Meshes',records.length,'CPU disagreements',records.filter(o=>o.max>.0001).length,
    'reference disagreements',records.filter(o=>o.base>.0001).length,
    'max',Math.max(...records.map(o=>o.max)),Math.max(...records.map(o=>o.base)))
})
