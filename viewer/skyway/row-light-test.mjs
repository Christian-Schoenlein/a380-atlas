import {test,home,out} from './qa.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
import assert from 'node:assert/strict'
const {LIST='row/83G,row/71A,row/1A,row/10A,row/51A',ANGLES='entry,top,under',TUNE='{}'}=process.env
await test(async({page,shot,requests})=>{
  const results=[]
  await page.addInitScript(options=>{window.LIGHT_TUNE=options},JSON.parse(TUNE))
  for(const view of LIST.split(',')){
    const start=performance.now(),index=requests.length
    const [mode,seat]=view.split('/')
    const preview=mode==='row'&&process.env.PREVIEW
    const contacts=/cabin-detail-.*\.bin/
    let release
    if(preview){
      const pending=new Promise(resolve=>release=resolve)
      await page.route(contacts,async route=>{await pending;await route.fallback()})
    }
    await page.goto(home+(preview?'?row='+seat:'')+'#'+view)
    await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA)
    const frame=page.frames().find(f=>f.url().includes('model.html'))
    if(preview){
      try{
        await frame.waitForFunction(()=>modelQA.plane?.canvas.dataset.stream==='preview'&&!document.body.classList.contains('waiting'))
        const first=await frame.evaluate(()=>{
          const {radiance:l,pin}=modelQA.plane
          return [l.cabin.current,l.cabin.u.cabinOrigin.value.w,pin.textContent]
        })
        assert.deepEqual(first,['01',1,seat])
        await frame.waitForTimeout(500) // Allow the inspector fade-in while detail is held back.
        await shot('preview-'+seat)
      }finally{release();await page.unroute(contacts)}
    }
    await frame.waitForFunction(({seat,mode})=>{
      const {plane:p,A,focus:f,current}=modelQA
      return p&&p.canvas.dataset.stream==='complete'&&(mode==='model'?current===seat&&!f:
        A.items[f?.id]?.props?.seat_id===seat&&p.seated===(mode==='sit'||mode==='bed')&&!!f.lying===(mode==='bed'))
    },{seat,mode},{timeout:20000})
    const ms=Math.round(performance.now()-start)
    await frame.waitForFunction(()=>+modelQA.plane.canvas.dataset.samples===modelQA.plane.finish.count)
    const details=await frame.evaluate(()=>{
      const {plane:p,A,focus:f,current}=modelQA,l=p.radiance,s=f&&A.items[f.id]
      return {current,level:s?.path[0],seat:s?.mid.toArray(),camera:p.live.position.toArray(),light:p.canvas.dataset.lighting,
        profile:l.current.profile.kind,sky:l.current.profile.sky,energy:l.current.profile.energy,ev:l.ev,
        sun:p.sun.intensity,cast:p.sun.castShadow,closed:l.u.closed.value,slots:l.cabin.surface.u.nearSlots.value.toArray(),
        cabin:l.cabin.current,draws:p.canvas.dataset.draws,triangles:p.triangles}
    })
    const record={view,ms,mb:+(requests.slice(index).reduce((n,r)=>n+r.size,0)/1e6).toFixed(2),...details}
    results.push(record)
    if(mode==='row'&&['05-02','06-02'].includes(details.current)&&JSON.parse(TUNE).cabin!==false){
      assert.equal(record.cabin,'01')
      const [x,,z]=record.seat
      assert(record.slots.includes(Math.floor(x/3)+(z>7.8?40:20)))
    }
    console.log(JSON.stringify(record))
    for(const angle of mode==='row'?ANGLES.split(','):['entry']){
      if(angle!=='entry'){
        await frame.evaluate(angle=>{
          const p=modelQA.plane,c=p.live,focus=p.orbit.target,radius=c.position.distanceTo(focus)
          c.position.set(-.03,.01,angle==='top'?1:-1).setLength(radius).add(focus)
          p.orbit.update()
        },angle)
        await frame.waitForTimeout(330)
        await frame.waitForFunction(()=>+modelQA.plane.canvas.dataset.samples===modelQA.plane.finish.count)
      }
      if(mode==='row'&&angle==='entry')assert.equal(await frame.evaluate(()=>modelQA.plane.pin.textContent),seat)
      if(angle==='under'){
        const below=await frame.evaluate(()=>{
          const {plane:p,A}=modelQA
          const id=p.pick(innerWidth/2,innerHeight/2)?.id
          return A.items[id]?.name
        })
        if(['05-02','06-02'].includes(details.current))assert.match(below,/underside fire barrier/)
      }
      if(!process.env.BENCH)await shot(view.replaceAll('/','-')+'-'+angle)
    }
    if(mode==='row'&&process.env.CLICK){
      for(const [button,seated,context] of [['sit',true,true],['sit',false,true],['context',false,false],['context',false,true]]){
        await frame.locator('#'+button).click()
        await frame.waitForFunction(({seated,context,seat})=>{
          const {plane:p,A,focus:f}=modelQA
          return p.canvas.dataset.stream==='complete'&&p.seated===seated&&f.context===context&&
            A.items[f.id].props.seat_id===seat&&+p.canvas.dataset.samples===p.finish.count&&
            (!context?!p.radiance.cabin.current:seated?!p.radiance.cabin.preview:!p.pin.hidden)
        },{seated,context,seat},{timeout:20000})
      }
    }
    if(mode==='row'&&process.env.BENCH){
      const perf=await frame.evaluate(async()=>{
        const p=modelQA.plane,c=p.live,focus=p.orbit.target,delta=c.position.clone().sub(focus),axis=c.up.clone()
        const stamp=[],tracking=[]
        for(let i=0;i<91;i++){
          stamp.push(await new Promise(requestAnimationFrame))
          c.position.copy(delta).applyAxisAngle(axis,i*.014).add(focus)
          p.orbit.update()
          tracking.push(p.finish.tracking.active)
        }
        const gaps=stamp.slice(1).map((t,i)=>t-stamp[i]).sort((a,b)=>a-b)
        return {fps:Math.round(90000/(stamp.at(-1)-stamp[0])),p95:gaps[85],max:gaps.at(-1),tracked:tracking.filter(Boolean).length}
      })
      record.perf=perf
      console.log(perf)
    }
  }
  await fs.writeFile(path.join(out,'lighting.json'),JSON.stringify(results,null,2))
})
