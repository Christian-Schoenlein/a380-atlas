// Run against a TEST=1 build, including WEBKIT=1 MOBILE=1 DPR=2.
import assert from 'node:assert/strict'
import {test,home} from '../qa.mjs'

await test(async({page})=>{
  await page.emulateMedia({reducedMotion:'reduce'})
  await page.goto(home+'?lang=en#flight/night',{waitUntil:'domcontentloaded'})
  const ready=name=>page.waitForFunction(mode=>document.body.dataset.ready===mode&&
    !document.body.hasAttribute('aria-busy')&&window.flightQA?.player?.stage?.subject&&
    document.querySelector('#skyPanel[aria-busy=false]'),name,{timeout:35000})
  await ready('flight')
  const motion=await page.evaluate(async()=>{
    const p=flightQA.player,air=p.stage.subject
    const fan=air.getObjectByName('engine3').children.find(m=>m.material.uniforms?.chart.value===9)
    const glass=air.getObjectByName('skinR').children.find(m=>Array.isArray(m.material)).material[1]
    const frame=()=>new Promise(resolve=>requestAnimationFrame(resolve))
    const sample=()=>[p.paused,fan.material.uniforms.rotorExposure.value,fan.quaternion.toArray()]
    const start=sample()
    const depth=glass.depthWrite
    p.pause(false)
    for(let i=0;i<5;i++)await frame()
    const running=sample()
    p.pause(true)
    await frame()
    const frozen=sample()
    for(let i=0;i<4;i++)await frame()
    return {start,running,frozen,stopped:sample(),depth}
  })
  assert(motion.depth,'Passenger windows must not overdraw the windscreen')
  assert.deepEqual(motion.start.slice(0,2),[true,0])
  assert.deepEqual(motion.running.slice(0,2),[false,1])
  assert.notDeepEqual(motion.running[2],motion.start[2])
  assert.deepEqual(motion.frozen.slice(0,2),[true,0])
  assert.deepEqual(motion.stopped,motion.frozen)

  await page.evaluate(()=>location.hash='assembly/night')
  await ready('assembly')
  for(const amount of [.024,.124,.078,0]){
    await page.evaluate(value=>flightQA.player.amount(value),amount)
    await page.waitForFunction(value=>flightQA.player.view.spread===value&&flightQA.player.paused,amount)
  }
  const results=await page.evaluate(()=>{
    const p=flightQA.player,s=p.stage,{subject,camera,renderer}=s,scene=subject.parent
    const gl=renderer.getContext(),width=gl.drawingBufferWidth,height=gl.drawingBufferHeight
    const lamps=scene.children.find(o=>o.material?.uniforms?.aerial)
    const windows=scene.children.find(o=>o.material?.uniforms?.skinR)
    const fans=[]
    subject.traverse(m=>{if(m.material?.uniforms?.chart?.value===9)fans.push(m)})
    const check=(test,msg)=>{if(!test)throw Error(msg)}
    check(fans.length===4,'All four airborne fans must be present')
    for(const {geometry:g} of fans){
      const ids=g.attributes.finish.array
      check(!g.index.array.some(i=>ids[i]===68),'The intersecting paint mesh is still present')
      check(g.index.array.includes(ids.indexOf(63)),'Missing compressor face')
    }
    const view={aim:[24.83,0,10.96],yaw:1.111,alt:.29,width:6.5,distance:94,bank:.061}
    function draw(spread,t){
      s.draw({...p.view,spread,view},t,{held:true})
      check(gl.getError()===gl.NO_ERROR,'WebGL error')
    }
    // Read the real additive pass in isolation. Detached halos were left
    // at the old mount while the antennas rose above the two half shells.
    function sample(mesh,index,mount){
      const previous=scene.children.map(o=>o.visible)
      for(const o of scene.children)o.visible=o===mesh
      renderer.render(scene,camera)
      const point=subject.position.clone().fromBufferAttribute(mesh.geometry.attributes.fixture,index)
      const moved=point.clone().applyMatrix4(subject.getObjectByName(mount).matrixWorld)
      const values=[moved,point].map(position=>{
        position.project(camera)
        const pixel=new Uint8Array(4)
        gl.readPixels(Math.floor((position.x+1)*width/2),Math.floor((position.y+1)*height/2),1,1,gl.RGBA,gl.UNSIGNED_BYTE,pixel)
        return pixel[0]-pixel[2]
      })
      scene.children.forEach((o,i)=>o.visible=previous[i])
      return values
    }
    const beacon=()=>sample(lamps,0,'aerial')
    const u=fans[0].material.uniforms
    draw(.078,0)
    const first=beacon()
    check(first[0]>108&&first[1]<16,'The pulse must follow its emitter')
    for(const {geometry:g} of fans){
      const {count}=g.drawRange
      const ids=g.attributes.finish.array
      check(count<g.index.count&&!g.index.array.subarray(0,count).some(i=>ids[i]===63),'Core must replace the proxy')
    }
    draw(.14,.235)
    check(u.pulse.value.y>.99,'The strobe and lens must agree at the first flash')
    draw(.047,.385)
    check(u.pulse.value.y>.99,'The paired strobe is missing')
    draw(.078,.565)
    check(beacon()[0]<first[0]*.5,'Beacon cannot stay lit between flashes')
    draw(.078,1.20)
    const sought=beacon()
    check(Math.abs(first[0]-sought[0])<2,'A repeated seek changed the light')
    draw(0,0)
    check(fans.every(m=>m.geometry.drawRange.count===Infinity),'Missing compressor after assembly')
    // Aim at the brightest upper window. Its halo must travel with
    // the shell and disappear when the cut reaches this station.
    const {fixture,level}=windows.geometry.attributes
    let pane=-1
    for(let i=0;i<fixture.count;i++){
      if(fixture.getY(i)>0&&fixture.getZ(i)>7.5&&(pane<0||level.getX(i)>level.getX(pane)))pane=i
    }
    const aim=subject.position.clone().fromBufferAttribute(fixture,pane).toArray()
    const cabin={...p.view,spread:.14,view:{aim,width:width/26,alt:.03,bank:0,yaw:Math.PI*.5,distance:94}}
    s.draw(cabin,.565,{held:true})
    const glow=sample(windows,pane,'skinR')
    check(glow[0]>11&&glow[1]<4,'A window halo remained at its original station')
    s.draw({...cabin,openness:1,cut:aim[0]-1,side:1},.565,{held:true})
    check(sample(windows,pane,'skinR')[0]<4,'A window halo remained in the cutaway')
    const lens=subject.position.clone().fromBufferAttribute(lamps.geometry.attributes.fixture,7)
    const low=lens.clone().setScalar(Infinity),high=lens.clone().setScalar(-Infinity),point=lens.clone()
    subject.getObjectByName('exh').traverse(o=>{
      if(!o.geometry)return
      const {position,finish}=o.geometry.attributes
      for(let i=0;i<finish.count;i++)if(finish.getX(i)===27){
        point.fromBufferAttribute(position,i)
        low.min(point)
        high.max(point)
      }
    })
    check(lens.distanceTo(low.lerp(high,.5))<.025,'Tail light attached to the APU exhaust')
    s.draw({...p.view,spread:0,view,rotorAngle:1.17,still:false},.018,{held:false})
    check(!u.rotorExposure.value,'The tour already supplies a shutter')
    return {fans:fans.length,halos:windows.geometry.instanceCount,glow,beacon:first,sought}
  })
  assert.equal(results.halos,202)
  console.log('Airframe',results)
})
