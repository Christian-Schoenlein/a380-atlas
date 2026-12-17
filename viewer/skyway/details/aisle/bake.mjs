// From the repository root, against a complete output/A380 Light:
//   node viewer/skyway/details/aisle/bake.mjs
//   bash scripts/skyway_details/aisle/contact.sh
//   node viewer/skyway/details/aisle/pack.mjs
//   node viewer/skyway/details/aisle/clearance.mjs
//   COVERAGE=112 PERF=1 node viewer/skyway/details/aisle/test.mjs
// SURVEY=1 skips the export and renders the path in the full cabin.
import {chromium} from 'playwright'
import {inspectPage} from '../../../qa-page.mjs'
import {gpuFlags, device} from '../../../qa-gpu.mjs'
import {build} from 'esbuild'
import {fileURLToPath} from 'node:url'
import fs from 'node:fs/promises'
import path from 'node:path'

const here=path.dirname(fileURLToPath(import.meta.url))
const root=path.resolve(here,'../../../..'),src=path.join(root,'output/A380 Light'),out=path.join(root,'qa/skyway/v4-aisle')
await fs.mkdir(out,{recursive:true})
const {html}=await inspectPage(src,'light')
const browser=await chromium.launch({channel:'chromium',headless:true,args:gpuFlags})
try{
  const page=await browser.newPage({viewport:{width:1250,height:720}})
  page.on('pageerror',e=>console.error(e));page.on('console',e=>{if(!e.text().includes('GPU stall'))console.log(e.text().slice(-1100))})
  await page.route('https://aisle.test/**',r=>{
    const f=decodeURIComponent(new URL(r.request().url()).pathname.slice(1))
    return f?r.fulfill({path:path.join(src,f)}):r.fulfill({contentType:'text/html',body:html})
  })
  await page.addInitScript(()=>window.LIGHT_TUNE={samples:1,msaa:0})
  await page.exposeFunction('save',async (file,bytes,append=false)=>fs.writeFile(path.join(out,file),Buffer.from(bytes,'base64'),{flag:append?'a':'w'}))
  await page.exposeFunction('dump',async (file,value)=>fs.writeFile(path.join(out,file),JSON.stringify(value)))
  for(const key of (process.argv.length>2?process.argv.slice(2):['24-19'])){
    await page.goto('https://aisle.test/#'+key,{waitUntil:'domcontentloaded'})
    await page.waitForFunction(k=>{const a=document.querySelector('#aircraft');return !a.hidden&&a.dataset.view===k&&+a.dataset.triangles>0&&!document.body.hasAttribute('aria-busy')},key,{timeout:85000})
    await page.waitForTimeout(500)
    await device(page,'aircraft')
    await page.screenshot({path:path.join(out,key+'.jpg'),quality:95,style:'body > :not(#stage), #stage > :not(#aircraft){visibility:hidden !important;}'})
    await page.evaluate(async key=>{
      const a=window.airframe, A=window.catalogue, T=window.Three
      const list=[]
      for(const o of a.model.children){
        for(const id of o.userData.ids||[]){
          const item=A.items[id],g=o.geometry,mat=Array.isArray(o.material)?o.material.at(-1):o.material
          list.push({id,n:item.name,p:item.path.at(-1),v:g.attributes.position.count,t:g.index.count/3,m:mat.map?.image?.width||null,mesh:item.mesh,xf:item.xf.toArray(),mat:Array.isArray(o.material)?'list':mat.type,alpha:mat.transparent||mat.alphaTest,keys:Object.keys(g.attributes),o:[...item.box.min,...item.box.max].map(u=>+u.toFixed(3))})
        }
      }
      console.log(key,list.length,list.reduce((s,o)=>s+o.t,0),JSON.stringify(a.canvas.dataset),JSON.stringify(a.live.position),JSON.stringify(a.live.getWorldDirection(new T.Vector3())))
      await dump(key+'.json',list)
    },key)
    if(!process.env.LIST){
      const js=await build({entryPoints:[path.join(here,'extract.js')],target:'es2022',platform:'browser',format:'iife',bundle:true,write:false,legalComments:'none'})
      await page.evaluate(js.outputFiles[0].text)
      await page.evaluate(async opt=>window.extractAisle(opt),{survey:!!process.env.SURVEY,steps:+process.env.STEPS||122})
    }
  }
}finally{await browser.close()}
