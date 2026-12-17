// Keep the lens, light and GPU fixed for three draws at the same pose.
// 1. Already resident cabin  2. New survey  3. No visibility masking
// (1→2 measures visible popping, 2→3 checks for lost geometry).
import {test,home,out} from './qa.mjs'
import {strict as assert} from 'node:assert'
import fs from 'node:fs/promises'
import path from 'node:path'

const {START='51.31',END='6.72',STEP='.734',SIDE=1,UP,SKY='',SEED='1',ANGLES=1,STILLS,CONTROL,RAIL,STRIDE=1,VERIFY,REFERENCE,REAR,NOFLOOR}=process.env
const deck=UP?1:0
assert.ok(+STEP>0&&+STRIDE>=1&&+ANGLES>=1&&Number.isFinite(+END)&&Number.isFinite(+START))
const waypoint=RAIL?START:(deck?'u':'m')+START+','+(deck?1.14:1.315)*SIDE+',3.1416'
await test(async({page})=>{
  const log=path.join(out,'floor.jsonl')
  await fs.writeFile(log,'')
  if(NOFLOOR)await page.addInitScript(mode=>{
    const fetch=window.fetch
    window.fetch=function(url,...args){
      if(!String(url).endsWith('/freewalk.bin'))return fetch.call(window,url,...args)
      window.missingFloor=true
      return Promise.resolve(mode==='corrupt'?new Response(new Uint8Array(64)):new Response(null,{status:404}))
    }
  },NOFLOOR)
  await page.addInitScript(options=>window.LIGHT_TUNE={ahead:false,tracking:false,progressive:false,...options},JSON.parse(process.env.TUNE||'{}'))
  await page.goto(home+'#walk/'+waypoint+(SKY?'/'+SKY:''))
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA?.walker)
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  await frame.waitForFunction(()=>modelQA.plane.canvas.dataset.stream==='complete'&&!modelQA.plane.course?.busy,null,{timeout:90000})
  if(NOFLOOR)await frame.waitForFunction(()=>window.missingFloor)
  else if(!CONTROL&&!RAIL)await frame.waitForFunction(()=>window.floorSurvey)
  if(RAIL&&!CONTROL)await frame.waitForFunction(()=>window.aisleSurvey?.length&&modelQA.plane.course?.trimmed)
  const baseline=await frame.evaluate(async({side,deck,angles,seed,rail,rear})=>{
    const {plane:s,A}=modelQA,c=s.canvas,w=s.walk,gl=s.renderer.getContext()
    // Account for actual instances, including the nineteen seats whose
    // upholstery is shared by the two passenger decks.
    const lookup=new Map(A.scenes['01'].items.map(k=>[A.items[k],k]))
    const seats=[...lookup.keys()].filter(p=>p.props?.seat_id&&!p.plate)
    const mismatches=seats.filter(p=>(p.mid.z>7.90?1:-1)!==p.cabinLevel).map(p=>p.name)
    const {width:W,height:H}=c,len=W*H*4,buf=Array.from({length:3},()=>new Uint8Array(len))
    const draw=s.draw.bind(s)
    s.request=s.draw=()=>{}
    s.finish.cancel();s.finish.settle=()=>{}
    function image(data){
      const ctx=document.createElement('canvas').getContext('2d')
      ctx.canvas.width=W;ctx.canvas.height=H
      const pixels=ctx.createImageData(W,H)
      for(let j=0;j<H;j++)pixels.data.set(data.subarray(j*4*W,(j+1)*4*W),(H-1-j)*4*W)
      ctx.putImageData(pixels,0,0)
      return ctx.canvas.toDataURL('image/png').split(',')[1]
    }
    const compare=(a,b)=>{
      let peak=0,large=0,changed=0,total=0,x0=W,x1=-1,y0=H,y1=-1
      for(let j=0;j<len;j+=4){
        const d=Math.max(Math.abs(a[j]-b[j]),Math.abs(a[j+1]-b[j+1]),Math.abs(a[j+2]-b[j+2]))
        if(!d)continue
        peak=Math.max(peak,d);total+=d
        if(d>35)large++
        if(d>12){
          changed++
          const x=j/4%W,y=H-1-Math.floor(j/(4*W))
          x0=Math.min(x,x0);x1=Math.max(x,x1)
          y0=Math.min(y,y0);y1=Math.max(y,y1)
        }
      }
      return {peak,changed,large,total,box:changed?[x0,y0,x1,y1]:[]}
    }
    let tris=0
    const render=s.renderer.render.bind(s.renderer)
    s.renderer.render=(...args)=>{render(...args);tris+=s.renderer.info.render.triangles}
    const capture=(id,full=false)=>{
      window.LIGHT_TUNE.floorView=window.LIGHT_TUNE.walkView=!full
      tris=0;draw()
      gl.readPixels(0,0,W,H,gl.RGBA,gl.UNSIGNED_BYTE,buf[id])
      return {triangles:tris,draws:Number(c.dataset.draws)}
    }
    const refresh=async()=>{
      await s.refresh()
      while(s.course?.busy)await new Promise(r=>requestAnimationFrame(r))
      await s.radiance.state?.walkLight
      await Promise.all([...s.source.textures.values()].map(m=>m.userData.settled))
    }
    const set=pose=>{
      w.pose=pose
      s.lastWalk.fromArray(pose)
      s.walkTo(pose);s.live.updateMatrixWorld()
    }
    const position=t=>{
      if(rail){w.seek(t);return w.pose.slice()}
      const hint=deck?(t<17?1.29:t>49?1.26:1.01):t<15.5?1.33:1.315
      const [x,y]=w.closest(deck,t,side*hint)
      return [x,y,w.eyes[deck],rear?-.561:Math.PI,rear?-.238:-.145]
    }
    window.checkPosition=async(t,save,first,reference)=>{
      const pose=position(t)
      set(pose)
      const jump=s.walkSurveyOrigin?.distanceTo(s.live.position)||0
      if(first||jump>1.55)await refresh()
      capture(0)
      await refresh()
      set(pose)
      const current=capture(1)
      const visible=compare(buf[0],buf[1])
      const plain=capture(2,true)
      const audit=compare(buf[1],buf[2])
      const images={}
      if(save||audit.changed>reference){
        images.loaded=image(buf[0]);images.after=image(buf[1]);images.all=image(buf[2])
      }
      let extra=0,peakTurn=0
      for(let i=1;i<angles;i++){
        const turn=pose.slice()
        turn[3]=Math.PI*(.27+1.2360679775*(seed+i+t*angles))
        turn[4]=Math.sin((seed*2+i+t*angles)*1.6131)*.84
        set(turn);capture(1);capture(2,true)
        const err=compare(buf[1],buf[2])
        extra+=err.changed
        peakTurn=Math.max(peakTurn,err.changed)
        if(err.changed>reference&&!images.turn){
          images.turn=image(buf[1]);images.fullTurn=image(buf[2])
        }
      }
      set(pose)
      window.LIGHT_TUNE.floorView=window.LIGHT_TUNE.walkView=true
      const {nearSlots,nearAbove,nearBands}=s.radiance.cabin.surface.u
      const occupied=new Set(s.model.children.flatMap(o=>o.userData.ids||[]))
      const absent=seats.filter(p=>p.cabinLevel===(pose[2]>8?1:-1)&&!occupied.has(lookup.get(p)))
      return {t,pose,jump,near:s.live.near,visible,audit,extra,peakTurn,current,plain,bytes:s.source.bytes,
        absent:absent.map(p=>p.name),
        contacts:[...nearSlots.value,...nearAbove.value],bands:nearBands.value.toArray(),images}
    }
    return {scene:s.activeShot.scene,W,H,manual:w.manual,frame:w.elapsed,seats:new Set(seats.map(p=>p.props.seat_id)).size,mismatches}
  },{side:+SIDE,deck,angles:+ANGLES,seed:+SEED,rail:!!RAIL,rear:!!REAR})
  console.log(baseline)
  const results=[]
  const sign=+END>=+START?1:-1
  const keep=new Set((STILLS||'').split(',').map(Number))
  for(let i=0;;i++){
    const t=+START+sign*i*(+STEP)
    if((t-END)*sign>.00001)break
    if(i%(+STRIDE))continue
    const {images,...result}=await frame.evaluate(args=>checkPosition(...args),[t,keep.has(i),i===0,+(REFERENCE??1e9)])
    for(const [name,b64] of Object.entries(images))await fs.writeFile(path.join(out,i+'-'+name+'.png'),Buffer.from(b64,'base64'))
    results.push(result)
    if(i%10===0||result.audit.changed>15)console.log(i,t.toFixed(2),result.visible.changed,result.audit.changed,result.extra)
    await fs.appendFile(log,JSON.stringify(result)+'\n')
  }
  const total=f=>results.reduce((a,r)=>a+f(r),0)
  const mean=f=>Math.round(total(f)/results.length)
  const worst=f=>Math.max(...results.map(f))
  const report={n:results.length,change:mean(r=>r.visible.changed),heavy:mean(r=>r.visible.large),
    worst:worst(r=>r.visible.large),missing:total(r=>r.audit.changed),turned:total(r=>r.extra),
    maxTurn:worst(r=>r.peakTurn),maxArea:worst(r=>r.audit.changed),
    submitted:mean(r=>r.current.triangles),unmasked:mean(r=>r.plain.triangles),
    maxResident:worst(r=>r.bytes)}
  console.log(report)
  await fs.writeFile(path.join(out,'report.json'),JSON.stringify(report))
  assert.ok(report.n>0)
  if(!CONTROL){
    assert.equal(baseline.seats,509)
    assert.deepEqual(baseline.mismatches,[])
    if(!RAIL)assert.deepEqual(results.filter(r=>r.absent.length).map(r=>[r.t,r.absent]),[])
  }
  if(NOFLOOR){
    assert.equal(report.missing+report.turned,0)
    assert.equal(report.submitted,report.unmasked)
  }
  if(VERIFY&&!NOFLOOR){
    assert.ok(report.worst<=8,'Visible jump while a new cabin survey was committed')
    assert.ok(report.missing+report.turned<=+VERIFY)
    assert.ok(report.submitted<report.unmasked)
  }
})
