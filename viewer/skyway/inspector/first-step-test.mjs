// Run from the project root against a TEST=1 build. The QA harness serves
// the files by Playwright interception without installing a server.
import {test,home,out,MOBILE} from '../qa.mjs'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import path from 'node:path'

const {VIEWS='01-25,01-35,01-37,24-18,01-17,27-25',SAVER,STALL,NOSHOTS,TOUR}=process.env
const distance=(a,b)=>Math.hypot(...a.map((v,i)=>v-b[i]))
const report=[]
await test(async({page,shot,width,height,requests})=>{
  if(SAVER)await page.addInitScript(()=>Object.defineProperty(navigator,'connection',{value:{saveData:true}}))
  const snap=async key=>{if(!NOSHOTS)await shot(key)}
  let frame
  async function open(key){
    await page.goto('about:blank')
    await page.goto(home+'#'+key)
    await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA)
    frame=page.frames().find(f=>f.url().includes('model.html'))
    await frame.waitForFunction(()=>modelQA.plane?.canvas.dataset.stream==='complete'&&
      !document.body.hasAttribute('aria-busy')&&modelQA.plane?.live)
    await frame.locator('#aircraft').focus()
  }
  async function steer(yaw,pitch){
    await frame.evaluate(([yaw,pitch])=>{
      const w=modelQA.walker,m=w.model
      m.steer(yaw-m.pose[3],pitch-m.pose[4])
      w.sync()
    },[yaw,pitch])
  }
  async function hold(key,until){
    await page.keyboard.down(key)
    try{await frame.waitForFunction(until,null,{timeout:8500})}
    finally{await page.keyboard.up(key)}
  }
  let delay=false
  if(STALL)await page.route(/\/mesh-[a-z0-9]+\.bin$/,async route=>{
    if(delay)await new Promise(r=>setTimeout(r,+STALL))
    await route.fallback()
  })
  for(const id of VIEWS.split(',')){
    const washroom=['01-25','01-26','01-37'].includes(id)
    await open('model/'+id)
    const start=requests.length
    await page.waitForTimeout(1250)
    const pre=requests.slice(start).filter(r=>r.name.includes('mesh-'))
    if(SAVER)assert.equal(pre.length,0,'Prefetch on a metered connection')
    if(id==='24-18'&&!MOBILE){
      await page.mouse.move(width*.48,height*.47)
      await page.mouse.down()
      await page.mouse.move(width*.55,height*.49,{steps:9})
      await page.mouse.up()
      await page.mouse.wheel(0,-95)
      await page.waitForTimeout(280)
    }
    await snap(id+'-look')
    await frame.evaluate(()=>{
      const plane=modelQA.plane
      const one=()=>{
        const camera=plane.live
        return {eye:camera.position.toArray(),aim:camera.getWorldDirection(camera.position.clone()).toArray(),
          fov:camera.fov,zoom:camera.zoom,ev:plane.radiance.ev,scene:plane.activeShot.scene,
          rev:plane.revision,walking:!!plane.walk,model:plane.model.children.length,
          light:plane.radiance.current.id,stream:plane.canvas.dataset.stream,
          busy:document.body.matches('.waiting,.refocusing,.tracing,[aria-busy=true]')||
            !document.querySelector('#status').hidden||plane.canvas.hidden}
      }
      window.readEntry=one
      window.beforeEntry=one()
      window.enteredFrames=[]
      window.startEntry=null
      function begin(){window.startEntry=performance.now()}
      document.addEventListener('keydown',begin,{once:true,capture:true})
      document.querySelector('[data-mode=walk]').addEventListener('click',begin,{once:true,capture:true})
      const draw=plane.draw
      plane.draw=function(){
        const value=draw.call(this)
        if(window.startEntry!==null&&plane.walk&&enteredFrames.length<360)
          enteredFrames.push({...one(),ms:Math.round(performance.now()-startEntry)})
        return value
      }
    })
    delay=true
    if(MOBILE){
      await frame.locator('.commands').tap()
      await frame.locator('[data-mode=walk]').tap()
    }else{
      await page.keyboard.down('w')
      await page.waitForTimeout(145)
      await page.keyboard.up('w')
    }
    await frame.waitForFunction(()=>enteredFrames.length)
    await snap(id+'-first')
    await frame.waitForFunction(()=>enteredFrames.some(f=>f.rev>beforeEntry.rev)&&!modelQA.plane.course?.busy,
      null,{timeout:35000})
    delay=false
    await page.waitForTimeout(240)
    await snap(id+'-full')
    const {before,first,last,samples,room}=await frame.evaluate(()=>({
      before:beforeEntry,first:enteredFrames[0],last:readEntry(),samples:enteredFrames,room:modelQA.plane.walk?.room
    }))
    assert.ok(first&&last.walking)
    assert.ok(samples.every(f=>!f.busy&&f.stream==='complete'&&f.model>0),'Covered or empty frame at '+id)
    assert.ok(samples.every(f=>f.scene===before.scene&&f.light===before.light),'Relit '+id)
    assert.ok(distance(first.eye,before.eye)<.1,'Camera jump at '+id)
    assert.ok(distance(first.aim,before.aim)<.001,'Look direction changed at '+id)
    assert.ok(Math.abs(first.ev-before.ev)<.02,'Exposure changed at '+id)
    assert.equal(first.fov,before.fov)
    assert.equal(first.zoom,before.zoom)
    if(MOBILE)assert.ok(distance(last.eye,before.eye)<1e-5,'Touch entry moved the camera')
    else if(id!=='01-17')assert.ok(distance(last.eye,before.eye)>.002,'Lost first key at '+id)
    const region=samples.find(f=>f.rev>before.rev)
    const details={id,first:first.ms,region:region.ms,covered:samples.filter(f=>f.busy).length,
      advance:Math.round(distance(last.eye,before.eye)*1000),room,preMB:+(pre.reduce((n,r)=>n+r.size,0)/1e6).toFixed(2)}
    console.log(JSON.stringify(details))
    report.push(details)
    if(washroom){
      assert.equal(room,id==='01-37'?'M3R':'U1R')
      assert.equal(await frame.locator('#walkingPlace').innerText(),room==='U1R'?'First washroom':'Lavatory')
      assert.ok(Math.abs(last.ev-before.ev)<.03,'Room exposure changed at '+id)
      const seen=await frame.evaluate(()=>{
        const {plane,A}=modelQA
        const ids=new Set(plane.model.children.flatMap(o=>o.userData.ids||[]))
        return [...ids].map(i=>A.items[i].props).filter(v=>v?.lavatory)
      })
      assert.ok(!seen.some(p=>p.lavatory===room&&p.component==='Door'))
      assert.ok(seen.some(p=>p.lavatory!==room&&p.component==='Door'))
      assert.ok(seen.some(p=>p.lavatory===room&&p.component==='Vacuum unit'))
      assert.ok(seen.some(p=>p.lavatory===room&&/vanity/i.test(p.component)))
      if(id==='01-25'||id==='01-37'){
        const firstClass=id==='01-25'
        if(!firstClass){
          // The sink and toilet flank a narrower central doorway.
          const x=await frame.evaluate(()=>modelQA.plane.walk.pose[0])
          if(x<33.49){
            await steer(0,-.18)
            await hold('w',()=>modelQA.plane.walk.pose[0]>33.51)
          }
        }
        await steer(firstClass?Math.PI:-Math.PI/2,-.18)
        await hold('s',firstClass?()=>modelQA.plane.live.position.x>11.71:()=>modelQA.plane.live.position.y>1.17)
        await snap(id+'-outside')
        await hold('w',firstClass?()=>modelQA.plane.live.position.x<11.38:()=>modelQA.plane.live.position.y<.85)
        await page.waitForTimeout(190)
        await snap(id+'-returned')
        const route=await frame.evaluate(()=>{
          modelQA.walker.mark=-10000;modelQA.walker.sync()
          return location.hash.slice(1)
        })
        await open(route)
        const restored=await frame.evaluate(()=>modelQA.plane.walk?.room)
        assert.equal(restored,room,'Washroom link left the room')
        await snap(id+'-restored')
      }
    }
    if(id==='01-35'&&MOBILE){
      const {x,y,width:w,height:h}=await frame.locator('#walkPad').boundingBox()
      await page.mouse.move(x+w*.5,y+h*.5)
      await page.mouse.down()
      await page.mouse.move(x+w*.5,y+h*.2,{steps:4})
      try{await frame.waitForFunction(()=>modelQA.plane.live.position.x>53.84)}
      finally{await page.mouse.up()}
      assert.equal(await frame.evaluate(()=>modelQA.walker.stick[1]),0)
    }
    if(id==='01-35'&&TOUR){
      await hold('w',()=>modelQA.plane.walk.riding?.index===1)
      await frame.waitForFunction(()=>modelQA.plane.walk.deck===1&&!modelQA.plane.walk.riding,null,{timeout:25000})
      await snap(id+'-upper')
    }
    if(!washroom&&id!=='01-17'){
      await frame.locator('#leaveWalk').click()
      await frame.waitForFunction(k=>!modelQA.walker&&modelQA.plane.activeShot.id===k&&
        modelQA.plane.canvas.dataset.stream==='complete'&&!document.body.hasAttribute('aria-busy'),id)
      assert.ok(await frame.evaluate(()=>modelQA.plane.eyeline?.active))
    }
  }
  await fs.writeFile(path.join(out,'first-step.json'),JSON.stringify(report,null,2))
})
