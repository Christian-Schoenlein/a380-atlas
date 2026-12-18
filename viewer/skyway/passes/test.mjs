// Browser checks with the release model. No real clipboard or share sheet.
import {test,home,MOBILE,FOLDER,REMOTE} from '../qa.mjs'
import {seatRows} from './roster.mjs'
import assert from 'node:assert/strict'

const german=process.env.LANGUAGE==='de'
const lang=german?'de':'en'
const expected=await seatRows(FOLDER)
const sample='Zoë García / 山田'
const token=Buffer.from(sample).toString('base64url')
await test(async({page,shot,width,height})=>{
  page.setDefaultTimeout(16000)
  const requests=[]
  page.on('request',r=>requests.push(r.url().split('#')[0]))
  await page.addInitScript(({lang,native})=>{
    if(window!==window.top)return
    Object.defineProperty(navigator,'language',{value:lang})
    window.calls={copies:[],shares:[]}
    Object.defineProperty(navigator,'clipboard',{value:{writeText:async url=>{
      if(calls.deny)throw new DOMException('Denied','NotAllowedError')
      calls.copies.push(url)
    }}})
    Object.defineProperty(navigator,'share',{value:native?async data=>{
      if(calls.cancel)throw new DOMException('Cancelled','AbortError')
      calls.shares.push(data)
    }:undefined})
  },{lang,native:!!MOBILE})
  const $=q=>page.locator(q).first()
  const tap=q=>$(q)[MOBILE?'tap':'click']()
  const fill=(q,v)=>$(q).fill(v)
  const name='#passenger',find='#picker input',copy=MOBILE?'#copy':'#sharePass'
  const value=q=>$(q).inputValue()
  const text=q=>$(q).textContent()
  const shown=async q=>$(q).waitFor({state:'visible'})
  const arrive=async (seat,look,passenger=sample)=>{
    await shown('#boardingWelcome .holder')
    assert.equal(await text('#boardingWelcome bdi'),passenger)
    assert.equal(await text('#boardingWelcome .number'),seat)
    assert.equal(await $('#boardingWelcome .ticket').getAttribute('data-style'),look)
    if(width>=560||height>500)assert.ok(await $('#boardingWelcome button').isVisible())
    assert.equal(new URL(page.url()).hash,'#sit/'+seat+'/25-01')
    const seen=await page.evaluate(()=>JSON.stringify([history.state,document.title,localStorage,sessionStorage,
      document.querySelector('iframe')?.src]))
    assert.ok(!seen.includes(passenger)&&!seen.includes('#board/')&&!seen.includes(token))
    await page.waitForTimeout(475)
    await shot('welcome-'+seat)
    await page.waitForFunction(id=>{
      const doc=document.querySelector('iframe')?.contentDocument
      return doc?.querySelector('#aircraft')?.dataset.stream==='complete'&&
        doc.querySelector('#partName')?.textContent.includes(id)
    },seat,{timeout:85000})
    await $('#boardingWelcome').waitFor({state:'detached',timeout:6500})
    await shown('#ticket[data-issued]')
    assert.equal(await $('#ticket').getAttribute('data-seat'),seat)
    await shot('seated-'+seat)
    console.log('Arrived',seat,look)
  }
  await page.goto(home+'?lang='+lang+'&extra=omit#pass',{waitUntil:'domcontentloaded'})
  await shown(name)
  assert.equal(await text('.compose h1'),german?'Bordkarte':'Boarding pass')
  assert.equal(await text('#seat strong'),'71A')
  await tap('#sharePass')
  assert.equal(await $(name).getAttribute('aria-invalid'),'true')
  await fill(name,'  Zoe\u0308  García  /  山田  ')
  assert.equal(await text('.holder bdi'),sample)
  const notice=await $('#privacy a').evaluate(a=>[a.href,a.target,a.rel])
  const policyURL=new URL(await page.locator('body > .legal a:last-child').getAttribute('href'),home)
  assert.ok(policyURL.pathname.endsWith(german?'/datenschutz.html':'/privacy.html'))
  assert.equal(policyURL.search,'')
  assert.deepEqual(notice,[policyURL.href+'#boarding-passes','_blank','noopener noreferrer'])
  if(REMOTE){
    const [tab]=await Promise.all([page.waitForEvent('popup'),tap('#privacy a')])
    try{
      await tab.waitForSelector('h2#boarding-passes')
      assert.deepEqual(await tab.evaluate(()=>[location.hash,document.documentElement.lang,document.referrer,window.opener]),
        ['#boarding-passes',lang,'',null])
    }finally{await tab.close()}
    assert.equal(await text('.holder bdi'),sample)
  }
  await tap('#seat')
  await shown(find)
  const ids=new Set()
  for(const deck of ['Main','Upper']){
    await tap('#picker [data-deck="'+deck+'"]')
    const buttons=await page.locator('#picker [data-seat]').evaluateAll(nodes=>nodes.map(b=>[
      b.dataset.seat,b.style.gridColumn,b.getAttribute('aria-label'),b.getBoundingClientRect().width
    ]))
    const catalogue=expected.filter(r=>r[0]===deck).flatMap(([,cabin,rows])=>rows.flatMap(row=>
      [...row.replace(/^\d+/,'')].map(letter=>[parseInt(row,10)+letter,cabin])))
    assert.deepEqual(buttons.map(b=>b[0]),catalogue.map(b=>b[0]))
    for(const [i,[id,column,label,size]] of buttons.entries()){
      assert.ok(parseInt(column)>0&&size>20&&label.includes(catalogue[i][1]),id)
      ids.add(id)
    }
    await shot('picker-'+deck)
  }
  assert.equal(ids.size,509)
  await fill(find,'75A')
  await $(find).press('Enter')
  await shown('#seatError')
  assert.equal(await text('#seat strong'),'71A')
  await fill(find,'1a')
  await $(find).press('ArrowDown')
  await page.keyboard.press('ArrowRight')
  await page.keyboard.press('Enter')
  assert.equal(await text('#seat strong'),'1D')
  await tap('#seat')
  await tap('#picker [data-seat="1A"]')
  await tap('.symbol')
  await shown('#scan canvas')
  assert.match(await text('#scanTitle'),/1A/)
  await tap('#scan button')
  assert.ok(!requests.some(r=>r.includes('/Atlas/stream/')),'Editor loaded model data')
  const share=async(seat,look)=>{
    const link=home+'#board/'+seat+'/'+token+'/'+look
    await tap(copy)
    assert.equal(await page.evaluate(()=>calls.copies.at(-1)),link)
    if(MOBILE){
      await tap('#sharePass')
      assert.equal(await page.evaluate(()=>calls.shares.at(-1).url),link)
    }
    return link
  }
  const first=await share('1A','sunset')
  await tap('#seat')
  await fill(find,' 71 a ')
  await $(find).press('Enter')
  await tap('[data-look=blueprint]')
  const second=await share('71A','blueprint')
  assert.ok(!page.url().includes(token))
  if(MOBILE){
    await page.evaluate(()=>{calls.cancel=true})
    await tap('#sharePass')
    assert.deepEqual(await page.evaluate(()=>[calls.shares.length,calls.copies.length]),[2,2])
  }
  await page.evaluate(()=>{calls.deny=true})
  await tap(copy)
  await shown('#manual input')
  assert.equal(await value('#manual input'),second)
  await tap('#manual button')
  // Start with a completely new document, then open a second pass in the same one.
  await page.goto('about:blank')
  await page.goto(first,{waitUntil:'domcontentloaded'})
  await arrive('1A','sunset')
  await tap('#ticket')
  await shown(name)
  assert.equal(await value(name),sample)
  assert.equal(await text('#seat strong'),'1A')
  await page.evaluate(url=>location.hash=new URL(url).hash,second)
  await arrive('71A','blueprint')
  await tap('#ticket')
  assert.equal(await value(name),sample)
  assert.equal(await $('[data-look=blueprint]').getAttribute('aria-pressed'),'true')
  await tap('#board')
  await arrive('71A','blueprint')
  await tap('#back')
  assert.equal(await value(name),sample)
  await page.evaluate(()=>location.hash='board/75A/QQ/sunset')
  await shown('#invalid')
  assert.equal(await value(name),'')
  await fill(name,'<b>Robin</b>')
  assert.equal(await text('.holder bdi'),'<b>Robin</b>')
  assert.equal(await page.locator('.holder bdi b').count(),0)
  assert.equal(await $('#invalid').isVisible(),false)
  await page.evaluate(()=>location.hash='seat/99E')
  await shown('#ticket[data-seat="99E"]')
  await tap('#ticket')
  assert.equal(await value(name),'')
  assert.equal(await text('#seat strong'),'99E')
  await tap('#back')
  await shown('#ticket[data-seat="99E"]')
  await tap('#menu')
  await tap('#createPass')
  assert.equal(await text('#seat strong'),'99E')
  await tap('#back')
  await shown('#directory[open] #createPass')
  await tap('#find')
  await fill('#lookup input',german?'Bordkarte':'Boarding pass')
  await shown('#matches [data-view="pass"]')
  assert.ok(!requests.some(r=>r.includes(token)||r.includes(encodeURIComponent(sample))))
  console.log(lang,width,height,'All seats, picker, sharing, navigation and privacy passed.')
})
