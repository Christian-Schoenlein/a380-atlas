// Run against a local TEST=1 build. Also exercise the reduced textures
// and context recovery in a narrow WebKit viewport (see ../README.md).
import assert from 'node:assert/strict'
import {test,home} from '../qa.mjs'

await test(async({page})=>{
  await page.emulateMedia({reducedMotion:'reduce'})
  let attempts=0
  await page.route('**/quays.webp',route=>++attempts===1?
    route.fulfill({contentType:'image/webp',body:'incomplete'}):route.fallback())
  await page.goto(home+'#flight/day',{waitUntil:'domcontentloaded'})
  await page.waitForFunction(()=>window.flightQA?.player?.stage&&document.body.dataset.ready==='flight')
  await page.evaluate(()=>{
    window.quays=()=>{
      const {stage}=flightQA.player,scene=stage.subject.parent
      const water=scene.getObjectByName('Hudson waterfront')
      const boats=scene.getObjectByName('Harbour sailings')
      const bridges=scene.getObjectByName('East River bridges and Liberty Island')
      return {scene,stage,water,boats,bridges,u:water?.material.uniforms}
    }
  })
  await page.waitForFunction(()=>quays().water?.visible&&quays().u.localMaps.value.y===1)
  assert.equal(await page.evaluate(()=>quays().u.quayMix.value),0)
  assert.equal(attempts,1)
  await page.evaluate(()=>{location.hash='flight/night'})
  await page.waitForFunction(()=>{
    const {water,u}=quays()
    return water?.visible&&u.quayMix.value===1&&u.climate.value.z===1
  })
  assert.equal(attempts,2,'Retry the failed local layer on a new sky')
  const rows=await page.evaluate(()=>{
    const {boats,u,bridges}=quays()
    const {width,height,data}=boats.material.uniforms.courseData.value.image
    const fleet=boats.geometry.getAttribute('course').data.array
    const {width:w,height:h,data:pixels}=u.quays.value.image
    let bad=0,land=0,near=Infinity
    for(let i=0;i<data.length;i+=4){
      const x=Math.floor(w*(.5+data[i]/15360))
      const y=Math.floor(h*(.5-(data[i+1]-3000)/23040))
      if(x<0||y<0||x>=w||y>=h||Math.abs(Math.hypot(data[i+2],data[i+3])-1)>.0001)bad++
      if(pixels[2*(w*y+x)]<132)land++
    }
    const position=(boat,time)=>{
      const [row,length,speed,offset,size]=fleet.subarray(boat,boat+5)
      const sample=((offset+time*speed/length+1)%1)*(width-1)
      const k=4*(row*width+Math.floor(sample)),f=sample%1
      const x=data[k]*(1-f)+f*data[k+4]
      const y=data[k+1]*(1-f)+f*data[k+5]
      return {x,y,size}
    }
    // Conservative enclosing circles. Every possible vessel encounter
    // over the entire visible chart, at most four metres apart in time.
    for(let frame=-500;frame<=500;frame++){
      const vessels=[]
      for(let j=0;j<fleet.length;j+=5){
        const {x,y,size}=position(j,frame*.2)
        for(const v of vessels)near=Math.min(near,Math.hypot(v.x-x,v.y-y)-.5*(size+v.size))
        vessels.push({x,y,size})
      }
    }
    return {width,height,w,h,bad,land,near,boats:fleet.length/5,
      bridges:bridges.geometry.getIndex().count/3}
  })
  console.log(rows)
  assert.equal(rows.width,512)
  assert.ok(rows.height>=15&&rows.boats>=28&&rows.bridges>3000)
  assert.ok(rows.w>=1024&&rows.h===rows.w*1.5)
  assert.equal(rows.bad,0,'Invalid lane samples')
  assert.equal(rows.land,0,'A route has crossed the shoreline')
  assert.ok(rows.near>6,'Vessels overlap')

  const pixels=()=>page.evaluate(()=>{
    const player=flightQA.player
    const {scene,water,stage,boats,bridges}=quays()
    const {renderer,camera}=stage
    const shot={...player.view,view:{...player.view.view,yaw:2.483,alt:.272,width:38,bank:0,sx:0,sy:0}}
    stage.draw(shot,0,{held:true})
    const gl=renderer.getContext()
    const foreground=scene.children.filter(o=>o.renderOrder<9999&&o.visible)
    for(const o of foreground)o.visible=false
    const w=gl.drawingBufferWidth,h=gl.drawingBufferHeight
    const rgba=new Uint8Array(w*h*4)
    function grab(){
      renderer.render(scene,camera)
      gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,rgba)
    }
    grab()
    const fixed=rgba.slice()
    function changed(){
      grab()
      let n=0
      for(let i=0;i<fixed.length;i+=4)
        if(Math.abs(fixed[i]-rgba[i])+Math.abs(fixed[i+1]-rgba[i+1])+Math.abs(fixed[i+2]-rgba[i+2])>9)n++
      return n
    }
    function removed(mesh){
      mesh.visible=false
      const n=changed()
      mesh.visible=true
      return n
    }
    const stable=changed(),river=removed(water),span=removed(bridges)
    const field=water.material.uniforms.roofHeight
    const plan=field.value
    field.value=null
    const roofShade=changed()
    field.value=plan
    const value=boats.material.uniforms.passage
    const t=value.value
    value.value+=18
    const moved=changed()
    value.value=t
    const reset=changed()
    for(const o of foreground)o.visible=true
    stage.draw(player.view,0,{held:true})
    return {stable,river,span,roofShade,moved,reset,error:gl.getError()}
  })
  function verify(result){
    console.log(result)
    assert.equal(result.stable+result.reset,0,'Paused water or a restored pose changed')
    assert.ok(result.river>300&&result.moved>5&&result.span>30,'Missing harbour detail')
    assert.ok(result.roofShade>100,'Empty or disconnected roof survey')
    assert.equal(result.error,0)
  }
  verify(await pixels())
  const restored=await page.evaluate(async()=>{
    const canvas=quays().stage.renderer.domElement
    const ext=canvas.getContext('webgl2').getExtension('WEBGL_lose_context')
    if(!ext)return false
    await new Promise((resolve,reject)=>{
      const timeout=setTimeout(()=>reject(Error('WebGL did not recover')),12000)
      canvas.addEventListener('webglcontextrestored',()=>{
        clearTimeout(timeout)
        requestAnimationFrame(()=>requestAnimationFrame(resolve))
      },{once:true})
      canvas.addEventListener('webglcontextlost',()=>setTimeout(()=>ext.restoreContext(),300),{once:true})
      ext.loseContext()
    })
    return true
  })
  if(restored)verify(await pixels())
  console.log('Layer retry, ship tracks and pixel checks passed. Context restored:',restored)
})
