// Exercise each new take inside the production flight controller. Run this
// on a TEST=1 build to inspect the transforms submitted to Three.js.
import {test,home} from '../qa.mjs'
import {takes,choiceKey,defaultTake} from '../flight/choices.js'
import assert from 'node:assert/strict'

await test(async({page,shot})=>{
  await page.goto(home+'#tour')
  await page.waitForFunction(()=>window.flightQA?.player?.isReady)
  await page.evaluate(()=>flightQA.player.pause(true))
  await page.waitForFunction(()=>flightQA.player.loaded.includes('engine'),null,{timeout:42000})
  const pose=async (t)=>page.evaluate(async t=>{
    const p=flightQA.player,n=p.frames
    p.seek(t)
    for(let i=0;i<36&&p.frames===n;i++)await new Promise(r=>requestAnimationFrame(r))
    if(p.frames===n||p.playhead!==t)throw Error('Seek failed at '+t)
    const transforms={}
    const {meta,subject}=p.stage
    for(const {code} of meta.assembly){
      const o=subject.getObjectByName(code)
      transforms[code]=[...o.position.toArray(),...o.quaternion.toArray(),...o.scale.toArray(),o.visible]
    }
    return {visible:p.view.take,lens:p.view.view,transforms}
  },t)
  const initial=await pose(7.31)
  assert.equal(initial.visible,defaultTake,'Fresh tour')
  const before=await pose(5.43),after=await pose(9.4),fan=await pose(10.55)
  const angles=new Set()
  let lens
  for(const [take,[name]] of takes.entries()){
    await page.evaluate(({take,k})=>{
      const p=flightQA.player
      localStorage.setItem(k,take.toString())
      p.show('tour',{replay:true})
      p.pause(true)
    },{take,k:choiceKey})
    const at=await pose(7.31)
    assert.equal(at.visible,take)
    if(take===defaultTake)assert.deepEqual(at,initial,'Fresh and saved Zero G differ')
    lens??=at.lens
    assert.deepEqual(at.lens,lens,'Camera path changed')
    assert.equal(Object.keys(at.transforms).length,60)
    angles.add(JSON.stringify(at.transforms))
    await shot('take-'+take)
    assert.deepEqual(await pose(9.4),after,'Final assembly '+name)
    assert.deepEqual(await pose(10.55),fan,'Fan transition '+name)
    await page.evaluate(k=>localStorage.removeItem(k),choiceKey)
    assert.deepEqual(await pose(7.31),at,'Interrupted take '+name)
    assert.deepEqual(await pose(5.43),before,'Rotation leaked after rewind '+name)
    console.log('Verified',take,name)
  }
  assert.equal(angles.size,takes.length)
  await pose(7.45)
  await page.evaluate(()=>flightQA.bookmark.to('assembly',{animate:false}))
  await page.waitForFunction(()=>flightQA.player.act==='assembly'&&flightQA.player.isReady)
  const manual=await page.evaluate(()=>{
    const {subject,meta}=flightQA.player.stage
    return meta.assembly.every(({code,delta})=>{
      const g=subject.getObjectByName(code)
      return g.quaternion.w===1&&g.position.toArray().every((n,i)=>n===delta[i])
    })
  })
  assert(manual,'Camera take leaked into manual assembly')
  await shot('manual')
})
