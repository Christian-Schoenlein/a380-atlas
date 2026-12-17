// Run from the repository root against an isolated TEST=1 site.
// A grid check alone misses a turn that accidentally boards the stairs.
import {test,home,out,MOBILE} from '../../qa.mjs'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import path from 'node:path'

await test(async({page,shot})=>{
  await page.goto(home+'#walk/u11.85,0,1.5708/27-01')
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA?.walker)
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  const settled=()=>frame.waitForFunction(()=>modelQA.plane.canvas.dataset.stream==='complete'&&
    !modelQA.plane.course?.busy,null,{timeout:85000})
  await settled()
  const check=await frame.evaluate(()=>{
    const {A,plane,walker}=modelQA
    const m=new walker.model.constructor(A.walk)
    const start=m.stairs[0].at(-1)
    const paths=[],curves=[],widths=[],hits=[],doors=[],curtains=[]
    const move=(hz,heading,distance)=>{
      m.steer(heading-m.pose[3],0)
      for(let d=0;d<distance;){
        const step=Math.min(m.speed/hz,distance-d)
        m.update(step/m.speed,1)
        if(m.riding||m.deck!==1||!m.clear(1,...m.pose))throw Error('Left upper deck '+m.pose)
        d+=step
      }
    }
    // Chords of a quarter-circle give continuous turns without coupling
    // the expected endpoint to the timing of the browser frame clock.
    const bend=(hz,radius,from,to)=>{
      const count=Math.ceil(Math.abs(to-from)*radius*hz/m.speed)
      const step=(to-from)/count,chord=2*radius*Math.sin(Math.abs(step)/2)
      for(let i=0;i<count;i++)move(hz,from+(i+.5)*step,chord)
    }
    const parts=plane.model.children.filter(o=>o.userData.ids?.some(id=>A.items[id].name.endsWith('landing & literature cabinet')))
    const surfaces=parts.map(o=>{
      const g=o.geometry
      g.computeBoundingBox()
      return {min:g.boundingBox.min.toArray(),max:g.boundingBox.max.toArray(),vertices:g.attributes.position.count}
    })
    for(const side of [-1,1]){
      for(let y=.63;y<=.86;y+=.02){
        const cells=[]
        for(let i=0;i<36;i++){
          const x=11.51+i*.02
          if(m.clear(1,x,y*side))cells.push(x)
        }
        widths.push([side*y,cells[0],cells.at(-1),cells.length*.02])
      }
      for(const hz of [24,60,120])for(const x of [11.77,11.86,11.97]){
        m.jump(1,...start.slice(0,2),0)
        m.pose[0]=start[0];m.pose[1]=0
        move(hz,0,x-start[0])
        move(hz,side*Math.PI/2,1.20)
        const corner=m.pose.slice(0,2)
        move(hz,0,13.50-x)
        const aisle=m.pose.slice(0,2)
        move(hz,Math.PI,13.50-x)
        move(hz,-side*Math.PI/2,1.20)
        paths.push({side,hz,x,corner,aisle,back:m.pose.slice(0,2)})
      }
      for(const hz of [24,60,120])for(const r of [.22,.34]){
        const x=11.86,a=side*Math.PI/2
        m.jump(1,...start.slice(0,2),0)
        m.pose[0]=start[0];m.pose[1]=0
        move(hz,0,x-r-start[0])
        bend(hz,r,0,a)
        move(hz,a,1.20-2*r)
        bend(hz,r,a,0)
        move(hz,0,13.50-x-r)
        const aisle=m.pose.slice(0,2)
        move(hz,Math.PI,13.50-x-r)
        bend(hz,r,-side*Math.PI,-a)
        move(hz,-a,1.20-2*r)
        bend(hz,r,-a,-side*Math.PI)
        curves.push({side,hz,r,aisle,back:m.pose.slice(0,2)})
      }
      for(const y of [.01,.37,.57]){
        m.jump(1,11.71,side*y,0)
        for(let i=0;i<80;i++)m.update(1/24,1,0,0,true)
        hits.push(m.pose.slice(0,2))
      }
      // Entering from the aisle leaves both washroom doors closed.
      // Only a walk begun inside the room should withdraw that leaf.
      for(const y of [1.13,1.21,1.35]){
        m.jump(1,11.86,side*y,Math.PI)
        // The folded curtain projects into the outboard part of the
        // doorway. Approach its outer half from the threshold side.
        m.pose[0]=y>1.25?11.75:11.86
        m.pose[1]=side*y
        if(!m.clear(1,...m.pose))throw Error('Blocked door approach '+m.pose)
        for(let i=0;i<32;i++)m.update(1/24,1,0,0,true)
        doors.push(m.pose.slice(0,2))
      }
      m.jump(1,12.31,side*1.35,Math.PI)
      for(let i=0;i<32;i++)m.update(1/24,1,0,0,true)
      curtains.push(m.pose.slice(0,2))
    }
    return {start,surfaces,widths,paths,curves,hits,doors,curtains}
  })
  assert.ok(check.surfaces.length>=3,'Cabinet materials missing')
  const min=Math.min(...check.surfaces.map(m=>m.min[0]))
  const max=Math.max(...check.surfaces.map(m=>m.max[0]))
  assert.ok(min>12.181&&min<12.19&&max<12.43&&max>12.42,'Incorrect cabinet depth')
  assert.ok(check.widths.every(r=>r[3]>=.30),'Insufficient walk corridor')
  assert.ok(check.hits.every(([x])=>x>12.00&&x<12.06),'Incorrect contact with book rail')
  console.log('Closed washroom door stops',check.doors)
  assert.ok(check.doors.every(([x])=>x>11.67&&x<11.71),'Walked through a closed washroom door')
  assert.ok(check.curtains.every(([x])=>x>12.09&&x<12.15),'Incorrect contact with folded curtain')
  for(const {side,x,corner,aisle,back} of check.paths){
    assert.ok(Math.hypot(corner[0]-x,corner[1]-side*1.20)<.001)
    assert.ok(Math.hypot(aisle[0]-13.50,aisle[1]-side*1.20)<.001)
    assert.ok(Math.hypot(back[0]-x,back[1])<.001)
  }
  for(const {side,r,aisle,back} of check.curves){
    assert.ok(Math.hypot(aisle[0]-13.50,aisle[1]-side*1.20)<.001)
    assert.ok(Math.hypot(back[0]-(11.86-r),back[1])<.001)
  }
  // Start on the centreline. Use the actual keyboard / touch controls to
  // cross the new strip of carpet, then turn and walk down either aisle.
  await frame.locator('#aircraft').focus()
  async function travel(axis,side,limit){
    const until=()=>frame.waitForFunction(([axis,side,limit])=>modelQA.plane.walk.pose[axis]*side>limit,
      [axis,side,limit],{timeout:8000})
    if(MOBILE){
      const {x,y,width,height}=await frame.locator('#walkPad').boundingBox()
      await page.mouse.move(x+width*.50,y+height*.50)
      await page.mouse.down()
      try{
        await page.mouse.move(x+width*.50,y+height*.08,{steps:4})
        await until()
      }finally{await page.mouse.up()}
    }else{
      await page.keyboard.down('w')
      try{await until()}finally{await page.keyboard.up('w')}
    }
    return frame.evaluate(()=>modelQA.plane.walk.pose)
  }
  check.live=[]
  for(const side of [-1,1]){
    const label=side<0?'port':'starboard'
    await frame.evaluate(side=>{
      const w=modelQA.walker,m=w.model
      w.idle();m.jump(1,11.85,0,side*Math.PI/2,-.89)
      m.pose[0]=11.85;m.pose[1]=0;w.sync(true)
    },side)
    await settled()
    await shot(label+'-turn')
    const crossed=await travel(1,side,1.145)
    assert.ok(Math.abs(crossed[0]-11.85)<.02)
    await frame.evaluate(()=>{
      const w=modelQA.walker,m=w.model
      m.steer(-m.pose[3],-.23-m.pose[4]);w.sync()
    })
    const aisle=await travel(0,1,13.19)
    assert.ok(aisle[1]*side>1.12)
    await shot(label+'-aisle')
    check.live.push({side,crossed,aisle})
  }
  console.log('Cabinet front and rear',min,max)
  console.log('Return trips',check.paths.length+check.curves.length,'live',check.live)
  await fs.writeFile(path.join(out,'upper.json'),JSON.stringify(check,null,2))
})
