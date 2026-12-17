import {test,home,out} from './qa.mjs'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import path from 'node:path'

const {CHECK,ART,BENCH,CUT,TOOLS}=process.env
const steps=process.argv.slice(2)
await test(async({page,shot,width,height,requests,errors})=>{
  const wait=dt=>page.waitForTimeout(dt)
  const frame=()=>page.frames().find(f=>f.url().includes('model.html'))
  const inspect=fn=>frame().evaluate(fn)
  const click=key=>frame().locator(key).first().click({timeout:4200})
  const result=[]
  async function photo(name){
    await wait(375)
    await shot(name.replaceAll('/','-'))
  }
  async function marker(view,first){
    if(first){
      await page.goto(home+'#'+view)
      await page.waitForFunction(()=>document.querySelector('iframe')?.contentDocument?.querySelector('#aircraft'),null,{timeout:15000})
    }else{
      await page.evaluate(v=>flightQA.bookmark.to(v),view)
      await wait(140)
    }
    const label=name=>view.replaceAll('/','-')+name
    await frame().waitForFunction(()=>!document.body.classList.contains('waiting')&&!document.body.hasAttribute('aria-busy')&&window.modelQA,null,{timeout:18000})
    const t=await inspect(()=>performance.now())
    const before=requests.reduce((x,k)=>x+k.size,0)
    if(BENCH)await photo(label('-interactive'))
    await frame().waitForFunction(()=>modelQA.mode!=='model'||document.querySelector('#aircraft').dataset.stream==='complete',null,{timeout:25000})
    await wait(480)
    const details=await inspect(()=>[modelQA.mode,modelQA.current,modelQA.focus?.id,document.querySelector('#aircraft').dataset,document.body.className])
    console.log(view,details.slice(0,3),details[4],details[3].stream,details[3].samples,Math.round(t),before)
    result.push({view,t,before,details})
    await photo(label(''))
    if((CHECK||TOOLS)&&details[4].includes('walking')){
      assert(await page.locator('#back').isVisible())
      assert(!await frame().locator('#leaveWalk').isVisible())
      assert(await frame().locator('#walkMap').isVisible())
      assert(await frame().locator('#walkTimeline').isVisible())
      return
    }
    if(CHECK||TOOLS){
      await click('.commands')
      await photo(label('-tools'))
      await click('#palette .toolHeader .icon')
    }
    if(CHECK){
      await click('.wheel')
      await photo(label('-strip'))
      await click('.wheel')
      for(const [name,id] of [['views','grid'],['section','clip'],['finder','find'],['measure','measure'],['seats','seat'],['help','help'],['motion','animate']]){
        if(id!=='grid')await click('.commands')
        await click('#'+id)
        await photo(label('-'+name))
        await frame().locator('body').press('Escape')
        await wait(185)
      }
    }
  }
  try{
    for(const [i,s] of (steps.length?steps:['model/02-01']).entries())await marker(s,i===0)
    await fs.writeFile(path.join(out,'result.json'),JSON.stringify(result,null,2))
  }catch(e){
    console.log('Failure',page.url(),frame()?.url(),errors.slice(0,3))
    if(frame())console.log(await inspect(()=>[document.body.className,document.body.innerText.slice(0,235),!!window.modelQA]))
    await shot('error')
    throw e
  }
})
