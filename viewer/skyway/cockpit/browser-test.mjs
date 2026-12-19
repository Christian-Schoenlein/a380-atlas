// Run against the local or published Flight 7 build via ../qa.mjs. This uses
// the same click/touch targets as a visitor. Extra checks on TEST=1 builds
// read instrument state, but no action manipulates state or advances the clock.
import assert from 'node:assert/strict'
import {test,home,MOBILE} from '../qa.mjs'
import {flightDeckAudio} from './sounds.js'
const de=!!process.env.GERMAN
await test(async({page,shot,width,height})=>{
  const sounds=[]
  page.on('response',r=>{
    if(r.url()===new URL(flightDeckAudio,home).href)sounds.push(r.status())
  })
  const wait=ms=>page.waitForTimeout(ms)
  page.setDefaultTimeout(7000)
  const frame=page.frameLocator('iframe')
  const host=frame.locator('#flightDeck')
  const $=q=>host.locator(q)
  const click=locator=>locator.first()[MOBILE?'tap':'click']()
  const tap=q=>click($(q))
  const visible=(q,timeout=8500)=>$(q).waitFor({state:'visible',timeout})
  const entry=frame.locator('button.flyDeck')
  const option=key=>tap('[data-option="'+key+'"]')
  const cold=async()=>{
    await visible('#ring[data-target="ext1"]',57000)
    assert.equal(await host.getAttribute('data-mode'),'guided')
    assert.equal(await $('button#mode').innerText(),de?'Geführter Start':'Guided start')
  }
  async function checkLayout(){
    const problems=await host.evaluate(h=>{
      const r=h.shadowRoot
      const broken=[...r.querySelectorAll('button:not(.point):not(.jump),output')].filter(o=>{
        const {left,right,top,bottom,width}=o.getBoundingClientRect()
        if(!width||o.closest('#menu'))return false
        return left<-.5||right>innerWidth+.5||top<-.5||bottom>innerHeight+.5
      })
      const leaked=/<svg|undefined|NaN|\[object /.test(r.querySelector('#free').textContent)
      return [leaked,...broken.map(o=>o.id||o.className)]
    })
    assert.deepEqual(problems,[false])
  }
  async function station(i,name){
    await tap('#section'+i)
    await option(name)
    await wait(1450)
    assert.equal(await host.getAttribute('data-view'),name)
    await checkLayout()
  }
  async function poke(id,which=0){
    const button=$('[data-control="'+id+'"]').nth(which)
    await button.waitFor({state:'visible'})
    const b=await button.boundingBox()
    const dot=await button.evaluate(el=>parseFloat(getComputedStyle(el).getPropertyValue('--offset'))||0)
    const x=b.x+b.width/2+dot,y=b.y+b.height/2-dot
    assert.ok(x>0&&x<width&&y>0&&y<height,id+' target')
    if(MOBILE)await page.touchscreen.tap(x,y)
    else await page.mouse.click(x,y)
    await wait(102)
  }
  const metrics=()=>host.evaluate(()=>{
    const data=window.modelQA?.cockpit
    return data?JSON.parse(JSON.stringify(data.session.state)):null
  })
  async function checkDisplay(){
    // Sample a native first frame from the middle of the flight bag.
    // A mobile depth-prepass mismatch let the much brighter sky show
    // through its glass, then progressive AA concealed most of the hole.
    const sample=await host.evaluate(()=>{
      const stage=window.modelQA?.cockpit?.api?.stage
      if(!stage)return null
      const canvas=document.createElement('canvas')
      canvas.width=96;canvas.height=64
      const c=canvas.getContext('2d')
      const source=stage.canvas,w=source.width,h=source.height
      const span=Math.min(w,h)*.47
      stage.draw()
      c.drawImage(source,(w-span)*.5,h*.5-span*.28,span,span*.56,0,0,96,64)
      const pixels=c.getImageData(0,0,96,64).data
      let n=0,ink=0
      for(let i=0;i<pixels.length;i+=4){
        if(pixels[i+2]<85)n++
        if(pixels[i+1]>138)ink++
      }
      return {dark:n/6144,ink}
    })
    if(sample)assert.ok(sample.dark>.68&&sample.ink>8,JSON.stringify(sample))
  }
  const menu=()=>click(page.locator('#menu'))
  const dismiss=()=>click(page.locator('#cancel'))
  async function pause(){
    await menu()
    await page.locator('#directory[open]').waitFor()
    await wait(270)
    const a=await metrics()
    await wait(450)
    if(a)assert.equal((await metrics()).time,a.time)
    await dismiss()
    await wait(510)
    if(a)assert.ok((await metrics()).time>a.time)
  }
  try{
    await page.goto(home+(de?'?lang=de':'?lang=en')+'#model/25-15',{waitUntil:'domcontentloaded'})
    await entry.waitFor({timeout:56000})
    assert.equal(await entry.innerText(),de?'Triebwerke starten':'Start engines')
    assert.deepEqual(sounds,[],'Cockpit audio fetched before entering the simulation')
    await shot('entry')
    await click(entry)
    await cold()
    assert.equal(new URL(page.url()).hash,'#cockpit')
    await checkLayout()
    await shot('cold')
    await tap('#audio')
    assert.equal(await $('#audio').getAttribute('aria-pressed'),'false')
    await tap('#audio')
    const actions=['ext1','apu','start','bleed','beacon','mode','eng1','eng2','eng3','eng4','normal']
    for(const [index,id] of actions.entries()){
      await visible('#ring[data-target="'+id+'"]',19500)
      await checkLayout()
      const box=await $('#ring').boundingBox()
      assert.ok(box.width>=43&&box.height>=43)
      assert.equal(await $('#ordinal').innerText(),String(index+1).padStart(2,'0'))
      if(id==='eng1'||id==='normal')await shot(id)
      await tap(index%4===1?'#prompt':'#ring')
      if(id==='start'||id==='eng2'||id==='eng4'){
        await wait(3050)
        assert.equal(await host.getAttribute('data-step'),id==='start'?'apuWait':'spooling')
        await checkLayout()
        await shot(id+'-spooling')
        if(id==='start')await pause()
      }
    }
    await visible('#free')
    await wait(1720)
    assert.equal(await host.getAttribute('data-mode'),'free')
    assert.ok((await $('#notice').innerText()).includes(de?'Alle vier':'All four'))
    await checkLayout()
    assert.deepEqual(sounds,[200],'Cockpit should load the sound bank once')
    await shot('ready')
    const atIdle=await metrics()
    if(atIdle)assert.ok(atIdle.engines.every(e=>e.phase==='run'&&e.n1>20&&e.n1<22))
    await station(2,'thrust')
    await tap('#inc')
    await tap('#inc')
    await wait(1200)
    assert.equal(await $('#value').innerText(),'10%')
    await shot('thrust')
    const speeds=await $('#rpm b').allTextContents()
    assert.ok(speeds.length===4&&speeds.every(v=>Number(v)>24))
    await poke('thrust2')
    assert.equal(await $('#value').innerText(),'35%')
    if(!MOBILE){
      const lever=await $('[data-control="thrust2"]').boundingBox()
      const x=lever.x+lever.width/2,y=lever.y+lever.height/2
      await page.mouse.move(x,y)
      await page.mouse.down()
      await page.mouse.move(x,y-48,{steps:10})
      await page.mouse.up()
      assert.ok(parseInt(await $('#value').innerText(),10)>35)
      const moved=await metrics()
      if(moved){
        assert.ok(moved.engines[1].thrust>.35)
        assert.deepEqual(moved.engines.map(e=>e.thrust).filter((_,i)=>i!==1),[.1,.1,.1])
      }
    }
    await tap('#link')
    await tap('#link')
    assert.equal(await $('#value').innerText(),'0%')
    await station(0,'fcu')
    await poke('hdg')
    assert.equal(await $('#value').innerText(),'251°')
    await tap('#dec')
    assert.equal(await $('#value').innerText(),'250°')
    await $('#slider').press('ArrowRight')
    assert.equal(await $('#value').innerText(),'251°')
    await station(2,'radio')
    for(const c of ['select2','1','2','2','7','5','0','swap2'])await poke('radio:'+c)
    const tuned=await metrics()
    if(tuned)assert.equal(tuned.radio.active[1],'122.750')
    assert.ok((await $('#notice').innerText()).includes('132.375'))
    await shot('radio')
    await station(2,'ecam')
    await poke('sd:HYD')
    await poke('sd:HYD')
    assert.equal(await $('#notice svg').count(),1,'Repeated selections keep one navigation arrow')
    await tap('#notice')
    await wait(1420)
    assert.equal(await host.getAttribute('data-view'),'system')
    if(tuned)assert.equal((await metrics()).page,'HYD')
    await shot('hydraulics')
    await poke('nextPage')
    assert.equal(await $('#notice').innerText(),'PRESS')
    if(tuned){
      // The centre marker used to be the only tap target on this large
      // screen. Verify the upper left glass and the bezel immediately beside it.
      for(const [u,expected] of [[-117,'PRESS'],[-70,'COND']]){
        const [x,y]=await host.evaluate((_,u)=>{
          const {api,controls}=modelQA.cockpit
          const screen=controls.find(c=>c.kind==='screen')
          const p=screen.p(u,86,screen.z).project(api.stage.live)
          return [(1+p.x)*api.stage.width*.5,(1-p.y)*api.stage.height*.5]
        },u)
        const box=await page.locator('iframe').boundingBox()
        assert.ok(x>0&&x<box.width&&y>0&&y<box.height,JSON.stringify({x,y,box}))
        if(MOBILE)await page.touchscreen.tap(x+box.x,y+box.y)
        else await page.mouse.click(x+box.x,y+box.y)
        assert.equal((await metrics()).page,expected)
      }
    }
    await station(0,'ois')
    await poke('bag:FLIGHT')
    assert.equal(await $('[data-control="bag:FLIGHT"]').getAttribute('aria-pressed'),'true')
    await checkDisplay()
    await poke('bag:AIRPORT')
    await tap('#notice')
    await wait(1450)
    assert.equal(await host.getAttribute('data-view'),'airport')
    await poke('map:STAND')
    if(tuned)assert.equal((await metrics()).airport,'STAND')
    await station(0,'efis')
    await poke('nd:WX')
    assert.ok((await $('#notice').innerText()).includes(de?'Wetterradar':'Weather radar'))
    await poke('nd:TERR')
    assert.equal(await $('[data-control="nd:WX"]').getAttribute('aria-pressed'),'false')
    await tap('#notice')
    await wait(1450)
    assert.equal(await host.getAttribute('data-view'),'pilots')
    if(tuned)assert.equal((await metrics()).layers.TERR,true)
    await tap('#mode')
    await option('center')
    if(tuned)assert.equal(await host.evaluate(()=>modelQA.cockpit.api.rig.detail),'ND')
    await station(1,'lights')
    await poke('landingR')
    if(tuned)assert.ok((await metrics()).landingR&&!(await metrics()).landing)
    await tap('#notice')
    await wait(1450)
    assert.equal(await host.getAttribute('data-view'),'captain')
    if(tuned)assert.ok(await host.evaluate(()=>modelQA.cockpit.api.stage.live.position.y>0))
    await station(1,'interior')
    await poke('lampTest')
    await poke('lampTest')
    await poke('washer')
    assert.ok((await $('#notice').innerText()).includes(de?'Scheibenwäsche':'Windscreen wash'))
    await tap('#notice')
    await wait(1450)
    assert.equal(await host.getAttribute('data-view'),'captain')
    if(tuned)assert.ok((await metrics()).wash>0&&!(await metrics()).lampTest)
    await station(2,'engines')
    await poke('eng1')
    await wait(825)
    assert.ok(Number(await $('#n1-0').innerText())<16)
    await poke('eng1')
    assert.ok((await $('#notice').innerText()).includes(de?'Zündung':'ignition'))
    await tap('#mode')
    await option('change')
    await visible('#ring[data-target=mode]')
    await tap('#mode')
    await option('restart')
    await option('yes')
    await cold()
    const fresh=await metrics()
    if(fresh)assert.ok(!fresh.power&&fresh.engines.every(e=>!e.master&&e.n1===0))
    await tap('#mode')
    await option('change')
    await visible('[data-control="ext4"]')
    assert.equal(await $('[data-control]').count(),await $('[data-control]:visible').count())
    await tap('#section0')
    await $('#canvas')[MOBILE?'tap':'click']({position:{x:28,y:height/2}})
    assert.ok(await $('#menu').isHidden())
    const stillCold=await metrics()
    if(stillCold)assert.ok(!stillCold.power)
    await click(page.locator('#back'))
    await entry.waitFor({timeout:18000})
    assert.equal(new URL(page.url()).hash,'#model/25-15')
    assert.equal(await host.count(),0)
    await shot('restored')
    await menu()
    await click(page.locator('#tabs [value=cabin]'))
    const feature=page.locator('#cards a').first()
    assert.equal(await feature.getAttribute('href'),'#cockpit')
    assert.equal(await feature.locator('strong').innerText(),de?'Interaktives Cockpit':'Interactive cockpit')
    assert.equal(await feature.locator('span').innerText(),de?'Triebwerke starten':'Start engines')
    await feature.locator('img').evaluate(img=>img.decode())
    await wait(400)
    const card=await feature.boundingBox()
    const grid=await page.locator('#cards').boundingBox()
    assert.ok(Math.abs(card.width-grid.width)<1&&card.y+card.height<=height)
    await shot('inside')
    await click(feature)
    await cold()
    await click(page.locator('#back'))
    await page.locator('#directory[open]').waitFor()
    assert.equal(await page.locator('#cards a:focus').getAttribute('href'),'#cockpit')
    await dismiss()
    await entry.waitFor({timeout:18000})
    console.log('Passed',de?'DE':'EN',width,height,actions.length,'actions, pause, power, N1',speeds,
      'radio, ECAM, flight bag, airport map, navigation display, lights, wash, cut-out, guided recovery, reset, navigation')
  }catch(error){
    await shot('failure').catch(()=>{})
    console.error(await host.evaluate(h=>[h.dataset.mode,h.dataset.step,h.dataset.view,h.shadowRoot.querySelector('#notice').innerText]).catch(()=>null))
    throw error
  }
})
