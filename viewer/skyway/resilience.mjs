// Deliberate packet loss, unavailable WebGL, long decodes and native browser
// history around the experience. Exercise the shipped app without debug hooks.
import {test,home,MOBILE,REMOTE} from './qa.mjs'
import assert from 'node:assert/strict'
const {ONLY='',NOSCRIPT,CASE}=process.env
if(REMOTE&&ONLY!=='history')throw Error('Use the isolated fixture for request failures')
const boot=['app.js','*modules','air/cruise.jet','air/film.bin','*sections','model.js','Atlas/stream/catalogue.bin']
const cases=CASE?[CASE]:NOSCRIPT?['noscript']:ONLY==='boot'?boot:ONLY?[ONLY]:[...boot,'link','fallback','history','intro','interrupt','detail']
// Each failure starts in a fresh browser. WebKit can reuse a preloaded
// dependency even across page navigations within one context.
for(const scenario of cases)await test(async({page,shot,errors})=>{
  const faults=new Set()
  const missed=[]
  const exceptions=[]
  page.on('pageerror',e=>exceptions.push(String(e)))
  const blocked=new Map()
  if(!REMOTE)await page.route('https://a380.test/**',async route=>{
    const url=new URL(route.request().url()),id=url.pathname.slice(1)
    if(faults.has('*detail')&&id.startsWith('dawn/horizon/view-')&&!missed[0])faults.add(id)
    if(blocked.has(id))await blocked.get(id)
    if(faults.has(id)||faults.has('*modules')&&id.startsWith('code/chunk-')||faults.has('*sections')&&id.startsWith('code/sections-')){
      missed.push(id)
      return route.fulfill({status:503,body:'Offline'})
    }
    await route.fallback()
  })
  const restart=async hash=>{
    await page.goto('about:blank')
    await page.goto(home+(hash?'#'+hash:''))
  }
  page.setDefaultTimeout(7500)
  async function ready(id){
    await page.waitForFunction(id=>{
      const b=document.body
      return (location.hash.slice(1)||'home')===id&&b.dataset.ready&&!b.hasAttribute('aria-busy')&&
        document.getElementById('notice').hidden&&!document.querySelector('#directory').open
    },id,{timeout:22000})
  }
  const click=async selector=>page.locator(selector).first()[MOBILE?'tap':'click']()
  const notice=async()=>{
    await page.locator('#notice').waitFor({timeout:15500})
    const t=await page.locator('#reason').textContent()
    assert.ok(t.length>5)
    return t
  }
  const passed=tag=>{
    assert.deepEqual(exceptions,[])
    for(const error of errors)assert.match(error,/503|WebGL context|WebGLRenderer|webgl2|load resource/i)
    errors.length=0
    faults.clear()
    console.log(tag,missed.splice(0,missed.length))
  }
  try{
    if(NOSCRIPT){
      await restart()
      const a=page.locator('noscript a')
      await a.waitFor()
      await shot('noscript')
      assert.equal(await a.getAttribute('href'),'pdf/A380 Atlas.pdf?v=model-edges')
      return passed('direct illustrated edition')
    }
    if(scenario==='link'){
      // Reproduce slow asynchronous shader completion on the very first
      // canvas, even when the driver already has these shaders cached.
      await page.addInitScript(()=>{
        const gl=WebGL2RenderingContext.prototype
        const original=gl.getProgramParameter
        let first,until
        window.latePolls=0
        window.released=null
        gl.getProgramParameter=function(program,name){
          if(name===0x91B1&&(!first||this===first)){
            if(!first){
              first=this
              until=performance.now()+520
              if(first.getExtension('WEBGL_lose_context')){
                window.released=false
                first.canvas.addEventListener('webglcontextlost',()=>window.released=true,{once:true})
              }
            }
            if(performance.now()<until){window.latePolls++;return false}
          }
          return original.call(this,program,name)
        }
      })
      faults.add('air/film.bin')
      await restart()
      await notice()
      assert(missed.includes('air/film.bin'))
      faults.clear()
      await click('#retry')
      await ready('home')
      await page.waitForTimeout(600)
      await page.waitForFunction(()=>window.released!==false,null,{timeout:4000})
      const delayed=await page.evaluate(()=>window.latePolls)
      passed('failed download during shader compilation ('+delayed+' delayed checks)')
    }
    if(boot.includes(scenario)){
      const path=scenario
      const mode=path==='*sections'?'scan':path==='model.js'||path.includes('catalogue')?'model/25-15':'home'
      faults.add(path)
      await restart(mode==='home'?'':mode)
      await notice()
      assert.ok(missed.length>0)
      if(path==='app.js'||path==='air/cruise.jet')await shot('failed-'+(path==='app.js'?'startup':'geometry'))
      faults.clear()
      await click('#retry')
      await ready(mode)
      passed('recovered '+path)
    }
    if(scenario==='detail'){
      faults.add('*detail')
      await restart('model/02-01')
      await ready('model/02-01')
      await page.frameLocator('iframe').locator('#aircraft[data-stream="complete"]').waitFor({timeout:40000})
      assert.equal(missed.length,2)
      assert.equal(missed[0],missed[1])
      await shot('detail')
      passed('missing motion geometry, full detail fallback')
    }
    if(scenario==='fallback'){
      await page.addInitScript(()=>{
        if(location.protocol==='about:'||sessionStorage.getItem('disable-webgl')==='0')return
        const base=HTMLCanvasElement.prototype.getContext
        HTMLCanvasElement.prototype.getContext=function(name,...args){
          return name.startsWith('webgl')&&sessionStorage.getItem('disable-webgl')!=='0'?null:base.call(this,name,...args)
        }
      })
      await restart()
      assert.match(await notice(),/WebGL/)
      await shot('webgl')
      await click('#noGpu')
      await ready('gallery')
      await page.evaluate(()=>sessionStorage.setItem('disable-webgl','0'))
      await click('#back')
      await ready('home')
      passed('WebGL disabled, Gallery, restore')
    }
    if(scenario==='intro'){
      faults.add('story/rotation.m4a')
      faults.add('story/wire.bin')
      await restart()
      await ready('home')
      await click('#explore')
      await ready('tour')
      await page.waitForFunction(()=>/Turn on sound|Ton einschalten/.test(document.getElementById('sound').getAttribute('aria-label')))
      await click('#flight')
      await page.locator('#time').fill('21.1')
      await page.waitForFunction(()=>document.getElementById('time').valueAsNumber>21.5)
      assert(missed.includes('story/wire.bin')&&missed.includes('story/rotation.m4a'))
      assert(await page.locator('#score').evaluate(audio=>audio.paused))
      await shot('cutaway-fallback')
      await page.waitForFunction(()=>document.getElementById('time').valueAsNumber>24.15)
      await click('#flight')
      await click('#skip')
      await ready('flight')
      passed('missing score and wire data, uninterrupted cutaway into the cabin')
    }
    if(scenario==='history'){
      await restart()
      await ready('home')
      await click('#explore')
      await ready('tour')
      await click('#flight')
      await click('#skip')
      await ready('flight')
      await click('#menu')
      await click('#cards [data-view=tour]')
      await ready('tour')
      await click('#flight')
      await click('#skip')
      await ready('flight')
      await click('#back')
      await ready('home')
      await page.goForward()
      await ready('flight')
      await click('#menu')
      await page.goBack()
      await ready('flight')
      await click('#back')
      await ready('home')
      passed('intro replay and browser history')
      await page.emulateMedia({reducedMotion:'reduce'})
      await restart()
      await ready('home')
      await click('#explore')
      await ready('flight')
      await click('#back')
      await ready('home')
      passed('reduced motion')
      await page.emulateMedia({reducedMotion:'no-preference'})
    }
    if(scenario==='interrupt'){
      let release
      blocked.set('Atlas/stream/catalogue.bin',new Promise(r=>release=r))
      await restart()
      await ready('home')
      await click('#browse')
      const pending=page.waitForRequest(/catalogue\.bin/)
      await click('#cards [data-view="model/25-15"]')
      await pending
      await page.goBack()
      // The first Back belongs to the collection this view came from.
      // Its navigation must still work while the catalogue is stalled.
      await page.locator('#directory[open] #cards [data-view="model/25-15"]').first().waitFor()
      assert.equal(await page.evaluate(()=>history.state.menu),'highlights')
      await click('#cancel')
      await ready('home')
      release()
      blocked.clear()
      await page.waitForTimeout(380)
      assert.equal(await page.locator('iframe').count(),0)
      passed('back during model loading')
      blocked.set('air/cruise.jet',new Promise(r=>release=r))
      await restart()
      await page.evaluate(()=>location.hash='gallery')
      await ready('gallery')
      release()
      blocked.clear()
      await page.waitForTimeout(440)
      await ready('gallery')
      await click('#back')
      await ready('home')
      passed('navigate during startup')
    }
  }catch(error){
    console.error('State',page.url(),await page.evaluate(()=>[document.body.dataset.view,document.body.dataset.ready,
      document.getElementById('notice')?.innerText,history.state]),missed)
    await shot('failed')
    throw error
  }
},NOSCRIPT?{javaScriptEnabled:false}:{})
