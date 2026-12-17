import {test,home,out} from './qa.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
const marks=process.argv.slice(2)
await test(async({page,shot,device})=>{
  if(process.env.NOCANVAS)await page.addInitScript(()=>{delete window.OffscreenCanvas})
  await page.goto(home+'rushes.html')
  await page.waitForFunction(()=>window.markers,null,{timeout:20000})
  await device()
  console.log(await page.evaluate(()=>window.markers))
  const report={}
  for(const time of marks.length?marks:['0','1','2','3','3.7','4.2','5.4','6.5','7','8','9','9.6','10','10.25','10.5','10.8','11','11.35','12.4','13.16','14.4','15.7','17.1','17.69','18.28','19.4','20.7','21.9','23.36','24.48','26.2','28.5','30.85','32.7','34.28','36.17','37.41','39.46','41.42','43.9','45.7','46.6','48.6','49.8','50.95','52.19','cutaway','assembly']){
    const value=await page.evaluate(async k=>{
      const s=window.shot(Number.isNaN(+k)?k:+k,Number.isNaN(+k)?1:+k)
      await new Promise(r=>requestAnimationFrame(()=>r(true)))
      return s
    },time)
    report[time]=value
    console.log(time,value[0],value[1])
    await shot(time)
  }
  await fs.writeFile(path.join(out,'frames.json'),JSON.stringify(report,null,2))
})
