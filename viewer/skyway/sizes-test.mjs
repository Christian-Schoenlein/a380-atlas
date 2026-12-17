// Resize the production route in place, including the fold at which the
// title changes from portrait to landscape, with the aircraft still moving.
import {test,home,out,MOBILE} from './qa.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
import assert from 'node:assert/strict'

const defaults=MOBILE?
  '320x568 380x437 390x660 390x844 430x901 568x320 667x375 844x336 844x390 744x1133 1024x1366 1366x1024':
  '320x480 480x480 500x700 550x500 640x600 720x640 850x768 1024x768 1136x780 1366x768 1488x892 1760x720 2350x660'
const sizes=(process.env.SIZES||defaults).split(' ')
const routes=(process.env.ROUTES||'home flight cutaway assembly').split(' ')
await test(async({page,shot})=>{
  const data={}
  for(const name of routes){
    await page.goto(home+(name==='home'?'':'#'+name))
    await page.waitForFunction(v=>document.body.dataset.ready===v&&!document.body.hasAttribute('data-boot'),name)
    await page.waitForTimeout(1150)
    for(const size of sizes){
      const [width,height]=size.split('x').map(Number)
      await page.setViewportSize({width,height})
      await page.waitForTimeout(360)
      const id=name+'-'+size
      const result=data[id]=await page.evaluate(()=>{
        const buttons=[...document.querySelectorAll('button,a,input')].filter(e=>e.offsetWidth&&e.offsetHeight&&!e.closest('[inert],dialog:not([open])'))
        const q=e=>e.id||e.dataset.go||e.className
        const hits=buttons.map(e=>{
          const {x,y,width,height}=e.getBoundingClientRect()
          return [q(e),x,y,width,height,e.contains(document.elementFromPoint(x+width/2,y+height/2))]
        })
        return {size:[innerWidth,innerHeight],hits,overflow:document.documentElement.scrollWidth>innerWidth+2}
      })
      const bad=result.hits.filter(([,x,y,w,h,hit])=>!hit||x<-.1||y<-.1||
        x+w>result.size[0]+.1||y+h>result.size[1]+.1)
      if(bad.length||result.overflow)console.warn(id,result.size,result.overflow,bad)
      assert(!result.overflow,id+' scrolls sideways')
      assert(result.hits.length>=3&&!bad.length,id+' has inaccessible controls')
      await shot(id)
    }
  }
  await fs.writeFile(path.join(out,'frames.json'),JSON.stringify(data,null,2))
})
