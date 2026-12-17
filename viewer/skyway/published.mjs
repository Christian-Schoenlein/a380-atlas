// Follow shared deep links against a release, without debug globals.
// Exercise the same document, including the transitions between renderers.
import {test,home,out,MOBILE} from './qa.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
import assert from 'node:assert/strict'

const routes=process.argv.slice(2)
if(!routes.length)routes.push(...[
  'model/25-21','model/03-01','model/02-01','model/01-43','model/01-48','model/25-15',
  'model/37-01','model/45-01','model/48-01','model/50-01','model/19-03','model/44-02',
  'part/1029','sit/71A','view/71A','bed/1A/27-01','pano/01-16','motion/1','walk/1',
  'plate','plate/3','plate/24','plate/33','plate/40','plate/p2670,10230',
  'gallery/25-21','gallery','films/assembly','films','scan','profile','front','plan','decks','stations','seat/71A','scan/71A','about','home'
])
await test(async({page,shot,width,height})=>{
  const failed=[],views=[]
  const origin=new URL(home)
  page.on('response',r=>{if(r.status()>=400||new URL(r.url()).origin!==origin.origin)failed.push([r.status(),r.url()])})
  const wait=dt=>page.waitForTimeout(dt)
  const click=locator=>MOBILE?locator.tap({timeout:5000}):locator.click({timeout:5000})
  const frame=()=>page.frames().find(f=>f.url().includes('model.html'))
  let tag='start'
  try{
    for(const [i,r] of routes.entries()){
      tag=r.replaceAll('/','-')
      const url=home+(r==='home'?'':'#'+r)
      if(!i)await page.goto(url)
      else await page.evaluate(id=>location.hash=id==='home'?'':id,r)
      await wait(180)
      await page.waitForFunction(()=>!document.body.hasAttribute('data-boot')&&document.body.dataset.ready&&
        !document.body.hasAttribute('aria-busy')&&document.getElementById('notice').hidden,null,{timeout:85000})
      if(frame()){
        const inner=frame()
        await inner.waitForFunction(()=>!document.body.classList.contains('waiting')&&!document.body.hasAttribute('aria-busy'),null,{timeout:75000})
        assert.equal(await inner.evaluate(()=>!!window.modelQA),false)
        if(/^(model|sit|bed|part|walk)\//.test(r)){
          await inner.waitForFunction(()=>document.querySelector('#aircraft').dataset.stream==='complete',null,{timeout:75000})
        }
      }else if(r.startsWith('plate')){
        await page.locator('#panels canvas[data-settled=true]').first().waitFor({state:'attached',timeout:22000})
      }else if(/^(decks|stations|profile|front|plan|seat|scan)/.test(r)){
        await page.locator('#panels [data-ready=true]').first().waitFor({state:'attached',timeout:22000})
      }
      await wait(r==='home'?1540:860)
      const info=await page.evaluate(()=>{
        const b=document.body
        return {key:location.hash.slice(1)||'home',ready:b.dataset.ready,debug:!!window.flightQA,
          title:document.title,doc:document.documentElement.scrollWidth,
          frame:document.querySelector('iframe')?.contentDocument?.documentElement?.scrollWidth}
      })
      if(info.debug||info.doc>width+1||info.frame>width+1||!info.title)throw Error('Release state '+JSON.stringify(info))
      assert.equal(new URL(page.url()).pathname,origin.pathname)
      if(/^(model|part|sit|bed|view)\//.test(r))assert.notEqual(info.title,'A380 · Aircraft')
      if(/^(sit|view|scan|seat)\/71A/.test(r))assert.match(info.title,/71A/)
      if(/^(films|gallery)\//.test(r))assert(!/ · (Films|Gallery)$/.test(info.title),info.title)
      if(r!=='home')assert.notEqual(info.key,'home')
      if(/^(model|sit|bed|part|walk|motion|pano)\//.test(r))assert(frame(),'Missing inspector')
      await shot(tag)
      views.push(info)
      console.log(i+1,r,info.key,info.title)
      if(r==='model/25-15'||r==='sit/71A'){
        const f=frame()
        await click(f.locator('.commands'))
        await wait(435)
        await shot(tag+'-tools')
        await click(f.locator('#palette .toolHeader .icon'))
      }
    }
    assert.deepEqual(failed,[])
    console.log(views.length,'published links at',width,height)
  }catch(e){
    console.error('On',tag,page.url(),await page.evaluate(()=>[document.body.dataset.ready,document.querySelector('#failure')?.textContent]))
    await shot('failed-'+tag)
    throw e
  }finally{
    await fs.writeFile(path.join(out,'views.json'),JSON.stringify({views,failed},null,2))
  }
})
