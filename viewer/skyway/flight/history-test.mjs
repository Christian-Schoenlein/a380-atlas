// Browser Back between deep links must not cut directly from noon to night.
// Include a spelling the address bar normalizes (the default pane is 66).
import assert from 'node:assert/strict'
import {test,home} from '../qa.mjs'

await test(async({page})=>{
  const day='window/day/w123',night='window/night/w66'
  await page.goto(home+'?lang=en#'+day,{waitUntil:'domcontentloaded'})
  const settled=(id,bright)=>page.waitForFunction(([index,daytime])=>{
    const p=window.flightQA?.player,c=p?.stage.clock
    return p?.isReady&&p.view?.seat?.index===index&&!p.view.into&&!c.waiting&&!c.moving&&
      (daytime?c.light.sun.z>.7:c.light.sun.z<-.6)
  },[id,bright],{timeout:13000})
  await settled(123,true)
  await page.evaluate(()=>{
    let last=0
    window.framesSeen=[]
    function record(){
      const p=flightQA.player
      if(last!==p.frames){
        last=p.frames
        framesSeen.push([p.view.seat?.index,p.view.into?.seat?.index,p.view.mix,p.stage.clock.light.sun.z])
      }
      requestAnimationFrame(record)
    }
    record()
  })
  const check=async(old,index,daytime,reduced=false)=>{
    await settled(index,daytime)
    await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r()))))
    const rows=await page.evaluate(()=>framesSeen.splice(0))
    const blends=rows.filter(([a,b,m])=>a===old&&b===index&&m>.19&&m<.81)
    const dusk=rows.filter(row=>Math.abs(row[3])<.48)
    console.log(old,index,rows.length,'frames',blends.length,'pane blends',dusk.length,'intermediate sun angles')
    if(reduced){
      assert.equal(blends.length+dusk.length,0)
    }else{
      assert.ok(blends.length>=2)
      assert.ok(dusk.length>=2)
    }
    assert.equal(rows.at(-1)[0],index)
  }
  await page.evaluate(v=>{location.hash=v},night)
  await check(123,66,false)
  await page.goBack()
  await check(66,123,true)
  await page.evaluate(()=>flightQA.player.pause(true))
  await page.goForward()
  await check(123,66,false)
  await page.emulateMedia({reducedMotion:'reduce'})
  await page.goBack()
  await check(66,123,true,true)

  // Change to the other side when the incoming glass is first visible.
  // Read actual pixels on both sides of the interruption. The sky and
  // pane shaders leave several different texture units bound.
  await page.evaluate(()=>{location.hash='flight/day'})
  await page.waitForFunction(()=>flightQA.player.act==='flight'&&flightQA.player.isReady&&flightQA.player.view.view)
  await page.emulateMedia({reducedMotion:'no-preference'})
  await page.evaluate(()=>{
    const p=flightQA.player,s=p.stage,draw=s.draw,c=document.createElement('canvas')
    c.width=48;c.height=32
    const ctx=c.getContext('2d',{willReadFrequently:true})
    let prior,divert=false
    s.draw=(state,...args)=>{
      const result=draw(state,...args)
      if(!window.capture&&(state.into?.seat||state.handoff)){
        ctx.drawImage(s.renderer.domElement,0,0,c.width,c.height)
        const now=ctx.getImageData(0,0,c.width,c.height).data
        if(state.handoff&&prior){
          let delta=0
          for(let i=0;i<now.length;i++)delta+=Math.abs(now[i]-prior[i])
          window.capture={delta:delta/now.length,error:s.renderer.getContext().getError()}
        }
        prior=now
        if(!divert&&state.mix>.21){
          divert=true
          queueMicrotask(()=>{location.hash='window/day/w167'})
        }
      }
      return result
    }
    location.hash='window/day/w91'
  })
  await page.waitForFunction(()=>window.capture&&flightQA.player.view.seat?.index===167&&!flightQA.player.view.handoff,
    null,{timeout:12000})
  const {delta,error}=await page.evaluate(()=>window.capture)
  console.log('Interrupted approach, mean channel difference',delta)
  assert.equal(error,0)
  assert.ok(delta<15)
})
