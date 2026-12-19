// Exercise a missing optional star chart, retry, and the actual GPU output.
// A close view of the north celestial pole is a good test of the chart projection.
import assert from 'node:assert/strict'
import {test,home} from '../qa.mjs'

await test(async({page})=>{
  await page.emulateMedia({reducedMotion:'reduce'})
  let attempts=0
  await page.route('**/stars.webp',route=>++attempts===1?
    route.fulfill({contentType:'image/webp',body:'incomplete'}):route.fallback())
  await page.goto(home+'#flight/day',{waitUntil:'domcontentloaded'})
  await page.waitForFunction(()=>window.flightQA?.player?.stage&&document.body.dataset.ready==='flight')
  await page.evaluate(()=>{
    window.heavens=()=>{
      const {stage}=flightQA.player,scene=stage.subject.parent
      const dome=scene.children.find(o=>o.renderOrder===9999)
      return {scene,stage,u:dome.material.uniforms}
    }
    window.mark=()=>{
      const {u}=heavens()
      const canvas=u.leaders.value.image
      const pixels=canvas.getContext('2d').getImageData(0,0,1024,1024).data
      let hash=0
      for(let i=0;i<pixels.length;i+=7)hash=(Math.imul(31,hash)+pixels[i])|0
      return hash
    }
  })
  await page.waitForFunction(()=>heavens().u.climate?.value.x===1)
  assert.equal(attempts,0,'The day view should not load night details')
  const original=await page.evaluate(()=>mark())
  await page.evaluate(()=>{location.hash='flight/night'})
  await page.waitForFunction(()=>heavens().u.climate.value.z===1)
  assert.equal(attempts,1)
  assert.equal(await page.evaluate(()=>heavens().u.chartMix.value),0)
  assert.equal(await page.evaluate(()=>mark()),original)
  await page.evaluate(()=>{location.hash='flight/night/polar'})
  await page.waitForFunction(()=>heavens().u.chartMix.value===1&&heavens().u.phenomena.value.z>.99)
  assert.equal(attempts,2,'Retry after a failed decode')
  assert.equal(await page.evaluate(()=>mark()),original,'The lightning map changed')
  await page.evaluate(()=>{location.hash='flight/night'})
  await page.waitForFunction(()=>heavens().u.phenomena.value.z===0)
  assert.equal(attempts,2,'Reuse a loaded chart')
  const result=await page.evaluate(()=>{
    const player=flightQA.player,{stage,u,scene}=heavens()
    const {renderer,camera}=stage,gl=renderer.getContext()
    const w=gl.drawingBufferWidth,h=gl.drawingBufferHeight
    const light=u.moon.value,sky=u.equator.value
    const sample=(look,width)=>{
      const yaw=Math.atan2(-look.y,-look.x),alt=-Math.asin(look.z)
      const view={...player.view.view,yaw,alt,width,bank:0,sx:0,sy:0}
      stage.draw({...player.view,view},0,{held:true})
      const foreground=scene.children.filter(o=>o.renderOrder<9999&&o.visible)
      for(const o of foreground)o.visible=false
      function draw(){
        renderer.render(scene,camera)
        const data=new Uint8Array(w*h*4)
        gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,data)
        return data
      }
      const full=draw()
      u.chartMix.value=0
      const simple=draw()
      u.chartMix.value=1
      const repeat=draw()
      let changed=0,unstable=0,lo=255,hi=0
      const r=Math.floor(Math.min(w,h)*.029)
      for(let i=0;i<full.length;i+=4){
        if(Math.abs(full[i]-simple[i])>9)changed++
        if(full[i]!==repeat[i])unstable++
        if(Math.abs(i/4%w-w/2)<r&&Math.abs(Math.floor(i/4/w)-h/2)<r){
          lo=Math.min(lo,full[i])
          hi=Math.max(hi,full[i])
        }
      }
      for(const o of foreground)o.visible=true
      return {changed,unstable,lo,hi}
    }
    const moon=sample(light,10)
    const pole=sample(light.clone().set(0,0,1).applyMatrix3(sky.clone().transpose()),72)
    stage.draw(player.view,0,{held:true})
    return {moon,pole,det:sky.determinant(),error:gl.getError()}
  })
  console.log(result)
  assert.ok(Math.abs(result.det-1)<1e-6,'The sky transform is not a rotation')
  assert.equal(result.moon.unstable+result.pole.unstable,0,'A paused sky moved')
  assert.ok(result.moon.changed>350&&result.moon.hi>205&&result.moon.hi-result.moon.lo>36,
    'Missing lunar detail')
  assert.ok(result.pole.changed>35,'Missing stars around the north celestial pole')
  assert.equal(result.error,0)
})
