import {test,home,out} from './qa.mjs'
import fs from 'node:fs/promises'
const poses={
  match:{},complete:{},
  home:{},home4:{time:4},home10:{time:10},home27:{time:27},
  profile:{heading:[[36,155,12],[36,0,10],82]},
  three:{heading:[[-42,-90,26],[34,0,7],89]},
  headon:{heading:[[-79,3,7],[32,0,8],70]},
  wing:{heading:[[42,74,14],[18,10,7],52]},
  nose:{heading:[[-14,26,13],[10,0,7],26]},
  slice:{heading:[[56,113,24],[33,0,8],80],openness:1,cut:32},
  open:{heading:[[24,127,23],[33,0,9],76],openness:1,cut:-1,hideWing:true},
  divided:{heading:[[-96,91,79],[32,0,7],147],spread:.55},
  spread:{heading:[[-154,109,91],[32,0,6],166],spread:1}
}
const keys=process.argv.slice(2)
await test(async({page,shot,device})=>{
  await page.goto(home+'proof.html')
  await page.waitForFunction(()=>window.test,null,{timeout:15000})
  await device()
  console.log(await page.evaluate(()=>window.test))
  for(const key of (keys.length?keys:Object.keys(poses))){
    const value=await page.evaluate(([key,pose])=>show(key,pose),[key,poses[key]])
    await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(true)))))
    await shot(key)
    console.log(key,value.join(' '))
  }
})
