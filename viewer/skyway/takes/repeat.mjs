// Keep a comparison paused while stepping much faster than WebKit's history limit.
import {test,home} from '../qa.mjs'
import assert from 'node:assert/strict'
await test(async({page,shot,requests,errors})=>{
  await page.addInitScript(()=>{
    window.mods=Object.create(null)
    const replace=history.replaceState
    history.replaceState=function(...args){
      mods.address=(mods.address??0)+1
      return replace.call(this,...args)
    }
    for(const k of ['createProgram','createTexture','createVertexArray','createBuffer','deleteBuffer','deleteTexture','deleteProgram']){
      const fn=WebGL2RenderingContext.prototype[k]
      WebGL2RenderingContext.prototype[k]=function(...args){
        mods[k]=(mods[k]??0)+1
        return fn.call(this,...args)
      }
    }
    Object.defineProperty(navigator,'clipboard',{value:{writeText:async href=>window.copiedURL=href}})
  })
  await page.goto(home+'takes.html?take=0&with=3&focus=1')
  await page.waitForSelector('#stage[data-mode="live"]',{timeout:30000})
  const seek=page.locator('#seek')
  const go=async ms=>page.evaluate(ms=>{
    const s=document.getElementById('seek')
    s.value=ms;s.dispatchEvent(new Event('input',{bubbles:true}))
  },ms)
  await go(1860)
  await page.waitForTimeout(740)
  await page.click('#share')
  assert.equal(await page.evaluate(()=>window.copiedURL),page.url())
  const box=await page.locator('#right').boundingBox()
  await page.mouse.move(box.x+box.width*.28,box.y+box.height*.55)
  await page.mouse.down()
  await page.mouse.move(box.x+box.width*.44,box.y+box.height*.55,{steps:9})
  await page.mouse.up()
  await page.waitForFunction(()=>+document.getElementById('seek').value>2300,undefined,{timeout:2000})
  assert.ok(Math.abs(+await seek.inputValue()-2532)<30)
  await go(2150)
  const before=await page.evaluate(()=>mods),n=requests.length
  await page.evaluate(async()=>{
    for(let i=0;i<165;i++){
      window.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true,repeat:i>0}))
      if(i%11===1){
        document.getElementById('share').click()
        const expected=(3+i)%10+1
        if(new URL(window.copiedURL).searchParams.get('with')!==String(expected))throw Error('Stale link')
      }
      await new Promise(resolve=>requestAnimationFrame(resolve))
    }
  })
  await page.waitForTimeout(450)
  const after=await page.evaluate(()=>mods)
  console.log({before,after,added:requests.length-n,href:page.url(),selected:await page.innerText('#name'),errors:errors.length})
  assert.equal(errors.length,0)
  assert.equal(await seek.inputValue(),'2150')
  assert.equal(await page.getAttribute('#watch','href'),'./?take=8#tour')
  assert.equal(new URL(page.url()).searchParams.get('with'),'8')
  assert.ok(after.address>0&&after.address<90)
  assert.equal(after.createVertexArray,before.createVertexArray)
  assert.equal(after.createProgram,before.createProgram)
  assert.equal(after.createTexture,before.createTexture)
  assert.equal(after.createBuffer,before.createBuffer)
  await shot('scrubbed')
})
