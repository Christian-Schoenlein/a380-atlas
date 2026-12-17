import {gpuFlags} from './qa-gpu.mjs'
// Linear diagnostic passes from the real viewer programs. No screenshots,
// bake inputs or instrumented pages from this test enter the distribution.
import {chromium} from 'playwright'
import {inspectPage} from './qa-page.mjs'
import {pathToFileURL} from 'node:url'
import fs from 'node:fs/promises'
import {inflateRawSync,inflateSync} from 'node:zlib'
import path from 'node:path'
import assert from 'node:assert/strict'
const {WIDTH=594,OUT='build/gpu-check',EXPLORER='build/Light lab',TUNE='',PASSES='colour diffuse spec reflection fixture albedo position normal coverage'}=process.env
const {pageFile,html}=await inspectPage(EXPLORER,'meter')
const out=path.resolve(OUT)
await fs.mkdir(out,{recursive:true})
const browser=await chromium.launch({channel:'chromium',headless:true,args:gpuFlags})
const page=await browser.newPage({offline:true,viewport:{width:1280,height:1000}})
const errors=[]
page.on('pageerror',err=>{errors.push(err.message);console.error(err.message)})
page.on('console',m=>{if(m.type()==='error'||m.text().includes('GL_INVALID')){
  errors.push(m.text());console.error(m.text().slice(-800))}})
page.setDefaultTimeout(75000)
try{
  await fs.writeFile(pageFile,html,{flag:'wx'})
  let destination
  await page.exposeFunction('storePass',async(name,encoded)=>{
    assert(/^[a-zA-Z]+$/.test(name))
    await fs.writeFile(destination+'-'+name+'.f32',inflateRawSync(Buffer.from(encoded,'base64')))
  })
  await page.addInitScript(custom=>{
    window.LIGHT_TUNE={...(custom?JSON.parse(custom):{}),samples:1}
  },TUNE)
  const manifest=await fs.readFile(path.join(EXPLORER,'Atlas/catalogue.js'),'utf8')
  const model=JSON.parse(inflateSync(Buffer.from(JSON.parse(manifest.slice(manifest.indexOf('=')+1)),'base64')))
  for(const key of process.argv.slice(2)){
    const seated=/^(airfield|night|cruise|twilight)-(sit|bed)-(\d+[A-K])$/.exec(key)
    assert(seated||/^\d\d-\d\d$/.test(key))
    let url=key,expected=key,probe=null,title=null
    if(seated){
      const [,hour,kind,id]=seated
      const pose=(kind==='bed'?model.beds.eyes:model.eyes)[id]
      const sky={airfield:'',night:'27-01',cruise:'24-01',twilight:'25-01'}[hour]
      url=kind+'/'+id+(sky?'/'+sky:'')
      expected=sky||(model.eyes[id].deck==='Main'?'06-02':'05-02')
      title=(kind==='bed'?'Bed ':'View from ')+id
      probe={lens:pose.lens,sx:0,sy:0}
    }
    const identity=await page.evaluate(()=>document.getElementById('aircraft')?.dataset.revision??null)
    if(!destination)await page.goto(pathToFileURL(pageFile).href+'#'+url,{waitUntil:'domcontentloaded'})
    else await page.evaluate(id=>{location.hash=id},url)
    destination=path.join(out,key)
    await page.waitForFunction(([k,old,title])=>{
      const c=document.getElementById('aircraft')
      return c&&!c.hidden&&c.dataset.view===k&&c.dataset.revision!==old&&+c.dataset.triangles&&!document.body.hasAttribute('aria-busy')
        &&(!title||document.getElementById('shot').textContent===title)
    },[expected,identity,title])
    await page.waitForTimeout(360)
    const result=await page.evaluate(async ({w,h,passes,probe})=>{
      const T=window.Three,stage=window.airframe,s=probe||stage.activeShot,r=stage.renderer
      const cam=stage.live.clone()
      cam.clearViewOffset()
      const a=w/h
      if(cam.isPerspectiveCamera){
        cam.aspect=a
        cam.fov=2*Math.atan(18/(a*s.lens))*180/Math.PI
      }else{
        cam.right=s.ortho/2;cam.left=-cam.right
        cam.top=cam.right/a;cam.bottom=-cam.top
      }
      cam.zoom=1
      cam.updateProjectionMatrix()
      const e=cam.projectionMatrix.elements
      if(cam.isPerspectiveCamera){e[8]=2*s.sx;e[9]=2*s.sy*a}
      else {e[12]=-2*s.sx;e[13]=-2*s.sy*a}
      cam.projectionMatrixInverse.copy(cam.projectionMatrix).invert()
      const u=window.measureChannel??={value:0}
      const saved=[]
      for(const obj of stage.model.children){
        const mats=Array.isArray(obj.material)?obj.material:[obj.material]
        for(const m of mats){
          if(!m.isMeshPhysicalMaterial||m.userData.meter)continue
          m.userData.meter=true
          const key=m.customProgramCacheKey
          const cook=m.onBeforeCompile
          m.customProgramCacheKey=()=>key.call(m)+'-meter'
          m.onBeforeCompile=(p,r)=>{
            cook.call(m,p,r)
            // Mirror receivers may already wrap the instrumented source material.
            if(p.uniforms.measureChannel===u)return
            p.uniforms.measureChannel=u
            p.fragmentShader='uniform int measureChannel;\nvec3 meterReflection,meterFixture,meterCoverage,meterDome,meterIntegral,meterLocal,meterBase,meterAngular,meterSky;\n'+p.fragmentShader
             .replace('void main() {','void main() {\nmeterReflection=meterFixture=meterCoverage=meterDome=meterIntegral=meterLocal=meterBase=meterAngular=meterSky=vec3(0.);')
             .replace('vec3 totalDiffuse =','meterReflection=reflectedLight.indirectSpecular;meterFixture=reflectedLight.directSpecular;\nvec3 totalDiffuse =')
             .replace('Detail panelSample=readStudy(vSurface,panelFace);','Detail panelSample=readStudy(vSurface,panelFace);meterCoverage=vec3(panelSample.reach,panelSample.escape,panelSample.irradiance.w);')
             .replace('Detail detail=readStudy(vSurface,studyFace);','Detail detail=readStudy(vSurface,studyFace);meterCoverage=vec3(detail.reach,detail.escape,detail.irradiance.w);')
             .replace('vec3 resolved=panelSample.metal.rgb',`
               meterDome=panelSample.irradiance.rgb;
               meterLocal=panelSample.incoming.rgb;
               meterBase=panelSample.metal.rgb;
               meterIntegral=outerLight;
               meterAngular=vec3(panelSample.metal.w,floorPart,specularAccess);
               meterSky=softbox.directSpecular;
               vec3 resolved=panelSample.metal.rgb`)
             .replace('vec3 skyLocal=detail.metal.rgb',`
               meterCoverage.z=detail.metal.w;
               meterIntegral=ambientReflection;
               meterBase=brdf;
               meterLocal=detail.metal.rgb;
               meterAngular=wi;
               #ifdef ENVMAP_TYPE_CUBE_UV
                 meterSky=getIBLRadiance(geometryViewDir,geometryNormal,r);
                 meterDome=envMapRotation*wi;
               #endif
               vec3 skyLocal=detail.metal.rgb`)
             .replace('reflectedLight.indirectSpecular=glossy', 'meterReflection=glossy*f*accessGloss;meterFixture=highlights;\nreflectedLight.indirectSpecular=glossy')
             .replace('totalSpecular*=gainProfile;', 'totalSpecular*=gainProfile;meterReflection*=gainProfile;meterFixture*=gainProfile;')
             .replace('e=mix(e,detailed.rgb','meterCoverage.y=detailed.a;e=mix(e,detailed.rgb')
             .replace('totalDiffuse=mix(totalDiffuse','meterCoverage.x=inside;meterCoverage.z=glossOrigin.w;totalDiffuse=mix(totalDiffuse')
             .replace('#include <opaque_fragment>',`
                if(measureChannel>0){
                  vec3 m=measureChannel==1?outgoingLight:measureChannel==2?totalDiffuse:
                   measureChannel==3?totalSpecular:measureChannel==4?meterReflection:
                   measureChannel==5?meterFixture:measureChannel==6?material.diffuseColor:
                   measureChannel==7?vSurface:measureChannel==8?normalize(vec3(vec4(normal,0.)*viewMatrix)):
                   measureChannel==9?meterCoverage:measureChannel==10?totalEmissiveRadiance:
                   measureChannel==11?material.specularColor:measureChannel==12?vec3(vSubstrate.w,vFinish.r,vFinish.g):
                   measureChannel==13?meterSky:measureChannel==14?meterDome:measureChannel==15?meterIntegral:
                   measureChannel==16?meterLocal:measureChannel==17?meterBase:meterAngular;
                  gl_FragColor=vec4(m,diffuseColor.a);
                  return;
                }
                #include <opaque_fragment>`)
          }
          m.needsUpdate=true
        }
      }
      const target=new T.WebGLRenderTarget(w,h,{type:T.FloatType,depthBuffer:true})
      const b=new Float32Array(w*h*4)
      const names=['','colour','diffuse','spec','reflection','fixture','albedo','position','normal','coverage','emit','F','finish','sky','dome','integral','local','base','angular']
      const data={}
      try{
        for(const layer of passes){
          const id=names.indexOf(layer)
          if(id<1)throw Error('Unknown '+layer)
          // Capture all geometry up to and including the last opaque receiver.
          // Keep the laminate in the combined pass only.
          for(const obj of stage.model.children)if(Array.isArray(obj.material)){
            if(!saved.length||!saved.some(([p])=>p===obj))saved.push([obj,obj.visible])
            obj.visible=id===1&&saved.find(([p])=>p===obj)[1]
          }
          u.value=id
          stage.radiance.onDraw(cam)
          r.setRenderTarget(target)
          r.render(stage.scene,cam)
          r.readRenderTargetPixels(target,0,0,w,h,b)
          data[layer]=[b[4*(w*(h>>1)+(w>>1))],b.length]
          r.setRenderTarget(null)
          await window.storePass(layer,window.packPass(new Uint8Array(b.buffer),{level:1}).toBase64())
        }
      }finally{
        for(const [obj,v] of saved)obj.visible=v
        u.value=0
        target.dispose()
        r.setRenderTarget(null)
      }
      return {data,w,h,ev:stage.radiance.ev,frame:stage.activeShot.id}
    },{probe,w:+WIDTH,h:Math.round(+WIDTH*.575),passes:PASSES.trim().split(/\s+/)})
    assert.equal(result.frame,expected)
    assert.equal(errors.length,0,errors.join('\n').slice(-400))
    await fs.writeFile(destination+'.json',JSON.stringify(result))
    console.log(key,result.ev,Object.keys(result.data).length,'linear passes')
  }
}finally{
  await browser.close()
  await fs.unlink(pageFile)
}
