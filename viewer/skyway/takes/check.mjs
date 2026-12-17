// Browser checks for live previews, linked tours, storage and film fallback.
import assert from 'node:assert/strict'
import {test,home,out} from '../qa.mjs'
import {takes,choiceKey,defaultTake} from '../flight/choices.js'
import {createHash} from 'node:crypto'
import {writeFile} from 'node:fs/promises'
import path from 'node:path'

const {MODE='live',RELEASE,QUICK,NO_STORAGE}=process.env
await test(async({page,shot,width,height,requests})=>{
  const url=home+'takes.html'+(MODE==='film'?'?mode=film':'')
  if(NO_STORAGE)await page.addInitScript(()=>Object.defineProperty(window,'localStorage',{get(){throw new Error('No storage')}}))
  const ready=async()=>{
    await page.waitForSelector('#stage[data-mode]',{timeout:50000})
    assert.equal(await page.getAttribute('#stage','data-mode'),MODE)
    if(MODE==='film')await page.waitForFunction(()=>[...document.querySelectorAll('video')].every(v=>v.readyState>=2))
  }
  const go=async ms=>{
    await page.evaluate(ms=>{
      const seek=document.querySelector('#seek')
      seek.value=ms
      seek.dispatchEvent(new Event('input',{bubbles:true}))
    },ms)
    await page.waitForTimeout(MODE==='film'?320:80)
    assert.equal(+await page.inputValue('#seek'),ms)
    assert.equal(await page.getAttribute('#play','aria-label'),'Play')
  }
  const checkActive=async n=>{
    assert.equal(await page.locator('h1').innerText().then(s=>s.replace(/^\d+\s*/,'')),takes[n][0])
    assert.equal(await page.getAttribute('#watch','href'),'./?take='+n+'#tour')
    const on=n?'#list button:nth-child('+n+')':'#original'
    assert.equal(await page.getAttribute(on,'aria-pressed'),'true')
    assert((await page.locator('.heading').boundingBox()).width<=width)
    assert(await page.evaluate(()=>document.body.scrollWidth===innerWidth&&document.body.scrollHeight<=innerHeight))
    assert(await page.evaluate(()=>{
      const a=document.querySelector('h1').getBoundingClientRect()
      const b=document.querySelector('.actions').getBoundingClientRect()
      return b.left>=a.right-.5&&b.right<=innerWidth+.5
    }),'Overlapping controls')
  }
  await page.goto(url)
  await ready()
  await page.waitForFunction(()=>+document.getElementById('seek').value>160)
  await go(2100)
  await checkActive(defaultTake)
  assert.equal(await page.innerText('#use'),'In use')
  await page.waitForTimeout(330)
  const shots=new Set()
  for(let n=1;n<takes.length;n++){
    await page.locator('#list button').nth(n-1).click()
    await checkActive(n)
    await page.waitForTimeout(MODE==='film'?280:62)
    assert.equal(await page.inputValue('#seek'),'2100')
    const part=await page.locator('#stage').screenshot()
    shots.add(createHash('sha256').update(part).digest('hex'))
    if(!QUICK)await writeFile(path.join(out,'take-'+n+'.png'),part)
  }
  assert.equal(shots.size,10,'Duplicate frames')
  await page.click('#next')
  await checkActive(1)
  await page.click('#prev')
  await checkActive(10)
  await page.click('#original')
  await checkActive(0)
  await page.keyboard.press('3')
  await checkActive(3)
  await go(1800)
  await shot('single')
  await page.click('#compare')
  await checkActive(0)
  await page.keyboard.press('4')
  await checkActive(4)
  assert.equal(await page.inputValue('#seek'),'1800')
  await page.waitForTimeout(450)
  assert.equal(new URL(page.url()).searchParams.get('with'),'4')
  const rects=await page.locator('#panes button').evaluateAll(ns=>ns.map(n=>n.getBoundingClientRect().toJSON()))
  assert(Math.abs(rects[0].width-rects[1].width)<1.1&&Math.abs(rects[0].height-rects[1].height)<1.1)
  await shot('compare')
  const memory=page.url()
  await page.click('#left')
  await checkActive(3)
  await page.click('#compare')
  assert.equal(await page.locator('#panes').isVisible(),false)
  await checkActive(3)
  await page.click('#speed')
  assert.equal(await page.innerText('#speed'),'½×')
  await page.click('#play')
  await page.waitForFunction(()=>+document.getElementById('seek').value>1875)
  await page.click('#play')
  await page.click('#restart')
  await page.waitForFunction(()=>+document.getElementById('seek').value<900)
  await go(2410)
  await page.click('#use')
  if(NO_STORAGE){
    assert.match(await page.innerText('#toast'),/Storage is off/)
    assert.equal(await page.getAttribute('#home','href'),'./?take=3')
    return
  }
  assert.equal(await page.evaluate(k=>localStorage.getItem(k),choiceKey),'3')
  await page.goto(url)
  await ready()
  await checkActive(3)
  assert.equal(await page.innerText('#use'),'In use')
  await page.goto(memory)
  await ready()
  await checkActive(4)
  assert(await page.locator('#panes').isVisible())
  if(!QUICK){
    await page.click('#watch')
    await page.waitForURL(/\?take=4#tour/)
    await page.waitForSelector('body[data-ready="tour"]',{timeout:50000})
    await page.evaluate(()=>{
      const s=document.getElementById('time')
      s.value=7.21
      s.dispatchEvent(new Event('input'))
    })
    await page.waitForFunction(()=>+document.getElementById('time').value>7.23)
    if(!RELEASE){
      const actual=await page.evaluate(()=>flightQA.player.view.take)
      assert.equal(actual,4)
    }
    await shot('in-tour')
    await page.goBack()
    await ready()
    await checkActive(4)
    await page.click('#compare')
  }
  await page.click('#original')
  await page.click('#use')
  assert.equal(await page.evaluate(k=>localStorage.getItem(k),choiceKey),'0')
  await page.goto(url)
  await ready()
  await checkActive(0)
  assert.equal(await page.innerText('#use'),'In use')
  await page.keyboard.press('0')
  await checkActive(defaultTake)
  await page.click('#use')
  assert.equal(await page.evaluate(k=>localStorage.getItem(k),choiceKey),null)
  await page.goto(url)
  await ready()
  await checkActive(defaultTake)
  if(MODE==='live')assert(!requests.some(({name})=>name.startsWith('takes/')&&name.endsWith('.mp4')))
  console.log(MODE,width,height,shots.size,'unique stills, shared position, compare links, speed, replay, selection and restore')
})
