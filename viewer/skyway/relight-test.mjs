// Run against a TEST=1 web build. Hold a real field until the camera has
// turned, then supersede it. A fast network must not mask stale callbacks.
import assert from 'node:assert/strict'
import {home,test} from './qa.mjs'

const views=[
  ['walk/u35.87,-1.07,3.142/25-01','25','27','24'],
  ['walk/m7.3,1.1,3.142/25-01','25','27','24'],
  ['sit/20D/27-01','27','25','24'],
  ['bed/1A/25-01','bed25','47','bed24']
]
const mode=key=>({'25':'twilight','27':'night','24':'cruise',bed25:'twilight',bed24:'cruise','47':'night'})[key]
const scene=key=>key==='47'?'27':key.slice(-2)

function hold(f,name){
  return f.evaluate(name=>{
    const native=window.fetch
    const promise=new Promise(resolve=>window.releaseField=resolve)
    window.held=null
    window.fetch=async (url,options)=>{
      if(String(url).endsWith('/'+name)){
        window.fetch=native
        window.held=options.signal
        await promise
      }
      return native(url,options)
    }
  },name)
}

// Hold the apron after control has passed to the renderer. The canceled
// image must not re-enter the cache as the next switch or exit commits.
async function lateSwitches(page){
  await page.goto(home+'#'+views[0][0])
  await page.frameLocator('iframe').locator('#aircraft[data-stream="complete"]').waitFor({timeout:40000})
  const f=page.frames().find(frame=>frame.url().includes('model.html'))
  const select=value=>f.locator('#lighting').selectOption({value},{force:true})
  const ready=id=>f.waitForFunction(id=>{
    const s=modelQA.plane,c=s.radiance.cabin
    return !s.incomingLight&&!s.relight&&s.radiance.current?.id===id&&
      s.canvas.dataset.stream==='complete'&&+s.canvas.dataset.samples===s.finish.count&&
      (!s.seated||c.current===id&&c.surface.key===id)
  },id,{timeout:25000})
  await ready('25')
  for(const [name,to,back,id] of [
    ['apron-light.jpg','airfield','cruise','24'],
    ['cabin-27.bin','night','twilight','25'],
    ['apron-stand.jpg','airfield','night','27'],
    ['cabin-25.bin','twilight','airfield','01'],
    ['cabin-27.bin','night','leave','24']
  ]){
    await hold(f,name)
    await select(to)
    await f.waitForFunction(()=>window.held)
    if(name.startsWith('apron'))assert.ok(await f.evaluate(()=>!!modelQA.plane.relight))
    if(back==='leave')await page.evaluate(()=>location.hash='#model/24-01')
    else await select(back)
    await f.waitForFunction(()=>held.aborted,null,{timeout:4000})
    await f.evaluate(()=>releaseField())
    await ready(id)
    assert.equal(await f.evaluate(()=>modelQA.plane.renderer.getContext().getError()),0)
    console.log('Canceled',name,'during',to,'→',back)
  }
}

await test(async({page,width,height,requests})=>{
  if(process.env.LATE)return lateSwitches(page)
  for(const [view,original,blocked,latest] of views){
    await page.goto(home+'#'+view)
    await page.frameLocator('iframe').locator('#aircraft[data-stream="complete"]').waitFor({timeout:40000})
    const f=page.frames().find(frame=>frame.url().includes('model.html'))
    const select=key=>f.locator('#lighting').selectOption({value:mode(key)},{force:true})
    const ready=key=>f.waitForFunction(([key,id])=>{
      const s=modelQA.plane,r=s.radiance
      return !s.relight&&!s.incomingLight&&!s.initial&&r.current?.id===id&&r.cabin.current===key&&
        s.canvas.dataset.stream==='complete'&&+s.canvas.dataset.samples===s.finish.count
    },[key,scene(key)],{timeout:25000})
    const snapshot=()=>f.evaluate(()=>{
      const s=modelQA.plane,r=s.radiance,c=r.cabin,u=c.u
      return {
        scene:r.current.id,key:c.current,contacts:c.surface.key,
        textures:['cabinGrid','cabinGloss','nearSurface'].map(k=>u[k].value?.uuid),
        strips:u.strips.value?.uuid,night:u.stripsResponse.value.y,
        slots:c.surface.slots.every((slot,i)=>!slot||(i<3?u.nearSlots:u.nearAbove).value.getComponent(i%3)===slot.id),
        bindings:[c.surface,c.flight].every(g=>Object.keys(g.u).every(k=>g.u[k]===u[k])),
        gl:s.renderer.getContext().getError()
      }
    })
    await ready(original)
    const before=await snapshot(),start=requests.length
    await hold(f,'cabin-'+blocked+'.bin')
    await select(blocked)
    await f.waitForFunction(()=>window.held&&(modelQA.plane.relight||modelQA.plane.incomingLight)?.cabin)
    const aim=()=>f.evaluate(()=>modelQA.plane.live.quaternion.toArray())
    const old=await aim(),x=Math.round(width*.51),y=Math.round(height*.47)
    await page.mouse.move(x,y)
    await page.mouse.down()
    await page.mouse.move(x+55,y+20,{steps:10})
    await page.mouse.up()
    assert.notDeepEqual(await aim(),old,'camera held during '+view)
    assert.deepEqual(await snapshot(),before,'partial lighting swap in '+view)
    if(view.startsWith('walk/u')){
      // Jump down to row 93 while Night is still blocked. Its seats and
      // contacts must stream independently under the old lighting.
      await f.evaluate(()=>modelQA.walker.locate(0,51.25,-1.34,Math.PI))
      await f.waitForFunction(()=>{
        const s=modelQA.plane,p=s.walkSurveyOrigin
        return p.x>51&&p.z<7&&!s.course.busy&&s.radiance.cabin.surface.slots.some(o=>o?.id===37)
      })
      assert.equal((await snapshot()).key,original)
    }
    await select(latest)
    assert.ok(await f.evaluate(()=>{releaseField();return held.aborted}),'obsolete field was not aborted')
    for(const key of [latest,blocked,original]){
      if(key!==latest)await select(key)
      await ready(key)
      const now=await snapshot()
      assert.equal(now.key,key)
      assert.equal(now.contacts,key)
      assert.equal(now.strips,before.strips)
      assert.equal(now.night,Number(mode(key)==='night'))
      assert.ok(now.slots&&now.bindings)
      assert.equal(now.gl,0)
      assert.ok(now.textures.every((id,i)=>id&&id!==before.textures[i]))
      console.log(view,now.scene,now.key,now.contacts)
    }
    // Scrub all four entries before the first fetch can start. Ending on
    // the already active option must also cancel the outstanding change.
    const rapid=requests.length
    await f.evaluate(()=>{
      const menu=document.querySelector('#lighting')
      for(const value of ['cruise','airfield','twilight','cruise','night']){
        menu.value=value
        menu.dispatchEvent(new Event('change',{bubbles:true}))
      }
    })
    const night=view.startsWith('bed/')?'47':'27'
    await ready(night)
    const current=await snapshot()
    assert.equal(current.night,1)
    assert.equal(current.contacts,night)
    assert.ok(current.slots&&current.bindings)
    assert.equal(current.gl,0)
    assert.ok(!requests.slice(rapid).some(r=>/\/cabin-(01|24|25|46|bed2[45])\.bin$/.test(r.name)),'queued intermediate presets')
    assert.ok(!requests.slice(start).some(r=>/cabin-(strips-|lamps\.)/.test(r.name)),'shared lamps downloaded again')
    await page.goto('about:blank')
  }
})
