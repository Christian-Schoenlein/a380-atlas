// The flight canvas sits on a dark background. A translucent output
// pixel exposes the page as one patch of land dissolves into another.
import assert from 'node:assert/strict'
import {test,home} from '../qa.mjs'

await test(async({page,device})=>{
  await page.emulateMedia({reducedMotion:'no-preference'})
  await page.goto(home+'#flight/day',{waitUntil:'domcontentloaded'})
  await page.waitForFunction(()=>document.body.dataset.ready==='flight'&&!document.body.hasAttribute('aria-busy')&&
    window.flightQA?.player?.stage.subject.parent.children.some(o=>o.name==='Harbour skyline'&&o.visible))
  await device()
  await page.evaluate(()=>location.hash='flight/day/alpenglow')
  await page.waitForFunction(()=>flightQA.player.stage.clock.views.alpine===1&&
    flightQA.player.stage.subject.parent.getObjectByName('Chamonix valley'))
  const result=await page.evaluate(()=>{
    const p=flightQA.player,s=p.stage,clock=s.clock
    const gl=s.renderer.getContext(),w=gl.drawingBufferWidth,h=gl.drawingBufferHeight
    const pixels=new Uint8Array(w*h*4)
    const scene=s.subject.parent
    const view={...p.view,view:{...p.view.view,yaw:2.41,alt:.39}}
    const frames=[]
    for(const effect of ['', 'alpenglow']){
      clock.change({minute:720,active:true,cycle:false,effect},1)
      if(clock.waiting)throw Error('Missing preloaded terrain')
      for(let i=0;i<=4;i++){
        clock.advance(i?.25:0,false,true,false)
        s.draw(view,0,{held:true})
        const front=scene.children.filter(o=>o.visible&&o.renderOrder<9999)
        for(const o of front)o.visible=false
        s.renderer.render(scene,s.camera)
        for(const o of front)o.visible=true
        gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,pixels)
        let holes=0,light=0
        for(let j=3;j<pixels.length;j+=4){
          if(pixels[j]<254)holes++
          light+=pixels[j-2]
        }
        frames.push({weight:clock.views.alpine,holes,light:light/(w*h)})
      }
    }
    return {frames,gl:gl.getError(),w,h}
  })
  console.log(result)
  assert.equal(result.gl,0)
  assert.equal(result.frames[2].weight,.5)
  assert.equal(result.frames[7].weight,.5)
  assert.ok(result.frames.every(f=>f.light>10&&f.holes===0),'Translucent output over opaque sky')
})
