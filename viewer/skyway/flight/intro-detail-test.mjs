// Run with TEST=1 on the real Explore path, including a stalled import and
// a missing reflection. None of the enhancements may be needed on Home.
import assert from 'node:assert/strict'
import {test,home,MOBILE} from '../qa.mjs'
import {gust} from './gust.js'
import {Vector3} from 'three'

const deck=/\/code\/flight-deck-[\w-]+\.js/
const glass='**/air/cabin-glass.webp*'
const original='details/cockpit-0.webp'

const ready=(page,mode)=>page.waitForFunction(mode=>document.body.dataset.ready===mode&&
  !document.body.hasAttribute('aria-busy')&&window.flightQA?.player?.stage,mode)

async function replay(page){
  await page.evaluate(()=>location.hash='tour')
  await ready(page,'tour')
  await page.evaluate(()=>flightQA.player.pause(true))
}

async function enter(page){
  await page.emulateMedia({reducedMotion:'no-preference'})
  await page.goto(home+'?lang=en',{waitUntil:'domcontentloaded'})
  await ready(page,'home')
  assert.deepEqual(await page.evaluate(()=>performance.getEntriesByType('resource')
    .map(r=>r.name).filter(url=>/flight-deck-|cabin-glass|details\/cockpit/.test(url))),[])
  await page.locator('#explore')[MOBILE?'tap':'click']()
  await ready(page,'tour')
  await page.evaluate(()=>{
    flightQA.player.pause(true)
    window.pane=()=>flightQA.player.stage.subject.parent.getObjectByName('Scratch pane').material.uniforms
  })
}

async function seek(page,t){
  const frame=await page.evaluate(t=>{const p=flightQA.player;p.seek(t);return p.frames},t)
  const detail=t<18.75?'cockpit':t<37.5?'window':null
  await page.waitForFunction(([t,frame,detail])=>{
    const p=flightQA.player
    return p.frames>frame&&p.isReady&&p.paused&&p.playhead===t&&
      (p.view.detail??null)===detail&&(!detail||p.loaded.includes(detail))
  },[t,frame,detail])
}

async function cruise(page){
  return page.evaluate(()=>{
    const p=flightQA.player,group=p.stage.resources.cockpit.group
    const lcd=group.children.find(m=>m.material.uniforms?.ink.value===16)
    const readout=group.children.find(m=>m.material.map?.isCanvasTexture)
    const map=lcd.material.uniforms.artwork.value
    return {visible:group.visible,generated:!!map.isCanvasTexture,strip:!!readout,
      valid:map.image.width>0&&map.image.height>0,error:p.stage.renderer.getContext().getError()}
  })
}

await test(async({page,requests})=>{
  let release,loads=0
  const pending=new Promise(resolve=>{release=resolve})
  await page.route(glass,async route=>{loads++;await pending;await route.fallback()})
  await enter(page)
  await seek(page,17.35)
  assert.deepEqual(await cruise(page),{visible:true,generated:true,strip:true,valid:true,error:0})
  assert(!requests.some(r=>r.name===original))
  assert(requests.some(r=>deck.test('/'+r.name)))
  await seek(page,35.6)
  // The aisle loads first and all six interiors use its GPU textures.
  const surfaces=await page.evaluate(()=>{
    const r=flightQA.player.stage.resources
    const textures=['aisle','galley','cargo','crew','washroom','cabin']
      .map(key=>r[key].group.children[0].material.uniforms)
    return ['substrate','wool'].map(key=>{
      const maps=textures.map(t=>t[key].value)
      return [new Set(maps).size,maps[0].image.data.length]
    })
  })
  assert.deepEqual(surfaces,[[1,48**3],[1,256**2*4]])
  assert(!requests.some(r=>r.name.startsWith('details/surface-')))
  assert.equal(await page.evaluate(()=>pane().cabinView.value),null)
  release()
  // The new reflection needs several draws to settle even while paused.
  await page.waitForFunction(()=>pane().cabinLight.value===1)
  const visible=await page.evaluate(()=>{
    const {stage,view}=flightQA.player
    const tree=stage.subject.parent,outer=tree.getObjectByName('Pressure pane').material.uniforms
    const {renderer,camera}=stage,gl=renderer.getContext()
    const w=gl.drawingBufferWidth,h=gl.drawingBufferHeight
    stage.draw(view,9,{held:true})
    function render(amount){
      pane().cabinLight.value=amount
      renderer.render(tree,camera)
      const pixels=new Uint8Array(w*h*4)
      gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,pixels)
      return pixels
    }
    const a=render(0),b=render(1)
    let seen=0,bright=0
    for(let i=0;i<a.length;i+=4){
      const d=Math.max(Math.abs(a[i]-b[i]),Math.abs(a[i+1]-b[i+1]),Math.abs(a[i+2]-b[i+2]))
      if(d>1)seen++
      if(d>64)bright++
    }
    return {seen:seen/(w*h),bright:bright/(w*h),shared:pane().cabinView.value===outer.cabinView.value,
      rows:[pane().cabinRow.value,outer.cabinRow.value],error:gl.getError()}
  })
  assert.deepEqual(visible.rows,[2,2])
  assert(visible.shared&&visible.seen>.01&&visible.bright<.002)
  assert.equal(visible.error,0)
  const read=()=>page.evaluate(()=>{
    const {stage,view}=flightQA.player
    const skin=stage.subject.getObjectByName('capL').children[0].material.uniforms
    const lamps=stage.subject.parent.children.find(m=>m.material?.uniforms?.aerial).material.uniforms
    return {flex:skin.gust.value.toArray(),shared:skin.gust.value.equals(lamps.gust.value),
      light:lamps.power.value,pulse:lamps.pulse.value.y,mask:skin.byWindow.value,sky:stage.clock.custom,
      eye:stage.camera.position.toArray(),seat:!!view.seat}
  })
  let first
  for(const t of [34.2,36.3,38.2,34.2]){
    await seek(page,t)
    const shot=await read(),window=t<37.5
    const expected=new Vector3()
    gust(expected,t,window?-1:0,0,0,0)
    assert.deepEqual(shot.flex,expected.toArray())
    assert.equal(shot.mask,Number(window))
    assert(shot.shared&&!shot.seat&&shot.sky===0)
    if(t===34.2){
      if(first)assert.deepEqual(shot,first)
      first=shot
    }
  }
  // A starboard seat in a storm must not carry a mirrored camera, rain
  // or extra spanwise motion into a replay of the scripted port glide.
  await page.evaluate(()=>location.hash='window/night/storm/w167')
  await page.waitForFunction(()=>document.body.dataset.ready==='window'&&
    flightQA.player.view.seat?.index===167&&pane().weather.value.y===1)
  await replay(page)
  await seek(page,34.2)
  assert.deepEqual(await read(),first)
  assert.deepEqual(await page.evaluate(()=>pane().weather.value.toArray()),[0,0,0,0])
  await page.emulateMedia({reducedMotion:'reduce'})
  await page.waitForFunction(()=>matchMedia('(prefers-reduced-motion: reduce)').matches)
  await seek(page,35.9)
  const quiet=await read()
  assert.deepEqual(quiet.flex,[0,0,0])
  assert.equal(quiet.light,0)
  assert.equal(loads,1)
  console.log('Cruise, late reflection, repeat seeks, wing and reduced motion passed',visible)
})

for(const failure of ['network','canvas'])await test(async({page,requests})=>{
  let release
  const pending=new Promise(resolve=>{release=resolve})
  if(failure==='network')await page.route(deck,async route=>{await pending;await route.fallback()})
  else await page.addInitScript(()=>{
    const context=HTMLCanvasElement.prototype.getContext
    HTMLCanvasElement.prototype.getContext=function(type,...args){
      if(type==='2d'&&this.width===1536&&this.height===1476)return null
      return context.call(this,type,...args)
    }
  })
  let loads=0,offline=true
  await page.route(glass,route=>{
    loads++
    return offline?route.fulfill({contentType:'image/webp',body:'truncated'}):route.fallback()
  })
  await enter(page)
  await seek(page,17.35)
  release()
  assert.deepEqual(await cruise(page),{visible:true,generated:false,strip:false,valid:true,error:0})
  assert.equal(requests.filter(r=>r.name===original).length,1)
  await seek(page,35.6)
  assert.deepEqual(await page.evaluate(()=>[pane().cabinView.value,pane().cabinRow.value,
    flightQA.player.stage.renderer.getContext().getError()]),[null,-1,0])
  await seek(page,39.6)
  assert.equal(await page.evaluate(()=>flightQA.player.stage.resources.window.group.visible),false)
  await page.evaluate(()=>location.hash='flight')
  await ready(page,'flight')
  assert.equal(loads,1)
  offline=false
  await replay(page)
  await seek(page,35.6)
  await page.waitForFunction(()=>pane().cabinLight.value===1)
  assert.equal(loads,2)
  console.log(failure,'fallback, missing glass and recovery on replay passed')
})
