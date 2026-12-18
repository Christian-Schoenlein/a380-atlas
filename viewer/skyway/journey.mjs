// End-to-end visits through the public buttons, links, media and history.
// Deliberately uses no flightQA/modelQA instrumentation or scripted route changes.
import {test,home,out,REMOTE,MOBILE,WEBKIT} from './qa.mjs'
import {duration} from './flight/launch.js'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import path from 'node:path'

const {ONLY='',REDUCE,RECORD,REALTIME,RELEASE}=process.env
await test(async({page,shot,width,height,errors,device})=>{
  const wait=t=>page.waitForTimeout(t)
  page.setDefaultTimeout(9000)
  const failed=[],scenes=[],photos=[],base=new URL(home)
  const trace=[]
  const click=async(q,scope=page)=>{
    const node=scope.locator(q).first()
    await node[MOBILE?'tap':'click']({timeout:7500})
    trace.push(q)
  }
  const key=()=>page.url().split('#')[1]||'home'
  async function show(id,delay=455){
    await wait(delay)
    const issue=await page.evaluate(()=>{
      if(!document.getElementById('notice').hidden)return document.getElementById('failure').textContent
      if(document.documentElement.scrollWidth>innerWidth+2)return 'Overflow'
      if(document.querySelector('dialog[open]'))return null
      const root=document.querySelector('#panels .viewer')
      const inner=root?.shadowRoot||root?.querySelector('iframe')?.contentDocument
      if(inner?.documentElement?.scrollWidth>innerWidth+2)return 'Overflow in frame'
      return null
    })
    assert(!issue,issue||'View error')
    console.log(id,key())
    if(RECORD)await shot(id)
    photos.push(id)
  }
  async function view(id,flag=true){
    await page.waitForFunction(([id,flag])=>{
      const view=location.hash.slice(1)||'home'
      const body=document.body
      return (view===id||view.startsWith(id+'/'))&&!document.querySelector('#directory').open&&
        (!flag||!body.hasAttribute('aria-busy')&&body.dataset.ready&&!body.hasAttribute('data-boot'))
    },[id,flag],{timeout:32000+(REALTIME&&id==='flight'?Math.ceil(duration*1000):0)})
    assert.equal(new URL(page.url()).pathname,base.pathname)
    scenes.push(key())
  }
  const frame=()=>page.frames().find(f=>f.url().includes('model.html'))
  async function model(id,complete=true){
    await view(id)
    const inner=frame()
    assert(inner,'Missing frame')
    await inner.waitForFunction(complete=>{
      const canvas=document.getElementById('aircraft')
      return canvas&&!document.body.classList.contains('waiting')&&!document.body.hasAttribute('aria-busy')&&
       (!complete||canvas.dataset.stream==='complete')
    },complete,{timeout:85000})
    if(RELEASE)assert.equal(await inner.evaluate(()=>!!window.modelQA),false)
    return inner
  }
  async function modal(kind='',button='#menu'){
    await click(button)
    await page.locator('#directory[open]').waitFor()
    if(kind)await click('#tabs [value='+kind+']')
  }
  async function go(v){await click('#cards [data-view="'+v+'"]');await view(v)}
  const goHome=async()=>{await modal();await click('#tohome');await view('home')}
  const back=async dest=>{await click('#back');await view(dest)}
  const native=async(action,dest)=>{
    await page.evaluate(action=>history[action](),action)
    await view(dest)
  }
  const readySearch=async value=>{
    await click('#find')
    await page.locator('#lookup input').fill(value)
  }
  const start=performance.now()
  page.on('response',res=>{
    if(res.status()>=400)failed.push([res.status(),res.url()])
  })
  let pages=1
  page.context().on('page',()=>{pages++})
  try{
    await page.goto(home)
    await view('home')
    const first=Math.round(performance.now()-start)
    await device()
    if(RELEASE)assert.equal(await page.evaluate(()=>!!window.flightQA),false)
    await show('01-home',1190)
    if(!ONLY||ONLY==='air'){
      await click('#cruise')
      await click('#cruise')
      await click('#explore')
      if(!REDUCE){
        await view('tour')
        if(!REALTIME){
          assert.equal(await page.locator('#transport').evaluate(el=>el.classList.contains('visible')),false)
          await click('#flight')
          await click('#play')
          const range=page.locator('#time')
          await range.fill('3.65')
          await show('02-reveal',1410)
          await range.fill('7.3')
          await show('03-together',800)
          for(const [name,time] of Object.entries({fan:10.91,core:12.52,return:15,board:16.3,pilots:17.65,
            scan:20.6,windowSeat:23.48,screen:24.08,aisle:26.41,galley:27.5,cargo:28.6,crew:29.9,
            washroom:31.3,seat:33.14,window:36.35,flyout:39.7})){
            await range.fill(String(time))
            await show('04-'+name,870)
          }
          await click('#play')
          await click('#skip')
        }
      }
      await view('flight')
      await show('05-orbit',665)
      await click('[data-go=cutaway]')
      await view('cutaway')
      await show('06-cutaway',1280)
      await page.locator('#separate').fill('620')
      await show('07-slice',215)
      await click('#cycle')
      await wait(340)
      await click('#cycle')
      await click('[data-go=assembly]')
      await view('assembly')
      await show('08-assembly',1910)
      await modal('','#inside')
      await show('09-inside')
      await go('decks')
      await show('10-decks',880)
      await click('#back')
      await page.locator('#directory[open] #tabs [value=cabin][aria-pressed=true]').waitFor()
      await click('#cancel')
      await view('assembly')
      await native('back','home')
      await native('forward','assembly')
      await back('home')
      await show('11-back',1350)
    }
    if(!ONLY||ONLY==='rooms'){
      await modal('','#browse')
      await show('12-menu')
      await readySearch('71 a')
      await page.locator('#matches [data-view="sit/71A"]').waitFor()
      await show('13-search')
      await click('#matches [data-view="sit/71A"]')
      const seat=await model('sit/71A')
      await show('14-seat',730)
      await click('.commands',seat)
      await show('15-tools')
      await click('#palette .toolHeader .icon',seat)
      await modal('cabin')
      await go('walk')
      const walk=await model('walk')
      await show('16-walk',710)
      assert(await walk.locator('#walkTimeline').isVisible())
      await click('#walkMap',walk)
      await show('17-walk-map')
      await click('#walkMap',walk)
      await modal('cabin')
      await go('model/25-15')
      await model('model/25-15')
      await show('18-flight-deck',770)
      await goHome()
      await show('19-home',1080)
    }
    if(!ONLY||ONLY==='landing'){
      // Reproduce the jump from the main-door panorama to the walk. Both
      // use the inspector frame, but only one has a live walk timeline.
      async function door(label){
        const inner=await model('pano/01-16',false)
        await inner.waitForFunction(()=>document.body.dataset.mode==='pano'&&
          document.getElementById('shot').textContent.includes('Main door'))
        assert(!await inner.locator('#walkTimeline').isVisible())
        await show(label,600)
      }
      await modal('library','#browse')
      await go('pano/01-16')
      await door('19a-main-door')
      await modal('cabin')
      await go('walk')
      const walk=await model('walk')
      assert(await walk.locator('#walkTimeline').isVisible())
      await show('19b-boarding',600)
      await click('#back')
      await page.locator('#directory[open] #tabs [value=cabin][aria-pressed=true]').waitFor()
      await click('#cancel')
      await door('19c-main-door')
      await modal('cabin')
      await go('model/01-17')
      const stairs=await model('model/01-17')
      assert.equal(await stairs.locator('#aircraft').getAttribute('data-view'),'01-17')
      await show('19d-forward-stairs',600)
      await goHome()
    }
    if(!ONLY||ONLY==='drawings'){
      await modal('library','#browse')
      await show('20-library')
      await go('plate')
      await show('21-plate',885)
      await click('#panels #index')
      await click('#panels #parts')
      await page.locator('#panels #query').fill('71A')
      await click('#panels [data-part="1029"]')
      await show('22-plate-71A',900)
      const part=key()
      await click('#panels #scan')
      await view('scan/71A')
      await show('23-scan',930)
      await click('#panels #partSeat')
      await model('sit/71A')
      await show('24-sit',880)
      await back('scan/71A')
      await back(part)
      await show('25-restored',860)
      await modal('library')
      await go('profile')
      await show('26-profile',875)
      await goHome()
    }
    if(!ONLY||ONLY==='library'){
      await modal('library','#browse')
      await go('gallery')
      await show('27-gallery',1220)
      await click('#panels [data-view="gallery/25-21"]')
      await view('gallery/25-21')
      await show('28-photo',848)
      await click('#panels [data-action="model"]')
      await model('model/25-21')
      await show('29-live',650)
      await back('gallery/25-21')
      await back('gallery')
      await page.locator('#panels #wall').waitFor({state:'visible'})
      await show('29-grid')
      await modal('library')
      await go('films')
      await show('30-films')
      if(REMOTE){
        for(const id of ['assembly','departure','motion','walk']){
          await click('#panels [data-view="films/'+id+'"]')
          const video=page.locator('#panels video')
          await video.waitFor()
          await video.evaluate(async(v)=>{
            if(v.paused)await v.play()
            const waitFor=async(condition)=>{
              const end=performance.now()+24000
              while(performance.now()<end){
                if(v.error)throw Error(v.error.message)
                if(condition())return
                await new Promise(r=>setTimeout(r,80))
              }
              throw Error('Video not advancing, readyState '+v.readyState)
            }
            await waitFor(()=>v.currentTime>.06&&v.duration>0)
            const jump=v.duration*.71
            v.currentTime=jump
            await waitFor(()=>!v.seeking&&v.currentTime>jump+.08)
          })
          await show('31-'+id)
          await click('#panels #screen .grid')
          await view('films')
          assert.equal(await video.count(),0)
        }
      }
      await modal('library')
      await go('about')
      await show('32-about')
      await goHome()
    }
    await modal('','#browse')
    await click('#cancel')
    await view('home')
    assert.deepEqual(failed,[])
    assert.equal(pages,1)
    const visit={first,scenes,photos,trace,mobile:!!MOBILE,webkit:!!WEBKIT,ms:Math.round(performance.now()-start),width,height}
    await fs.writeFile(path.join(out,'journey.json'),JSON.stringify(visit,null,2))
    console.log('Verified',first,scenes.length,'visits',photos.length,'screens',trace.length,'actions',pages,'page',failed.length,'errors')
  }catch(error){
    console.log('Problem',key(),trace.slice(-6),errors.slice(0,4),failed.slice(0,3),
      await page.evaluate(()=>[document.body.dataset,document.body.hasAttribute('aria-busy'),history.state,document.querySelector('#directory')?.open]),frame()?.url())
    await shot('error')
    throw error
  }
},{reducedMotion:REDUCE?'reduce':'no-preference'})
