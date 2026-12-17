// Exercise the real WebGL2 material hook, sparse atlas and concurrent loading.
// No external requests or UI. Run after generating the four exterior files.
import {build} from 'esbuild'
import {chromium,webkit} from 'playwright'
import {fileURLToPath,pathToFileURL} from 'node:url'
import fs from 'node:fs/promises'
import path from 'node:path'
import assert from 'node:assert/strict'
const dir=path.dirname(fileURLToPath(import.meta.url)),root=path.dirname(dir)
const qa=path.join(root,'qa/exterior-bounce')
await fs.mkdir(qa,{recursive:true})
const plugin={name:'isolated-bake',setup(b){
  b.onLoad({filter:/\/viewer\/library\.js$/},args=>({loader:'js',contents:`
    const pending=new Map()
    window.aircraftBlock=(key,encoded)=>pending.get(key)(encoded)
    export function block(key){
      const el=document.createElement('script')
      const task=new Promise((yes,no)=>{
        pending.set(key,yes)
        el.onerror=()=>no(new Error('missing '+key))
      })
      el.src='../../build/exterior-bounce/Atlas/'+key+'.js'
      document.head.append(el)
      return task.finally(()=>{el.remove();pending.delete(key)})
    }`}))
}}
const code=`
import * as T from 'three'
import { ExteriorBounce } from './exterior-bounce.js'
const probe=new ExteriorBounce()
const r=new T.WebGLRenderer()
r.setSize(6,1)
const material=new T.ShaderMaterial({
  uniforms:{},
  vertexShader:'void main(){gl_Position=vec4(position.xy,0.,1.);}',
  fragmentShader:\`
    void main(){
      int i=int(floor(gl_FragCoord.x));
      vec3 p=i==0?vec3(16.,0.,10.8):i==1?vec3(16.,0.,2.4):i==2?vec3(30.,-3.57,6.65):i==3?vec3(36.,0.,1.9):i==4?vec3(41.,28.,5.):vec3(0.,135.,10.);
      vec3 n=i==0?vec3(0,0,1):i==2?vec3(0,-1,0):vec3(0,0,-1);
      gl_FragColor=vec4(exteriorBounce(p,n,vec3(.27)),1.);
    }\`
})
probe.install(material)
const plane=new T.Mesh(new T.PlaneGeometry(2,2),material)
plane.frustumCulled=false
const camera=new T.Camera()
const target=new T.WebGLRenderTarget(6,1,{type:T.FloatType,depthBuffer:false})
function sample(){
  r.setRenderTarget(target);r.render(plane,camera)
  const values=new Float32Array(24)
  r.readRenderTargetPixels(target,0,0,6,1,values)
  return Array.from(values).filter((x,i)=>i%4!==3)
}
window.test=async()=>{
  const results={off:sample()}
  const first=probe.set('24')
  if(first!==probe.set('24'))throw new Error('in-flight deduplication')
  await Promise.all([first,probe.set('01'),probe.set(null)])
  results.cancel=sample()
  if(probe.key!==null)throw new Error('stale lighting')
  for(const key of ['01','24','25','27']){
    const task=probe.set(key)
    await task
    if(task!==probe.set(key))throw new Error('loaded deduplication')
    results[key]=sample()
  }
  await probe.set(null)
  results.reset=sample()
  return results
}
`
const bundle=await build({stdin:{contents:code,resolveDir:dir},bundle:true,format:'iife',write:false,plugins:[plugin]})
const pageFile=path.join(qa,'probe-test.html')
await fs.writeFile(pageFile,'<!doctype html><meta charset="utf-8"><script>'+bundle.outputFiles[0].text.replaceAll('</script','<\\/script')+'</script>')
const browser=process.env.WEBKIT?await webkit.launch({headless:true}):await chromium.launch({channel:'chromium',headless:true,args:['--enable-gpu','--use-angle=metal']})
try{
  const page=await browser.newPage({offline:true})
  const errors=[]
  page.on('pageerror',err=>errors.push(err.message))
  page.on('console',msg=>{if(msg.type()==='error')errors.push(msg.text())})
  await page.goto(pathToFileURL(pageFile).href)
  const q=await page.evaluate(()=>window.test())
  assert.deepEqual(errors,[])
  assert(q.off.every(x=>Math.abs(x-.27)<1e-5))
  assert.deepEqual(q.off,q.cancel);assert.deepEqual(q.off,q.reset)
  for(const key of ['01','24','25','27']){
    assert(q[key].every(x=>Number.isFinite(x)&&x>=0))
    assert.deepEqual(q[key].slice(-3),q.off.slice(-3))
    assert(Math.abs(q[key][0]-.27)>.01)
  }
  // The actual cruise and twilight skies have brighter cloud decks below
  // the fuselage. Check that the radiance and vertical direction survived
  // the offline quadrature, SH encoding and WebGL texture reconstruction.
  assert(q['24'][3]>.50&&q['24'][0]<.22)
  assert(q['25'][3]>.20&&q['25'][0]<.10)
  console.log(q)
  await fs.writeFile(path.join(qa,process.env.WEBKIT?'webkit.json':'chromium.json'),JSON.stringify(q,null,2))
}finally{await browser.close();await fs.unlink(pageFile)}
