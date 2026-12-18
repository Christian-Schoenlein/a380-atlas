// Verify the audio that reaches Web Audio's output during an actual tour.
// The test page alone has a recording tap. No microphone or QA build.
import assert from 'node:assert/strict'
import {test,home,MOBILE,WEBKIT} from '../qa.mjs'

await test(async({page,width,height})=>{
  const tracks=[]
  const click=q=>page.locator(q)[MOBILE?'tap':'click']()
  const ready=v=>page.waitForSelector('[data-ready="'+v+'"]:not([data-boot])')
  const wait=fn=>page.waitForFunction(fn)
  const reveal=async()=>{
    await page.locator('#flight')[MOBILE?'tap':'click']({position:{x:width/2,y:height/2}})
    await page.locator('#transport.visible').waitFor()
  }
  const session=()=>page.evaluate(()=>navigator.audioSession.type)
  const hearing=async()=>{
    await wait(()=>window.mix?.live===1&&mix.ctx.state==='running')
    assert.equal(await session(),'playback')
  }
  // The ended event for a stopped node can wait until the context resumes.
  const quiet=async()=>{
    await wait(()=>mix.ctx.state==='suspended')
    assert.equal(await session(),initial)
  }
  page.setDefaultTimeout(20000)
  page.on('request',req=>{
    const url=new URL(req.url())
    if(/\.(m4a|mp4)$/.test(url.pathname))tracks.push(url.pathname)
  })
  // Force a cold start, then withhold a mesh well beyond the first edit.
  for(const [key,ms] of [['cruise.jet',1700],['bank.jet',1600],['ribs.jet',6000]]){
    await page.route(url=>url.pathname==='/air/'+key,async route=>{
      await new Promise(resolve=>setTimeout(resolve,ms))
      await route.fallback()
    })
  }
  await page.addInitScript(()=>{
    // Use WebKit's real session. Exercise restoration of a different
    // starting mode in browsers that don't expose the API.
    if(!navigator.audioSession)Object.defineProperty(navigator,'audioSession',{value:{type:'ambient'}})
    window.initialSession=navigator.audioSession.type
    const connect=AudioNode.prototype.connect
    AudioNode.prototype.connect=function(node,...args){
      const ctx=this.context
      if(node!==ctx.destination)return connect.call(this,node,...args)
      if(!window.mix){
        const tap=ctx.createScriptProcessor(1024,2,2)
        const m=window.mix={ctx,tap,live:0,count:0,levels:[],buffers:0}
        // Count silent render blocks across the crossfade, including any
        // holes caused by pausing a source a beat too early.
        tap.onaudioprocess=e=>{
          const x=e.inputBuffer.getChannelData(0)
          m.levels.push(x.some(v=>Math.abs(v)>.0001))
          if(!document.getElementById('buffer').hidden)m.buffers++
        }
        connect.call(tap,node)
      }
      return connect.call(this,mix.tap)
    }
    const make=AudioContext.prototype.createBufferSource
    AudioContext.prototype.createBufferSource=function(...args){
      const node=make.apply(this,args),start=node.start
      node.start=function(...args){
        mix.live++
        mix.count++
        node.addEventListener('ended',()=>mix.live--,{once:true})
        return start.apply(this,args)
      }
      return node
    }
  })
  await page.goto(home+'?lang=en',{waitUntil:'domcontentloaded'})
  await ready('home')
  const initial=await page.evaluate(()=>window.initialSession)
  assert.equal(await session(),initial)
  assert.deepEqual(tracks,[])
  await click('#explore')
  await ready('tour')
  await hearing()
  await wait(()=>mix.count>=2&&document.getElementById('time').valueAsNumber>5.8)
  const {levels,buffers}=await page.evaluate(()=>({levels:mix.levels,buffers:mix.buffers}))
  assert(levels.length>180,'Missing audio samples')
  assert(!levels.slice(levels.indexOf(true)).includes(false),'Silent block during the transition')
  assert.equal(buffers,0)
  assert.deepEqual(tracks,['/story/rotation-opening.m4a','/story/rotation.m4a'])
  await reveal()
  await click('#sound')
  await quiet()
  await click('#sound')
  await hearing()
  await reveal()
  await click('#play')
  await quiet()
  await page.locator('#time').fill('12')
  await click('#play')
  await hearing()
  await wait(()=>document.getElementById('time').valueAsNumber>12.2)
  await page.keyboard.press('m')
  await page.waitForSelector('#directory[open]')
  await quiet()
  await click('#cancel')
  await hearing()
  await reveal()
  await click('#skip')
  await ready('flight')
  await quiet()
  await click('#back')
  await ready('home')
  await click('#explore')
  await ready('tour')
  await hearing()
  await reveal()
  await page.locator('#time').fill('39.3')
  await ready('flight')
  await hearing()
  await quiet()
  assert.equal(tracks.length,2,'Replayed audio should already be resident')
  console.log(WEBKIT?'WebKit':'Chromium',levels.length,'blocks, uninterrupted score, mute, pause, seek, menu, skip, replay and final chord passed')
})
