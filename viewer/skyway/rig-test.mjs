// Inspect the working vertex shader itself, independently of film and shading.
import {test,home,out} from './qa.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
const {TUNE,AT='1',KEY='50-01'}=process.env
await test(async({page})=>{
  await page.addInitScript(settings=>{window.LIGHT_TUNE={tracking:false,horizon:'hold',...settings}},JSON.parse(TUNE||'{}'))
  await page.goto(home+'#model/'+KEY)
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA,null,{timeout:35000})
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  await frame.waitForFunction(k=>{
    const q=window.modelQA
    return q?.current===k&&!document.body.hasAttribute('aria-busy')&&q.mode==='model'&&q.plane.activeShot?.id===k&&q.plane.canvas.dataset.stream==='complete'
  },KEY,{timeout:59000})
  const shots=await frame.evaluate(({pos})=>{
    const {plane:s}=modelQA,r=s.renderer,g=r.getContext()
    const {T}=window.roomPriority
    s.departure.seek(pos)
    s.draw()
    s.finish.cancel()
    const ctl={value:0},done=new Set(),logs=[]
    for(const obj of s.horizon.children){
      if(!obj.geometry.attributes.access||Array.isArray(obj.material))continue
      const m=obj.material
      if(done.has(m))continue
      done.add(m)
      const original=m.onBeforeCompile,name=m.customProgramCacheKey()
      m.customProgramCacheKey=()=>name+'-proof'
      m.onBeforeCompile=(shader,renderer)=>{
        original(shader,renderer)
        shader.uniforms.channel=ctl
        shader.fragmentShader='uniform int channel;\n'+shader.fragmentShader.replace('void main() {',`
        void main() {
          vec3 q=vSurface;
          if(channel==0)gl_FragColor=vec4(normalize(vNormal)*.5+.5,1.);
          if(channel==1)gl_FragColor=vec4(fract(q*5.),1.);
          if(channel==2)gl_FragColor=vec4(vPigment.rgb,1.);
          if(channel==3)gl_FragColor=vec4(vAccess.rg,0.,1.);
          if(channel==4)gl_FragColor=vec4(0.,0.,1.,1.);
          return;
        `)
      }
      m.needsUpdate=true
    }
    const a=window.roomPriority
    const w=g.drawingBufferWidth,h=g.drawingBufferHeight
    const target=new T.WebGLRenderTarget(w,h),b=new Uint8Array(4*w*h)
    const scene=s.scene
    s.horizon.visible=true
    s.model.visible=false
    const captures=[]
    for(const [key,mode] of Object.entries({normal:0,position:1,pigment:2,access:3,flat:4})){
      ctl.value=mode
      for(const m of done)m.uniformsNeedUpdate=true
      r.setRenderTarget(target)
      r.render(scene,s.live)
      r.readRenderTargetPixels(target,0,0,w,h,b)
      r.setRenderTarget(null)
      const c=document.createElement('canvas'),ctx=c.getContext('2d')
      c.width=w;c.height=h
      const im=ctx.createImageData(w,h)
      for(let j=0;j<h;j++)im.data.set(b.subarray(j*4*w,(j+1)*4*w),(h-1-j)*w*4)
      ctx.putImageData(im,0,0)
      captures.push([key,c.toDataURL('image/png').split(',')[1]])
    }
    return captures
  },{pos:Number(AT)})
  for(const [key,b64] of shots)await fs.writeFile(path.join(out,key+'.png'),Buffer.from(b64,'base64'))
})
