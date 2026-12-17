import {test,home,out,MOBILE} from '../../qa.mjs'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import path from 'node:path'

await test(async({page,shot})=>{
  await page.goto(home+'#walk/m6.72,-1.80,1.5708')
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA?.walker)
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  await frame.waitForFunction(()=>modelQA.plane.canvas.dataset.stream==='complete'&&!modelQA.plane.course?.busy,null,{timeout:85000})
  const checks=await frame.evaluate(()=>{
    const {A,walker}=modelQA
    const make=()=>new walker.model.constructor(A.walk)
    const m=make()
    const result={start:m.stairs[0][0],end:m.stairs[0].at(-1)}
    const poses=m.route.positions
    const dist=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1],a[2]-b[2])
    result.original=A.walk.stairs[0][0]
    result.unchangedRear=JSON.stringify(m.stairs[1])===JSON.stringify(A.walk.stairs[1])
    result.unchangedRest=JSON.stringify(poses.slice(256))===JSON.stringify(A.walk.route.positions.slice(256))
    result.repeatable=JSON.stringify(poses)===JSON.stringify(make().route.positions)
    result.clearApproach=poses.slice(0,97).every(p=>m.clear(0,p[0],p[1]))
    result.maxGuidedStep=Math.max(...poses.slice(1,258).map((p,i)=>dist(p,poses[i])))
    result.width=[]
    for(let i=0;i<8;i++){
      const y=-.7+.2*i
      const x=[]
      for(let j=25;j<165;j++){
        const q=m.origin[0]+(j+.5)*m.step
        if(m.clear(0,q,y))x.push(q)
      }
      result.width.push([(Math.round(y*100)/100),x[0],x.at(-1),x.length*m.step])
    }
    result.cross=[]
    for(const x of [6.64,6.84,7.04,7.24])for(const side of [-1,1]){
      m.jump(0,x,side*1.82,-side*Math.PI/2)
      const start=m.pose.slice()
      for(let i=0;i<171;i++)m.update(1/60,1)
      result.cross.push([x,side,start,m.pose.slice()])
    }
    for(const [name,deck,x,a] of [['up',0,6.74,0],['down',1,11.77,Math.PI]]){
      m.jump(deck,x,0,a)
      const start=m.pose.slice(),initial=m.pose.slice()
      let prev=start,max=0,n=0,first
      for(;n<475;n++){
        const before=m.riding
        m.update(1/60,1)
        if(m.riding&&!before)first=[...prev,...m.pose]
        max=Math.max(max,dist(m.pose,prev))
        prev=m.pose.slice()
        if(m.deck!==deck&&!m.riding)break
      }
      result[name]={initial,end:m.pose.slice(),first,deck:m.deck,max,n}
    }
    return result
  })
  console.log('Clearance across the lobby, m',checks.width.map(w=>w.at(-1)))
  console.log('Largest 60 Hz climb and descent displacements, m',checks.up.max,checks.down.max)
  await fs.writeFile(path.join(out,'paths.json'),JSON.stringify(checks,null,2))
  assert.ok(checks.unchangedRear&&checks.unchangedRest&&checks.repeatable&&checks.clearApproach)
  assert.ok(checks.width.every(w=>w[3]>=.8),'Forward crossing narrowed')
  assert.ok(checks.maxGuidedStep<.080,'Gap on the guided route')
  assert.ok(Math.abs(checks.start[0]-7.341)<1e-5)
  assert.ok(Math.abs(checks.original[0]-6.781)<1e-5)
  assert.equal(checks.up.deck,1);assert.equal(checks.down.deck,0)
  assert.ok(checks.cross.every(([x,s,a,b])=>-s*b[1]>1.63),'Blocked crossing')
  await shot('boarding')
  await frame.locator('#aircraft').focus()
  await page.keyboard.down('w')
  try{await frame.waitForFunction(()=>modelQA.plane.walk.pose[1]>.62,null,{timeout:5500})}
  finally{await page.keyboard.up('w')}
  const crossing=await frame.evaluate(()=>modelQA.plane.walk.pose)
  console.log('W crossed',crossing)
  await shot('across')
  await frame.evaluate(()=>{
    const w=modelQA.walker,m=w.model
    w.idle();m.jump(0,6.74,0,0);w.sync(true)
  })
  await frame.waitForFunction(()=>modelQA.plane.canvas.dataset.stream==='complete'&&!modelQA.plane.course?.busy)
  const next=async (target,label)=>{
    const btn=frame.locator('#stairs')
    if(MOBILE)await btn.tap()
    else await btn.click()
    await frame.waitForFunction(()=>modelQA.plane.walk.riding?.index===0,null,{timeout:4500})
    await frame.waitForFunction(()=>modelQA.plane.walk.riding?.age>2.42,null,{timeout:11000})
    await shot(label+'-during')
    await frame.waitForFunction(k=>modelQA.plane.walk.deck===k&&!modelQA.plane.walk.riding,target,{timeout:15000})
    await page.waitForTimeout(380)
    await shot(label+'-landed')
    console.log(label,await frame.evaluate(()=>[modelQA.plane.walk.pose,document.querySelector('#stairs').textContent]))
  }
  await next(1,'up')
  await next(0,'down')
  assert.ok(checks.up.max<.05&&checks.down.max<.05,'Stair entry jump')
})
