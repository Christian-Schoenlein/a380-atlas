// Run against a TEST=1 build. The aircraft flies along local -X. Against
// a fixed camera every point on the chart must therefore move along +X,
// including from a passenger window on either side of the cabin.
import assert from 'node:assert/strict'
import {test,home} from '../qa.mjs'

await test(async({page})=>{
  await page.emulateMedia({reducedMotion:'reduce'})
  const views=['flight/day','flight/night','window/day/w167','window/night/w91']
  for(const view of views){
    await page.goto(home+'?course='+encodeURIComponent(view)+'#'+view,{waitUntil:'domcontentloaded'})
    await page.waitForFunction(mode=>document.body.dataset.ready===mode&&
      !document.body.hasAttribute('aria-busy')&&window.flightQA?.player?.stage.clock.custom===1,view.split('/')[0])
    const check=await page.evaluate(async()=>{
      const player=flightQA.player
      const {renderer,camera,subject,clock}=player.stage,scene=subject.parent
      const u=scene.children.find(o=>o.renderOrder===9999).material.uniforms
      const seat=player.view.seat
      const initial=u.chart.value.clone()
      player.manipulate(seat ? .055 : .12,seat ? .027 : .23)
      await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))
      const slip=initial.sub(u.chart.value).lengthSq()
      const pose=t=>{
        u.time.value=t
        clock.capture(t,1,0,player.view.view?.heading,seat)
        const {x,y,z:c,w:s}=u.chart.value
        return {x,y,c,s,weight:u.survey.value.y}
      }
      const samples=[0,12,23,48,53,71,79,87,111,132,174,197,208,238,270,337,371,394,411]
      const path=samples.map(t=>{
        const a=pose(t),b=pose(t+.2)
        return [a.weight,(a.x-b.x)*a.c+(a.y-b.y)*a.s,(a.y-b.y)*a.c-(a.x-b.x)*a.s]
      })
      // At the survey join, the solid cloud deck must be identical on
      // both sides. A coordinate wrap must never move any visible geometry.
      const gl=renderer.getContext()
      for(const o of scene.children)if(o.renderOrder<9999)o.visible=false
      const frame=t=>{
        const {weight}=pose(t)
        renderer.render(scene,camera)
        const w=gl.drawingBufferWidth,h=gl.drawingBufferHeight
        const data=new Uint8Array(w*h*4)
        gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,data)
        return {data,weight}
      }
      const a=frame(99.99999),b=frame(100.00001)
      let error=0
      for(let j=0;j<a.data.length;j++)error+=Math.abs(a.data[j]-b.data[j])
      return {slip,path,covered:a.weight===0&&b.weight===0,change:error/a.data.length,gl:gl.getError()}
    })
    assert.equal(check.gl,0)
    assert.ok(check.slip<1e-10,'The map rotated under a paused aircraft')
    for(const [weight,forward,across] of check.path){
      assert.ok(weight>.99&&Math.abs(forward-.0172)<1e-7&&Math.abs(across)<1e-7,'Heading or speed changed')
    }
    assert.ok(check.covered&&check.change<.08,'Exposed join '+check.change)
    console.log(view,check.path.length,'headings, mean channel change at join',check.change.toFixed(5))
  }
})
