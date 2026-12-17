// Run from the repository root against the original Light edition.
import {chromium} from 'playwright'
import {inspectPage} from '../../../qa-page.mjs'
import {gpuFlags,device} from '../../../qa-gpu.mjs'
import {build} from 'esbuild'
import path from 'node:path'
import fs from 'node:fs/promises'
import {fileURLToPath} from 'node:url'

const here=path.dirname(fileURLToPath(import.meta.url))
const root=path.resolve(here,'../../../..')
const source=path.join(root,'output/A380 Light'),out=path.join(root,'qa/skyway/v4-service')
await fs.mkdir(out,{recursive:true})
const {html}=await inspectPage(source,'light')
const browser=await chromium.launch({channel:'chromium',headless:true,args:gpuFlags})
const studies={galley:'01-27',washroom:'01-25'}
const selected=process.argv.slice(2)
try{
 const page=await browser.newPage({viewport:{width:1488,height:932}})
 page.setDefaultNavigationTimeout(120000)
 page.on('pageerror',e=>console.error(e.message))
 page.on('console',e=>{if(!e.text().includes('GPU stall'))console.log(e.text().slice(-2700))})
 await page.route('https://service.test/**',r=>{
  const key=decodeURIComponent(new URL(r.request().url()).pathname.slice(1))
  return key?r.fulfill({path:path.join(source,key)}):r.fulfill({contentType:'text/html',body:html})
 })
 await page.addInitScript(()=>window.LIGHT_TUNE={samples:1,msaa:0})
 await page.exposeFunction('save',async(file,data)=>fs.writeFile(path.join(out,file),Buffer.from(data,'base64')))
 await page.exposeFunction('dump',async(file,text)=>fs.writeFile(path.join(out,file),text))
 for(const name of selected.length?selected:Object.keys(studies)){
  const key=studies[name]
  if(!key)throw Error('Unknown study '+name)
  await page.goto('https://service.test/#'+key,{waitUntil:'domcontentloaded'})
  await page.waitForFunction(k=>{const a=document.querySelector('#aircraft');return !a.hidden&&a.dataset.view===k&&+a.dataset.triangles>0&&!document.body.hasAttribute('aria-busy')},key,{timeout:85000})
  await page.waitForTimeout(500)
  await device(page,'aircraft')
  await page.screenshot({path:path.join(out,'source-'+name+'.jpg'),quality:95,style:'body > :not(#stage), #stage > :not(#aircraft){visibility:hidden !important;}'})
  await page.evaluate(async name=>{
   const a=window.airframe,A=window.catalogue, T=window.Three
   const list=[]
   const f=new T.Frustum().setFromProjectionMatrix(new T.Matrix4().multiplyMatrices(a.live.projectionMatrix,a.live.matrixWorldInverse))
   for(const o of a.model.children)for(const id of o.userData.ids||[]){
    const item=A.items[id],g=o.geometry,mat=Array.isArray(o.material)?o.material.at(-1):o.material
    list.push({id,n:item.name,p:item.path.at(-1),v:g.attributes.position.count,t:g.index.count/3,m:mat.map?.image?.width||null,alpha:mat.transparent||mat.alphaTest,keys:Object.keys(g.attributes),o:[...item.box.min,...item.box.max].map(u=>+u.toFixed(5)),front:f.intersectsBox(item.box),mesh:item.mesh,part:o.type,xf:item.xf.toArray()})
   }
   console.log(name,list.length,list.reduce((s,o)=>s+o.t,0),JSON.stringify(a.canvas.dataset))
   await window.dump(name+'.source.json',JSON.stringify({list,finishes:A.finishes,cam:{pos:a.live.position.toArray(),forward:a.live.getWorldDirection(new T.Vector3()).toArray(),fov:a.live.fov}},null,1))
  },name)
  if(!process.env.LIST){
   const js=await build({entryPoints:[path.join(here,'extract.js')],target:'es2022',platform:'browser',format:'iife',bundle:true,write:false,legalComments:'none'})
   await page.evaluate(js.outputFiles[0].text)
   await page.evaluate(k=>window.extract(k),name)
  }
 }
}finally{await browser.close()}
