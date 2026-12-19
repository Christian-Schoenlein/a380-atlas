// Both tips must follow the bending skin, even with a paused camera or
// after a seek. Only the near pair of lamps belongs in a cabin view.
import assert from 'node:assert/strict'
import {test,home} from '../qa.mjs'
import {gust} from './gust.js'
import {Vector3} from 'three'

const sample=new Vector3()
for(const strength of [0,1]){
  let max=0,rate=0,prev
  for(let i=0;i<7200;i++){
    gust(sample,i/60,1,strength,0,0)
    const tip=sample.x-sample.y
    max=Math.max(max,Math.abs(tip))
    if(i>0)rate=Math.max(rate,60*Math.abs(tip-prev))
    prev=tip
  }
  assert.ok(max>(strength?.42:.12)&&max<(strength?1.13:.29))
  assert.ok(rate<(strength?4.8:1))
  console.log('Tip displacement & speed',strength,max,rate)
}
await test(async({page})=>{
  await page.emulateMedia({reducedMotion:'reduce'})
  await page.goto(home+'#window/night/w167',{waitUntil:'domcontentloaded'})
  const ready=index=>page.waitForFunction(i=>document.body.dataset.ready==='window'&&
    window.flightQA?.player?.view?.seat?.index===i&&document.querySelector('#skyPanel[aria-busy=false]'),index)
  await ready(167)
  await page.evaluate(()=>{
    window.readTip=seconds=>{
      const {view,stage}=flightQA.player,{renderer,camera,subject}=stage
      const pose={...view,seat:{...view.seat,yaw:.18,pitch:.066,sx:0,sy:0,progress:.57}}
      stage.draw(pose,seconds,{held:true})
      const scene=subject.parent
      const halos=scene.children.find(m=>m.material?.uniforms?.aerial)
      const u=halos.material.uniforms,side=Math.sign(view.seat.y)
      const left=side<0
      const wing=subject.getObjectByName(left?'capL':'capR')
      const skin=wing.children[0].material.uniforms
      const mounts=[]
      for(const i of left?[1,2]:[4,3]){
        const station=Math.abs(stage.meta.fans[i][1])
        for(const name of ['engine','cowl','pylon']){
          const group=subject.getObjectByName(name+i)
          for(const obj of group.children){
            for(const m of [obj.material].flat())mounts.push(Math.abs(m.uniforms.mountSpan.value-station))
          }
        }
      }
      const gl=renderer.getContext(),w=gl.drawingBufferWidth,h=gl.drawingBufferHeight
      const {x,y}=u.gust.value
      const point=camera.position.clone().fromBufferAttribute(halos.geometry.attributes.fixture,left?5:6)
      const f=(Math.abs(point.y)-6.60)/33.27606
      const delta=f*f*((1.30-.30*f)*x+(4-5*f)*y)
      const tangent=side*f*((2.60-.90*f)*x+(8-15*f)*y)/33.27606
      const c=1/Math.hypot(1,tangent)
      const z=point.z-4.632-.0817*(Math.abs(point.y)-6.60)-3.09*f
      point.z+=delta+(c-1)*z
      point.y-=.139*side*delta+c*tangent*z
      point.project(camera)
      const cx=Math.round((point.x+1)*w/2),cy=Math.round((point.y+1)*h/2)
      const rgba=new Uint8Array(4*11*11)
      gl.readPixels(cx-5,cy-5,11,11,gl.RGBA,gl.UNSIGNED_BYTE,rgba)
      let luma=0
      for(let j=0;j<rgba.length;j+=4)luma=Math.max(luma,(rgba[j]+rgba[j+1]+rgba[j+2])/3)
      return {p:[cx,cy],luma,amplitude:u.gust.value.toArray(),shared:skin.gust.value.equals(u.gust.value),
        power:u.power.value,pulse:u.pulse.value.y,drift:Math.max(...mounts),error:gl.getError()}
    }
  })
  const read=t=>page.evaluate(t=>readTip(t),t)
  const quiet=await read(.235)
  assert.deepEqual(quiet.amplitude,[0,0,0])
  assert.equal(quiet.power,0)
  await page.emulateMedia({reducedMotion:'no-preference'})
  await page.waitForFunction(()=>!matchMedia('(prefers-reduced-motion: reduce)').matches)
  await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))))
  for(const index of [167,66]){
    if(index!==167){
      await page.evaluate(()=>{location.hash='window/night/w66'})
      await ready(index)
    }
    const heights=[]
    for(const t of [.235,.385,.8,2.77,3.8,.235]){
      const mark=await read(t)
      assert.equal(mark.error,0)
      assert.equal(mark.drift,0)
      assert.equal(mark.shared,true)
      assert.equal(mark.amplitude[2],index===167?1:-1)
      heights.push(mark)
    }
    console.log(index,heights.map(m=>[m.p,Math.round(m.luma)]))
    const [a,b,off]=heights
    assert.deepEqual(a.p,heights.at(-1).p)
    assert.deepEqual(a.amplitude,heights.at(-1).amplitude)
    assert.ok(a.pulse>.999&&b.pulse>.999&&off.pulse<.001)
    assert.ok(a.luma>off.luma+36&&b.luma>off.luma+36,'Tip strobe missed the flexed lamp')
    assert.ok(new Set(heights.map(m=>m.p[1])).size>1,'Tip stayed fixed')
  }
  await page.evaluate(()=>{location.hash='flight/night'})
  await page.waitForFunction(()=>document.body.dataset.ready==='flight'&&!document.body.hasAttribute('aria-busy'))
  await page.waitForFunction(()=>flightQA.player.stage.subject.parent.children.find(
    m=>m.material?.uniforms?.aerial).material.uniforms.gust.value.z===0)
})
