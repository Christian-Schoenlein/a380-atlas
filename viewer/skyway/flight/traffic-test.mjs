// TEST=1 build, optionally WEBKIT=1 MOBILE=1 SIZE=430x716 DPR=3.
import assert from 'node:assert/strict'
import {test,home} from '../qa.mjs'

await test(async({page,device})=>{
  await page.emulateMedia({reducedMotion:'reduce'})
  let loads=0
  page.on('request',r=>{if(r.url().includes('traffic.bin'))loads++})
  const take=async(sky,tag)=>{
    await page.goto(home+'?roads='+tag+'#flight/'+sky,{waitUntil:'domcontentloaded'})
    await page.waitForFunction(()=>document.body.dataset.ready==='flight'&&
      !document.body.hasAttribute('aria-busy')&&window.flightQA?.player?.stage.clock.custom===1)
  }

  await take('day','sun')
  assert.equal(loads,1,'One path atlas for the pavement and the traffic')
  await device()
  const day=await page.evaluate(()=>{
    const {subject}=flightQA.player.stage
    const list=subject.parent.children
    const road=list.find(o=>o.name==='Approach roads')
    const cars=list.find(o=>o.name==='Highway traffic')
    return {roads:road.visible&&road.geometry.index.count/3,
      cars:cars.visible&&cars.geometry.attributes.position.count,
      sameLayer:road.material.uniforms.routeMap.value===cars.material.uniforms.routeMap.value}
  })
  console.log('Daylight',day)
  assert.ok(day.sameLayer&&day.roads>50000&&day.cars>3000)

  // Unavailable optional routes must leave a playable night sky.
  const path='**/air/traffic.bin*'
  await page.route(path,r=>r.fulfill({contentType:'application/octet-stream',body:'truncated'}))
  await take('night','fallback')
  await page.waitForFunction(()=>flightQA.player.stage.subject.parent.children.some(
    o=>o.visible&&o.renderOrder===10002))
  assert.equal(loads,2)
  assert.ok(await page.evaluate(()=>!flightQA.player.stage.subject.parent.children.some(
    o=>o.renderOrder===10005||o.name==='Approach roads')))
  await page.unroute(path)

  await take('night','lights')
  await page.waitForFunction(()=>flightQA.player.stage.subject.parent.children.some(
    o=>o.visible&&o.renderOrder===10005&&o.material.uniforms.localMaps.value.x===1))
  const result=await page.evaluate(async()=>{
    const player=flightQA.player
    const {renderer,camera,subject}=player.stage,scene=subject.parent
    player.manipulate(0,.69/3.48)
    await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))
    const cars=scene.children.find(o=>o.renderOrder===10005)
    const gl=renderer.getContext(),w=gl.drawingBufferWidth,h=gl.drawingBufferHeight
    const u=cars.material.uniforms
    const frame=t=>{
      u.time.value=t
      renderer.render(scene,camera)
      const rgba=new Uint8Array(4*w*h)
      gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,rgba)
      return rgba
    }
    // Render the actual aircraft without its translucent vapour and
    // additive strobe sprites, which otherwise write to the alpha mask.
    renderer.setClearColor(0,0)
    for(const o of scene.children)o.visible=o===subject
    const aircraft=frame(0)
    cars.visible=true
    const withLights=frame(0)

    // Hold chart and view fixed. Compare individual moving emitters
    // against black, independent of the static street and porch lights.
    for(const o of scene.children)o.visible=o===cars
    renderer.setClearColor(0,1)
    const a=frame(0),b=frame(.6),paused=frame(0)
    let red=0,white=0,lit=0,moved=0,flicker=0,blocked=0,bleed=0
    for(let i=0;i<a.length;i+=4){
      if(a[i]>a[i+2]+26)red++
      if(a[i+2]>a[i]+12)white++
      if(a[i]+a[i+2]>32){
        lit++
        if(aircraft[i+3]===255){
          blocked++
          if(aircraft[i]!==withLights[i]||aircraft[i+2]!==withLights[i+2])bleed++
        }
      }
      if(Math.abs(a[i]-b[i])+Math.abs(a[i+2]-b[i+2])>30)moved++
      if(a[i]!==paused[i]||a[i+2]!==paused[i+2])flicker++
    }
    return {red,white,lit,moved,flicker,blocked,bleed,pixels:w*h,error:gl.getError()}
  })
  console.log(result)
  assert.equal(result.error,0)
  assert.ok(result.blocked>0)
  assert.equal(result.bleed,0,'Headlights visible through the aircraft')
  assert.equal(result.flicker,0,'Same time must reproduce the same light field')
  assert.ok(result.white>0&&result.red>0,'Missing headlamps or tail lamps')
  assert.ok(result.lit<.04*result.pixels,'Traffic should remain sparse')
  assert.ok(result.moved>.2*result.lit,'Cars should move independently of the aircraft')
})
