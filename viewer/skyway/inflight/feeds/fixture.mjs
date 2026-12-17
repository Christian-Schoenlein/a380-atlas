import {chromium,webkit} from 'playwright'
import {build} from 'esbuild'
import {gpuFlags,device} from '../../../qa-gpu.mjs'
import {fileURLToPath} from 'node:url'
import path from 'node:path'
import fs from 'node:fs/promises'
export const dir=path.dirname(fileURLToPath(import.meta.url))
export const root=path.resolve(dir,'../../../..'),out=path.join(root,'qa/skyway/v2-feeds')
export async function fixture(boot,run){
 await fs.mkdir(out,{recursive:true})
 const js=await build({stdin:{contents:boot,resolveDir:dir},bundle:true,loader:{'.glsl':'text'},format:'iife',platform:'browser',write:false})
 const b=process.env.WEBKIT?await webkit.launch():await chromium.launch({channel:'chromium',headless:true,args:gpuFlags})
 try{
  const page=await b.newPage(process.env.COMPACT?
   {viewport:{width:390,height:844},hasTouch:true,deviceScaleFactor:2}:
   {viewport:{width:1280,height:720}})
  page.on('pageerror',console.error)
  page.on('console',e=>{if(!e.text().includes('GPU stall'))console.log(e.text().slice(-1200))})
  await page.route('https://feed.test/**',r=>{
   const key=new URL(r.request().url()).pathname.slice(1)
   if(key==='model.html')return r.fulfill({contentType:'text/html',body:'<!doctype html><body style="margin:0"><canvas style="width:100%;aspect-ratio:16/9"></canvas><script>'+js.outputFiles[0].text.replaceAll('</script','<\\/script')+'</script>'})
   return r.fulfill({path:key==='air/tail.bin'?path.join(dir,'tail.bin'):path.join(root,'build/skyway',key)})
  })
  await page.exposeFunction('save',async (file,bytes)=>fs.writeFile(path.join(out,file),Buffer.from(bytes,'base64')))
  await page.goto('https://feed.test/model.html')
  await device(page)
  await run(page)
 }finally{await b.close()}
}
