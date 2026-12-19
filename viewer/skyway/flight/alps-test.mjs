// Run against a TEST=1 build, including WEBKIT=1 MOBILE=1 SIZE=430x716 DPR=3.
import assert from 'node:assert/strict'
import {test,home} from '../qa.mjs'

await test(async({page,device})=>{
  await page.emulateMedia({reducedMotion:'reduce'})
  const take=async(mode,route,tag)=>{
    await page.goto(home+'?alpine='+tag+'#'+route,{waitUntil:'domcontentloaded'})
    await page.waitForFunction(mode=>document.body.dataset.ready===mode&&
      !document.body.hasAttribute('aria-busy')&&window.flightQA?.player?.stage.clock.views.alpine===1,mode)
  }

  // An incomplete optional survey must never hold up the mountains.
  const worker='**/air/alps-worker.js*',layer='**/air/bossons.webp*'
  let workers=0,loads=0
  await page.route(worker,r=>{
    workers++
    return r.fulfill({contentType:'text/javascript',body:'onmessage=()=>postMessage(null)'})
  })
  await page.route(layer,r=>{
    loads++
    return r.fulfill({contentType:'image/webp',body:'truncated'})
  })
  const lots='**/air/chalets.bin*'
  const response=page.waitForResponse(r=>r.url().includes('chalets.bin'))
  await page.route(lots,r=>r.fulfill({contentType:'application/octet-stream',body:'truncated'}))
  await take('flight','flight/alpenglow','fallback')
  await response
  await page.unroute(lots)
  await page.unroute(worker)
  await page.unroute(layer)
  assert.equal(workers,1)
  assert.equal(loads,1)
  assert.ok(await page.evaluate(()=>flightQA.player.stage.subject.parent.children.some(
    o=>o.visible&&o.renderOrder===10001&&o.material.uniforms.villages.value===0&&o.material.uniforms.surveyed.value===0)))
  await device()

  // A truncated route file must fail independently of the terrain,
  // then recover when the flight comes back to the valley at night.
  let attempts=0
  await page.route('**/air/arve.bin*',request=>++attempts===1?
    request.fulfill({contentType:'application/octet-stream',body:'truncated map'}):request.fallback())
  await take('flight','flight/day/alpenglow','noon')
  assert.equal(attempts,0)
  const switchTo=async hash=>{
    await page.evaluate(hash=>{location.hash=hash},hash)
    await page.waitForFunction(hash=>{
      const stage=flightQA.player.stage
      return !stage.clock.waiting&&!document.body.hasAttribute('aria-busy')&&
        (hash.includes('day')?stage.clock.views.ridge.day:stage.clock.views.ridge.night)===1
    },hash)
  }
  await switchTo('flight/night/alpenglow')
  assert.equal(attempts,1)
  await switchTo('flight/day/alpenglow')
  await switchTo('flight/night/alpenglow')
  await page.waitForFunction(()=>flightQA.player.stage.subject.parent.children.some(
    o=>o.name==='Arve valley roads'&&o.visible))
  assert.equal(attempts,2)
  const {lamps,traffic}=await page.evaluate(()=>{
    const {clock,subject}=flightQA.player.stage,ridge=clock.views.ridge
    const lights=subject.parent.children.find(o=>o.name==='Arve valley roads')
    const {position,beam}=lights.geometry.attributes
    function at(t){
      ridge.seconds=t
      clock.capture(t,1,0,ridge.heading,{x:ridge.station})
      if(!position.array.every(Number.isFinite))throw Error('Missing floor height')
      return position.array.slice()
    }
    const a=at(17),b=at(17.5),again=at(17)
    if(!a.every((x,j)=>again[j]===x))throw Error('Non-reproducible position')
    let lamps=0,traffic=0
    for(let i=0;i<position.count;i++){
      const changed=a[3*i]!==b[3*i]||a[3*i+1]!==b[3*i+1]
      if(beam.getY(i)<0){
        if(changed)traffic++
      }else if(changed)throw Error('Street lamp moved')
      else lamps++
    }
    return {lamps,traffic}
  })
  assert.equal(lamps,5524)
  assert.ok(traffic>200)
  console.log(lamps,'stationary lamps and',traffic,'moving cars. Daylight, retry and seeking passed.')

  const routes=['flight/alpenglow','window/alpenglow/w91','window/alpenglow/w167']
  for(const [i,route] of routes.entries()){
    await take(route.split('/')[0],route,i)
    await page.waitForFunction(()=>flightQA.player.stage.subject.parent.children.some(
      o=>o.renderOrder===10001&&o.material.uniforms.villages.value===1&&o.material.uniforms.surveyed.value===1))
    if(!i){
      const samples=await page.evaluate(()=>{
        const p=flightQA.player,clock=p.stage.clock
        const ridge=p.stage.subject.parent.children.find(o=>o.renderOrder===10001)
        return [360,720,1080,1093].map(minute=>{
          clock.change({active:true,effect:'alpenglow',minute})
          clock.advance(.01,false,true,false)
          p.stage.draw(p.view,0,{held:true})
          return ridge.material.uniforms.incidence.value.toArray()
        })
      })
      assert.ok(samples[0][0]>.98&&samples[1][2]>.85&&samples[2][0]<-.98)
      console.log('Valley lights move east to west. Worker and ice fallback passed')
    }
    const result=await page.evaluate(async i=>{
      const player=flightQA.player
      const {renderer,camera,subject,clock}=player.stage,scene=subject.parent
      const ridge=clock.views.ridge
      const u=scene.children.find(o=>o.renderOrder===10001).material.uniforms
      const paused=ridge.seconds,angle=u.eyeGeo.value.w
      // Changing only the camera must not rotate the chart under the wing.
      player.manipulate(i?.08:.52/4.25,i?.04:.96/3.48)
      await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))
      const frozen=paused===ridge.seconds
      const heading=ridge.heading,seat={x:ridge.station}
      const seek=t=>{
        ridge.seconds=t
        clock.capture(t,1,0,heading,seat)
        return u.eyeGeo.value.toArray()
      }
      if(!i)clock.capture(0,1,0,3.905,seat)
      const turn=u.eyeGeo.value.w
      const samples=[0,7,18,29,53,71,104,151,192,197.15,197.22,226,255,309,357,395,411]
      const path=samples.map(t=>[t,...seek(t)])
      const gl=renderer.getContext()
      let difference=0,holes=0
      if(!i){
        // Cross the join in two closely spaced frames. An incorrect
        // origin, material phase or culling box would cause a jump.
        for(const o of scene.children)if(!o.material?.uniforms?.terrain)o.visible=false
        renderer.setClearColor(0x00ff00,1)
        const w=gl.drawingBufferWidth,h=Math.floor(gl.drawingBufferHeight*.60)
        const frame=t=>{
          seek(t)
          renderer.render(scene,camera)
          const data=new Uint8Array(w*h*4)
          gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,data)
          return data
        }
        const a=frame(28/.142-.00001),b=frame(28/.142+.00001)
        for(let j=0;j<a.length;j+=4){
          difference+=Math.abs(a[j]-b[j])+Math.abs(a[j+1]-b[j+1])+Math.abs(a[j+2]-b[j+2])
          if(a[j+1]>Math.max(a[j],a[j+2])+24||b[j+1]>Math.max(b[j],b[j+2])+24)holes++
        }
        difference/=w*h*3
      }
      return {angle,turn,frozen,path,holes,difference,gl:gl.getError(),side:ridge.windowSide}
    },i)
    assert.equal(result.gl,0)
    assert.equal(result.side,[0,-1,1][i])
    assert.ok(result.frozen,'Reduced motion advanced the chart')
    assert.equal(result.turn,result.angle,'Crossing the tail flipped the exterior bearing')
    if(!i){
      assert.equal(result.holes,0,'Gap at chart boundary')
      assert.ok(result.difference<.45,'Abrupt frame change at chart boundary')
      console.log('Join gap pixels',result.holes,'mean RGB delta',result.difference.toFixed(3))
    }
    for(const [t,x,y,z,a] of result.path){
      const offset=x+.142*t
      assert.ok(Math.abs(offset-56*Math.round(offset/56))<.00001,'Incorrect forward movement')
      assert.equal(y,0,'Lateral drift')
      assert.equal(z,5.25)
      assert.equal(a,result.angle,'Orbit changed the course')
    }
    console.log(route,result.path.length,'positions through 411 s, stable course')
  }
})
