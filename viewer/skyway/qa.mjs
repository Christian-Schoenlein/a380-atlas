import {chromium,webkit} from 'playwright'
import {fileURLToPath} from 'node:url'
import fs from 'node:fs/promises'
import path from 'node:path'
import {gpuFlags,device} from '../qa-gpu.mjs'

const repo=fileURLToPath(new URL('../..',import.meta.url))
process.chdir(repo)
export const {WEBKIT,MOBILE,SIZE,DPR,OUT='flight',FOLDER='build/skyway',REMOTE}=process.env
export const home=REMOTE||'https://a380.test/'
const folder=path.resolve(FOLDER)
// Pages redirects model.html to the extensionless path on the live site.
export const aircraftFrame=page=>page.frame({url:/\/model(?:\.html)?(?:[?#]|$)/})
export const out=path.resolve('qa/skyway',OUT)
const types={'.html':'text/html; charset=utf-8','.css':'text/css','.js':'application/javascript','.mjs':'application/javascript',
  '.json':'application/json','.webp':'image/webp','.jpg':'image/jpeg','.svg':'image/svg+xml','.png':'image/png','.mp4':'video/mp4',
  '.woff2':'font/woff2','.txt':'text/plain','.wasm':'application/wasm','.m4a':'audio/mp4','.flac':'audio/flac','.vtt':'text/vtt'}
const [width,height]=(SIZE||(MOBILE?'390x844':'1440x900')).split('x').map(Number)
export async function test(callback,opts={}){
  await fs.mkdir(out,{recursive:true})
  const browser=await (WEBKIT?webkit.launch({headless:true}):chromium.launch({headless:true,channel:'chromium',args:gpuFlags}))
  try{
    const page=await browser.newPage({viewport:{width,height},isMobile:!!MOBILE,hasTouch:!!MOBILE,deviceScaleFactor:+DPR||1,...opts})
    const errors=[],requests=[]
    page.on('pageerror',e=>{errors.push(e.message);console.error(String(e),e.stack?.slice(0,480))})
    page.on('console',m=>{
      if(m.type()==='error')errors.push(m.text())
      if(m.type()==='error'||process.env.VERBOSE||m.text().includes('Warning:'))console.log(m.type(),m.text().slice(0,2000))
    })
    page.on('response',r=>{if(r.status()>=400)console.error(r.status(),r.url())})
    if(!REMOTE)await page.route('https://a380.test/**',async route=>{
      const u=new URL(route.request().url())
      const name=decodeURIComponent(u.pathname.slice(1))||'index.html'
      const file=path.resolve(folder,name)
      if(!file.startsWith(folder+path.sep))return route.abort()
      try{
        const {size}=await fs.stat(file)
        requests.push({name,size})
        // A media seek is a range request in both Safari and Chromium.
        // Match the static host instead of resending the full movie as 200.
        const range=/^bytes=(\d+)-(\d*)$/.exec(route.request().headers().range||'')
        if(range&&/\.(mp4|m4a)$/.test(name)){
          const first=Number(range[1])
          const last=Math.min(Number(range[2]||size-1),size-1,first+2097151)
          if(last<first)return route.fulfill({status:416,headers:{'Content-Range':'bytes */'+size}})
          const fileHandle=await fs.open(file)
          const body=Buffer.alloc(last-first+1)
          try{await fileHandle.read(body,0,body.length,first)}
          finally{await fileHandle.close()}
          return await route.fulfill({body,status:206,contentType:types[path.extname(name)],
            headers:{'Accept-Ranges':'bytes','Content-Range':'bytes '+first+'-'+last+'/'+size}})
        }
        await route.fulfill({path:file,contentType:types[path.extname(name)]||'application/octet-stream'})
      }catch(e){if(!page.isClosed()){console.log('[missing]',name,String(e).slice(0,80));await route.fulfill({status:404})}}
    })
    async function shot(key,options={}){
      await page.screenshot({path:path.join(out,key+'.png'),animations:'allow',...options})
    }
    await callback({page,shot,width,height,requests,errors,device:(name='flight')=>device(page,name)})
    await fs.writeFile(path.join(out,'requests.json'),JSON.stringify(requests,null,2))
    if(errors.length)throw Error('Rendering errors ('+errors.length+'): '+errors[0].slice(0,370))
  }finally{await browser.close()}
}
