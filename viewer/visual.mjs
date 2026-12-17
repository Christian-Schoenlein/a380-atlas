import {chromium,webkit} from 'playwright'
import fs from 'node:fs/promises'
import path from 'node:path'
import {fileURLToPath,pathToFileURL} from 'node:url'
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..')
const url=pathToFileURL(path.resolve(root,process.env.PACKAGED?'output':'build/preview','Explore A380.html')).toString()
const out=path.resolve(root,'qa',process.env.OUT||'web')
await fs.mkdir(out,{recursive:true})
const device=process.env.MOBILE
const browser=process.env.WEBKIT?await webkit.launch({headless:true}):await chromium.launch({channel:'chromium',headless:true,args:['--enable-gpu','--use-angle=metal','--no-default-browser-check']})
const page=await browser.newPage({viewport:device?{width:390,height:844}:{width:+process.env.W||1360,height:+process.env.H||840},deviceScaleFactor:1,isMobile:!!device,hasTouch:!!device,offline:true})
page.on('pageerror',err=>console.log('Page error',err.message,err.stack))
page.on('console',m=>{if(m.type()!=='log'||process.env.LOG)console.log(m.type(),m.text().slice(0,1250))})
page.on('requestfailed',q=>console.log('fail',q.url().slice(0,160)))
try{
  const args=process.argv.slice(2)
  if(!args.length)args.push('02-01')
  for(const [n,id] of args.entries()){
    const start=Date.now()
    const older=n?await page.locator('#aircraft').getAttribute('data-revision'):''
    await page.goto(url+'#'+id,{waitUntil:'domcontentloaded'})
    await page.waitForFunction(([id,old])=>{
      const c=document.querySelector('#aircraft')
      return c?.dataset.view===id&&old!==c?.dataset.revision
    },[id,older],{timeout:30000})
    const meta=await page.locator('#aircraft').evaluate(c=>[c.dataset.view,c.dataset.triangles,c.dataset.draws,c.width,c.height])
    console.log(meta,Date.now()-start,'ms')
    await page.waitForTimeout(500)
    await page.screenshot({path:path.join(out,id+'.png')})
  }
}finally{await browser.close()}
