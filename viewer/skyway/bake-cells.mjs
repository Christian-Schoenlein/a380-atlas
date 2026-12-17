// Second, independent test of the light field. Run with the real instance
// lists, clip masks and finished projection. The only output is a set of
// visible xyz cells. Smooth surfaces, labels and panes get separate passes.
import {test,home,out} from './qa.mjs'
import {device} from '../qa-gpu.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'

const {SIDE=1344,SPREAD=0,CONTACT,GROUND,PROBES=2,START=0,COUNT=122,LIST,RESUME}=process.env
await test(async({page})=>{
  const all=(await fs.readdir('build/skyway/dawn/eyes')).filter(s=>s.endsWith('.bin')).map(s=>s.slice(0,-4)).sort()
  const file=path.join(out,'cells.jsonl')
  if(!RESUME)await fs.writeFile(file,'')
  const done=new Set((await fs.readFile(file,'utf8')).split('\n').filter(Boolean).map(s=>JSON.parse(s)[0]))
  const keys=(LIST?LIST.split(' '):GROUND?all.filter(k=>/^(01|19|46)-/.test(k)):all).slice(+START,+START + +COUNT)
  await page.addInitScript(()=>{window.LIGHT_TUNE={tracking:false,progressive:false,tiles:false}})
  await page.goto(home+'#model/02-01')
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA)
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  await frame.waitForFunction(()=>modelQA.plane?.canvas.dataset.stream==='complete',null,{timeout:35000})
  await device(frame,'aircraft')
  await frame.evaluate(({side,spread,contact,ground})=>{
    const {plane:s}=modelQA
    const {T}=roomPriority
    s.request=()=>{}
    s.finish.cancel();s.finish.settle=()=>{}
    s.radiance.mirrors.draw=()=>{}
    const draw=s.draw.bind(s)
    s.draw=()=>{}
    const r=s.renderer,target=new T.WebGLRenderTarget(side,side)
    const scene=new T.Scene()
    scene.background=new T.Color(0)
    const raw=new Uint8Array(side*side*4)
    const words=new Uint32Array(raw.buffer)
    let field
    const grid={value:new T.Vector3()},origin={value:new T.Vector3()}
    const scale={value:new T.Vector3()}
    const mats=new Map()
    // Trace the parked apron through the cabin. The first bucket is
    // concrete outside the glossy region. Each further bin represents
    // a 2×2 block of the original 896×896 measured reflection field.
    const apron=ground&&new T.ShaderMaterial({
      toneMapped:false,
      vertexShader:`
        varying vec2 p;
        void main(){
          p=(modelMatrix*vec4(position,1.)).xy;
          gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
        }`,
      fragmentShader:`
        varying vec2 p;
        void main(){
          vec2 uv=vec2((p.x-36.)/96.,asinh(p.y/9.)/(2.*asinh(48./9.)))+.5;
          ivec2 at=ivec2(uv*448.);
          int code=any(greaterThanEqual(abs(uv-.5),vec2(.5)))?1:2+at.y*448+at.x;
          gl_FragColor=vec4(float(code&255),float((code>>8)&255),float(code>>16),255.)/255.;
        }`
    })
    function color(m){
      const inRoom=!ground&&m.customProgramCacheKey?.().includes('c')
      const mode=(inRoom?'i':'o')+m.side
      if(mats.has(mode))return mats.get(mode)
      const mat=new T.ShaderMaterial({
        side:m.side,toneMapped:false,uniforms:{grid,origin,scale},
        vertexShader:`
          varying vec3 room;
          void main(){
            vec4 p=vec4(position,1.);
            #ifdef USE_INSTANCING
              p=instanceMatrix*p;
            #endif
            room=(modelMatrix*p).xyz;
            gl_Position=projectionMatrix*modelViewMatrix*p;
          }`,
        fragmentShader:`
          varying vec3 room;
          uniform vec3 grid,origin,scale;
          void main(){
            ivec3 cell=ivec3(clamp(floor((room-origin)/scale),vec3(0.),grid-1.));
            int id=1+cell.x+int(grid.x)*(cell.y+int(grid.y)*cell.z);
            gl_FragColor=`+(inRoom?'vec4(float(id&255),float((id>>8)&255),float(id>>16),255.)/255.;':'vec4(0.);')+'}'
      })
      mats.set(mode,mat)
      return mat
    }
    const collect=eye=>{
      r.render(scene,eye)
      r.readRenderTargetPixels(target,0,0,side,side,raw)
      for(let j=0;j<words.length;j++)field[words[j]&16777215]=1
    }
    s.finish.draw=(_,eye)=>{
      const previous=r.getRenderTarget()
      const clear=r.autoClear
      const old=[]
      scene.children=[s.model]
      s.model.updateMatrixWorld(true)
      if(ground){
        const original=s.radiance.floor.children.find(m=>m.renderOrder===-51)
        if(!original||!s.radiance.floor.visible)throw Error('Missing ground')
        const slab=original.clone()
        slab.material=apron
        slab.matrixAutoUpdate=false
        slab.matrix.copy(original.matrixWorld)
        scene.children.push(slab)
      }
      try{
        for(const m of s.model.children){
          if(!m.visible||!m.layers.isEnabled(0))continue
          const a=m.material,glass=Array.isArray(a)||a.alphaTest||a.transparent||!a.depthWrite
          old.push([m,a,glass])
          m.material=color(Array.isArray(a)?a[0]:a)
          m.visible=!glass
        }
        r.setRenderTarget(target)
        r.autoClear=true
        collect(eye)
        if(ground)return 1
        for(const [m,,glass] of old)m.visible=!!glass
        r.autoClear=false
        scene.background=null
        collect(eye)
        scene.background=new T.Color(0)
      }finally{
        for(const [m,a] of old){m.material=a;m.visible=true}
        scene.children=[]
        r.autoClear=clear
        r.setRenderTarget(previous)
      }
      return 1
    }
    window.captureCells=(probes)=>{
      if(!s.eyeline?.active)throw Error('Missing eye')
      r.shadowMap.needsUpdate=false
      // The tangent-plane lookup is local to the six metres around
      // the eye. A finer survey there resolves individual seat edges.
      if(ground){grid.value.set(448*448+1,1,1)}else if(contact){
        grid.value.set(160,186,224)
        scale.value.setScalar(.04)
        origin.value.set(s.live.position.x-3.2,-3.72,2.04)
      }else{
        const {shape,origin:p,step}=s.radiance.meta.reflection[s.activeShot.scene]
        grid.value.fromArray(shape)
        scale.value.setScalar(step)
        origin.value.fromArray(p).addScalar(-step*.5)
      }
      field=new Uint8Array(grid.value.x*grid.value.y*grid.value.z+1)
      const cam=s.live,saved=cam.clone()
      draw()
      cam.clearViewOffset()
      cam.fov=91;cam.aspect=cam.zoom=1
      cam.updateProjectionMatrix()
      const v=new T.Vector3(),q=new T.Quaternion(),tilt=new T.Quaternion()
      const basis=new T.Vector3(0,0,-1)
      for(let i=0;i<probes;i++){
        // A small tetrahedron of alternate eye points catches slivers
        // that are narrower than one pixel in an axial cube face.
        if(spread){
          const signs=[[1,1,1],[1,-1,-1],[-1,1,-1],[-1,-1,1]]
          cam.position.copy(saved.position).addScaledVector(v.fromArray(signs[i%4]),spread)
        }
        tilt.setFromEuler(new T.Euler(.221*i,.587*i,.421*i))
        for(const d of [[1,0,0],[-1,0,0],[0,1,0],[0,-1,0],[0,0,1],[0,0,-1]]){
          q.setFromUnitVectors(basis,v.fromArray(d))
          cam.quaternion.multiplyQuaternions(tilt,q)
          cam.updateMatrixWorld(true)
          draw()
        }
      }
      cam.copy(saved)
      const hits=[]
      for(let i=1;i<field.length;i++)if(field[i])hits.push(i-1)
      return contact?[hits,grid.value.toArray(),origin.value.toArray(),scale.value.x]:hits
    }
  },{side:+SIDE,spread:+SPREAD,contact:!!CONTACT,ground:!!GROUND})
  let count=done.size
  for(const key of keys){
    if(done.has(key))continue
    await page.evaluate(id=>flightQA.bookmark.to('model/'+id),key)
    await frame.waitForFunction(k=>{
      const s=modelQA.plane
      return s.activeShot?.id===k&&s.canvas.dataset.stream==='complete'&&s.eyeline?.coverage
    },key,{timeout:45000})
    const data=await frame.evaluate(n=>captureCells(n),+PROBES)
    if(!GROUND&&!(CONTACT?data[0]:data).length)throw Error('Empty lighting coverage '+key)
    await fs.appendFile(file,JSON.stringify([key,data])+'\n')
    if(++count<4||count%10===0||count===keys.length)console.log(count,key,(CONTACT?data[0]:data).length)
  }
})
