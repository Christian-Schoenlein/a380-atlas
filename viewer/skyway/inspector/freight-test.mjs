// Run against a TEST=1 web build with the same FOLDER and OUT flags as
// first-step-test.mjs. Repeat with WEBKIT=1 MOBILE=1 GERMAN=1 DPR=2.
import assert from 'node:assert/strict'
import {test,home,MOBILE} from '../qa.mjs'
import {selectedArea} from '../destinations.js'

const de=!!process.env.GERMAN
const url=home+'?lang='+(de?'de':'en')+'#'
for(const code of ['hold','LDroof','LDpanels','bodyL']){
  for(const [x,id] of [[11,'01-61'],[35,'01-62'],[48,'01-62'],[51,'01-63']]){
    assert.equal(selectedArea({code,x,y:0,z:4})[1],'model/'+id)
  }
}
assert.equal(selectedArea({code:'crew',x:19,y:0,z:4})[1],'model/01-59')

await test(async({page,shot,width,requests})=>{
  let frame
  const click=selector=>frame.locator(selector)[MOBILE?'tap':'click']({timeout:7500})
  const wait=dt=>page.waitForTimeout(dt)
  const ready=id=>frame.waitForFunction(id=>modelQA.current===id&&modelQA.plane?.canvas.dataset.stream==='complete'&&
    !document.body.hasAttribute('aria-busy'),id,{timeout:26000})
  const open=async id=>{
    await page.goto('about:blank')
    await page.goto(url+'model/'+id)
    await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA)
    frame=page.frames().find(f=>f.url().includes('model.html'))
    await ready(id)
    if(!MOBILE)assert.equal(await page.evaluate(()=>document.activeElement?.tagName),'IFRAME')
  }
  const position=()=>frame.evaluate(()=>modelQA.plane.live.position.toArray())
  const cargo=()=>frame.evaluate(()=>{
    const {plane:p,walker:w}=modelQA
    const m=w.model
    const parts=p.model.children.filter(o=>m.freight.has(o.userData.ids?.[0]))
    const dock=document.querySelector('.holdDock').getBoundingClientRect()
    const stick=document.getElementById('walkPad').getBoundingClientRect()
    return {bay:m.bay.id,remaining:parts.filter(o=>o.visible).length,count:parts.length,
      loaded:m.packed,deck:p.seated,empty:p.emptyBay.value,mask:!!p.eyeline.coverage,pose:m.pose,
      overflow:dock.left<0||dock.right>innerWidth||stick.right>dock.left&&stick.bottom>dock.top,
      buttons:[...document.querySelectorAll('.holdDock button')].map(b=>b.textContent)}
  })
  const toggle=()=>click('.holdDock > button')
  const go=async(index,id)=>{
    await click('.holdBays button:nth-child('+index+')')
    await ready(id)
    await frame.waitForFunction(id=>id==='01-63'?!modelQA.walker:modelQA.walker?.model.bay?.id===id,id)
    await wait(125)
    assert.equal(new URL(page.url()).hash,'#model/'+id)
  }
  const steer=async(yaw,pitch=-.12)=>frame.evaluate(([a,b])=>{
    const w=modelQA.walker,m=w.model
    m.steer(a-m.pose[3],b-m.pose[4])
    w.sync()
  },[yaw,pitch])
  const walk=async(key,condition)=>{
    await page.keyboard.down(key)
    try{await frame.waitForFunction(condition,null,{timeout:8500})}
    finally{await page.keyboard.up(key)}
  }
  for(const id of ['01-61','01-62','01-63']){
    const at=requests.length
    await open(id)
    await wait(375)
    const start=await position(),forward=id==='01-61',bags=id==='01-63'
    const step=forward?-.28:bags?.28:-.28
    assert.ok(await frame.locator('.walkHold').isVisible())
    await shot(id+'-arrival')
    if(!MOBILE){
      await page.keyboard.down('w')
      try{await frame.waitForFunction(([x,d])=>(modelQA.plane.live.position.x-x)/d>=1,[start[0],step],{timeout:6000})}
      finally{await page.keyboard.up('w')}
    }else{
      await click('.walkHold')
      assert.deepEqual(await position(),start)
      const r=await frame.locator('#walkPad').boundingBox()
      await page.mouse.move(r.x+r.width*.5,r.y+r.height*.5)
      await page.mouse.down()
      try{
        await page.mouse.move(r.x+r.width*.5,r.y+r.height*.17,{steps:5})
        await frame.waitForFunction(([x,d])=>(modelQA.plane.live.position.x-x)/d>=1,[start[0],step],{timeout:4500})
      }finally{await page.mouse.up()}
      assert.equal(await frame.evaluate(()=>modelQA.walker.stick[1]),0)
    }
    await wait(310)
    const w=await cargo()
    assert.equal(w.bay,id)
    assert.equal(w.deck,false)
    assert.equal(w.mask,false)
    assert.equal(w.overflow,false)
    assert.equal(w.loaded,!bags)
    assert.equal(w.empty,bags)
    assert.ok(w.count>0&&w.remaining===(bags?0:w.count))
    assert.ok(w.pose[2]<4.88&&w.pose[2]>3.9)
    assert.equal(w.buttons[0],de?'Vorne':'Forward')
    assert.equal(new URL(page.url()).hash,'#model/'+id)
    await shot(id+'-moved')
    if(!bags){
      await steer(Math.PI)
      await walk('w',()=>modelQA.plane.live.position.x<=modelQA.walker.model.loaded[0]+.001)
      const [x]=await position()
      assert.ok(forward?x>9.9&&x<10.1:x>46.4&&x<46.6)
      await page.keyboard.press('r')
      await toggle()
      const empty=await cargo()
      assert.equal(empty.remaining,0)
      assert.equal(empty.empty,true)
      await steer(Math.PI)
      await wait(370)
      await shot(id+'-empty')
      await walk('w',()=>modelQA.plane.live.position.x<modelQA.walker.model.loaded[0]-.12)
      await toggle()
      const restored=await cargo()
      assert.ok(restored.remaining===restored.count&&!restored.empty)
      assert.deepEqual(await position(),start)
    }
    if(MOBILE||bags)await click('#leaveWalk')
    else await page.keyboard.press('Escape')
    await frame.waitForFunction(()=>!modelQA.walker)
    await ready(id)
    assert.deepEqual(await position(),start)
    assert.equal(await frame.locator('.holdDock').count(),0)
    if(!MOBILE&&forward){
      await frame.locator('#aircraft').dblclick({position:{x:width*.425,y:page.viewportSize().height*.46}})
      await frame.waitForFunction(()=>modelQA.focus?.id!=null)
      assert.equal(await frame.evaluate(()=>modelQA.A.items[modelQA.focus.id].group),19)
      await page.keyboard.press('Escape')
      await ready(id)
      assert.deepEqual(await position(),start)
    }
    console.log(id,width,'px',Math.round(requests.slice(at).reduce((s,r)=>s+r.size,0)/1000),'kB',w.buttons)
  }
  await click('.commands')
  await click('[data-mode=walk]')
  await go(1,'01-61')
  await go(2,'01-62')
  await go(3,'01-63')
  assert.equal(await frame.evaluate(()=>modelQA.plane.emptyBay.value),false)
  await click('.walkHold')
  await toggle()
  await ready('01-63')
  await click('.commands')
  await click('.vantage button:last-child')
  await frame.waitForFunction(()=>!modelQA.plane.eyeline.active)
  await click('.walkHold')
  await frame.waitForFunction(()=>modelQA.walker?.model.cargo)
  await click('#leaveWalk')
  await ready('01-63')
  console.log('Bay selector, baggage restore, Tools, Orbit and return passed.')

  // Door and lower-deck studies are outside the actual compartment.
  // W enters its closed interior, and Leave restores the original study.
  for(const [id,bay] of [['19-08','01-61'],['07-07','01-62'],['19-12','01-63']]){
    await open(id)
    if(MOBILE)await click('.walkHold')
    else await page.keyboard.press('w')
    await frame.waitForFunction(bay=>modelQA.walker?.model.bay?.id===bay,bay)
    await ready(bay)
    assert.ok((await cargo()).pose[2]<4.88)
    await click('#leaveWalk')
    await ready(id)
    await page.waitForFunction(id=>location.hash==='#model/'+id,id)
    assert.equal(await frame.locator('.holdDock').count(),0)
    assert.equal(await frame.evaluate(()=>modelQA.plane.renderer.getContext().getError()),0,'Stale map at '+id)
  }
  console.log('Loading sill, lower-deck cutaway, luggage net and return passed.')
})
