import {chromium} from 'playwright'
import {inspectPage} from '../../qa-page.mjs'
import {gpuFlags,device} from '../../qa-gpu.mjs'
import {build} from 'esbuild'
import path from 'node:path'
import fs from 'node:fs/promises'
import {fileURLToPath} from 'node:url'
const here=path.dirname(fileURLToPath(import.meta.url))
const root=path.resolve(here,'../../..'),src=path.join(root,'output/A380 Light'),out=path.join(root,'qa/skyway/details')
const {html}=await inspectPage(src,'light')
const browser=await chromium.launch({channel:'chromium',headless:true,args:gpuFlags})
try{
const page=await browser.newPage({viewport:{width:1250,height:720}})
const report=e=>{if(!e.includes('GPU stall'))console.log(e.slice(-1500))}
page.on('pageerror',e=>report(e.message));page.on('console',e=>report(e.text()))
await page.route('https://skyway.test/**',r=>{
 const key=decodeURIComponent(new URL(r.request().url()).pathname.slice(1))
 return key?r.fulfill({path:path.join(src,key)}):r.fulfill({contentType:'text/html',body:html})
})
await page.addInitScript(()=>window.LIGHT_TUNE={samples:1,msaa:0})
await page.exposeFunction('save',async (file,bytes)=>fs.writeFile(path.join(out,file),Buffer.from(bytes,'base64')))
await page.exposeFunction('dump',async (file,text)=>fs.writeFile(path.join(out,file),text))
for(const key of process.argv.slice(2)){
 await page.goto('https://skyway.test/#'+key,{waitUntil:'domcontentloaded'})
 await page.waitForFunction(k=>{const a=document.querySelector('#aircraft');return !a.hidden&&a.dataset.view===k&&+a.dataset.triangles>0&&!document.body.hasAttribute('aria-busy')},key,{timeout:65000})
 await page.waitForTimeout(500)
 await device(page,'aircraft')
 await page.screenshot({path:path.join(out,key+'.jpg'),quality:95,style:'body > :not(#stage), #stage > :not(#aircraft){visibility:hidden !important;}'})
 await page.evaluate(async key=>{
 const a=window.airframe, A=window.catalogue, T=window.Three
 const list=[]
 for (const o of a.model.children){
 const ids=o.userData.ids||[]
 for(const id of ids){
 const item=A.items[id],g=o.geometry,mat=Array.isArray(o.material)?o.material.at(-1):o.material
 const f=new T.Frustum().setFromProjectionMatrix(new T.Matrix4().multiplyMatrices(a.live.projectionMatrix,a.live.matrixWorldInverse))
 if(!f.intersectsBox(item.box))continue
 list.push({id,n:item.name,p:item.path.at(-1),v:g.attributes.position.count,t:g.index.count/3,m:mat.map?.image?.width||null,alpha:mat.transparent||mat.alphaTest,keys:Object.keys(g.attributes),o:[...item.box.min,...item.box.max].map(u=>+u.toFixed(2))})
 }}
 console.log(key,list.length,list.reduce((s,o)=>s+o.t,0),JSON.stringify(a.canvas.dataset))
 await window.dump(key+'.json',JSON.stringify(list.sort((x,y)=>y.t-x.t),null,1))
 },key)
 if(!process.env.LIST){
 const js=await build({entryPoints:[path.join(here,'extract.js')],target:'es2022',platform:'browser',format:'iife',bundle:true,write:false,legalComments:'none'})
 await page.evaluate(js.outputFiles[0].text)
 await page.evaluate(k=>window.extract(k),key)
 }
}
}finally{await browser.close()}
