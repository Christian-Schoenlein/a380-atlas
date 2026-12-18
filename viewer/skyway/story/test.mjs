// FOLDER=build/flight7 node viewer/skyway/story/test.mjs
// Repeat with MOBILE=1 WEBKIT=1 and optionally REMOTE pointing to the release.
import assert from 'node:assert/strict'
import {home, test, MOBILE, WEBKIT} from '../qa.mjs'

const first = MOBILE ? 'de' : 'en', other = first === 'de' ? 'en' : 'de'
const article = home + 'behind-the-build.html'
const url = article + '?lang=' + first
await test(async ({page, shot, width, height}) => {
  const film = width <= 980 && height >= width ? 'vertical' : 'launch'
  const requested = new Set(), failed = []
  page.on('request', r => requested.add(new URL(r.url()).pathname))
  page.on('response', r => { if (r.status() >= 400) failed.push([r.status(), r.url()]) })
  const wait = (fn, arg) => page.waitForFunction(fn, arg, {timeout:14000})
  const visible = selector => page.locator(selector).waitFor({state:'visible'})
  const read = selector => page.locator(selector).innerText()
  const click = selector => page.locator(selector).click()
  const back = () => page.goBack({waitUntil:'domcontentloaded'})
  const assertFit = async () => {
    const bad = await page.evaluate(() => Array.from(document.querySelectorAll('h1,h2,.options,.rail,footer,article p,header,.figures dl'))
      .filter(el => el.clientWidth && (el.getBoundingClientRect().right > innerWidth + 1 || el.scrollWidth > el.clientWidth + 2))
      .map(el => el.outerHTML.slice(0,110)))
    assert.deepEqual(bad, [])
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  }
  await page.goto(url, {waitUntil:'domcontentloaded'})
  await visible('.languages [lang='+first+'][aria-pressed=true]')
  await page.evaluate(() => document.getAnimations().forEach(a => a.finish()))
  assert.equal(await page.locator('html').getAttribute('lang'), first)
  const intro=await read('.opening')
  for(const term of ['Christian Schönlein','GPT‑6.3 Astra','Persistent Mode','Blender','Three.js',
    ...(first==='de'?['Baupläne','Bildschirm','Videofunktion']:['blueprints','my screen','native video'])])
    assert(intro.includes(term),'Missing opening text: '+term)
  assert.equal(await page.evaluate(() => localStorage.getItem('a380.language')), null)
  await assertFit()
  assert(![...requested].some(s => s.endsWith('.mp4')), 'only load motion pictures on request')
  assert.equal(await page.locator('.legal a:visible').count(), 2)
  for (const selector of ['#watch', '.player .fallback'])
    assert.equal(await page.locator(selector).getAttribute('href'), 'story/launch-rotation.mp4')
  await shot('hero')
  await click('#watch')
  await visible('#film[open]')
  assert.equal(new URL(page.url()).hash,'#trailer')
  const media = page.locator('video')
  async function checkPlayer() {
    await media.waitFor()
    assert.deepEqual(await media.locator('track').evaluateAll(nodes=>nodes.map(t=>t.getAttribute('src'))),
      [first,other].map(lang=>'trailer-rotation-'+lang+'.vtt'))
    await media.evaluate(v => v.play())
    await media.evaluate(v => new Promise((ok,fail) => {
      if (v.currentTime > .1 && !v.paused) return ok()
      v.addEventListener('timeupdate', () => { if (v.currentTime > .1) ok() })
      v.addEventListener('error', () => fail(v.error), {once:true})
      setTimeout(() => fail(Error('Film did not advance')),10000)
    }))
    const result = await media.evaluate(v => {
      v.pause()
      v.currentTime = 22.35
      v.textTracks[0].mode = 'showing'
      return {duration:v.duration, width:v.videoWidth, height:v.videoHeight, source:new URL(v.currentSrc).pathname,
        languages:[...v.textTracks].map(t=>t.language)}
    })
    assert.deepEqual(result, {duration:45, width:film==='vertical'?1080:1920, height:film==='vertical'?1920:1080,
      source:'/story/'+film+'-rotation.mp4',languages:[first,other]})
    await media.evaluate(v => new Promise((ok,fail) => {
      let n=0
      function loaded() {
        if (!v.seeking && v.readyState>=2 && v.textTracks[0].cues?.length===12 && v.textTracks[0].activeCues?.length) return ok()
        if (++n>180) return fail(Error('Seek / captions '+v.currentTime+' '+v.readyState+' '+v.textTracks[0]?.cues?.length))
        setTimeout(loaded,60)
      }
      loaded()
    }))
    const box = await media.boundingBox()
    assert(box.width <= width + 1 && box.height <= height + 1 && box.x >= -1 && box.y >= -1)
  }
  await checkPlayer()
  await shot('film')
  await media.evaluate(v => { v.currentTime = 44.65; return v.play() })
  await wait(() => document.querySelector('video').ended)
  await visible('.finished .primary')
  assert.equal(await page.locator('.finished a').getAttribute('href'), './?lang='+first+'#flight')
  await shot('end-card',{animations:'disabled'})
  await click('.again')
  await wait(() => {
    const v=document.querySelector('video')
    return !v.paused && v.currentTime>.04 && v.currentTime<5 && v.controls
  })
  await click('.player .close')
  await wait(() => !document.querySelector('#film').open && !location.hash)
  assert.equal(await media.getAttribute('src'), null)
  assert.equal(await media.locator('track').count(), 0)
  await page.goForward()
  await visible('#film[open]')
  await page.keyboard.press('Escape')
  await wait(() => !document.querySelector('#film').open && !location.hash)
  await page.goto(url + '#trailer')
  await visible('#film[open]')
  await back()
  await wait(() => !document.querySelector('#film').open)
  // Reload can restore the old scroll position after DOMContentLoaded.
  await page.reload({waitUntil:'load'})
  await visible('#watch')
  await page.evaluate(() => {
    document.documentElement.style.scrollBehavior='auto'
    document.querySelector('#scanner').scrollIntoView({block:'center'})
  })
  await visible('.scan-art[data-loaded] canvas')
  const canvas = page.locator('.scan-art canvas')
  await canvas.scrollIntoViewIfNeeded()
  const rect = await canvas.boundingBox()
  assert(rect.y + rect.height / 2 > 0 && rect.y + rect.height / 2 < height, 'drag must hit the visible aircraft')
  await page.mouse.move(rect.x+.09*rect.width,rect.y+rect.height*.5)
  await page.mouse.down()
  await page.mouse.move(rect.x+.88*rect.width,rect.y+rect.height*.5,{steps:10})
  await page.mouse.up()
  assert.equal(await page.locator('#focus').inputValue(), '1000')
  await visible('.locator')
  await shot('section')
  await click('.rail button[value="0"]')
  await wait(() => document.querySelector('#focus').value==='0')
  await page.locator('#focus').press('End')
  assert.equal(await page.locator('#focus').inputValue(), '1000')
  assert.equal(await read('.locator'), '71A')
  assert.equal(await page.locator('#scanner .more').getAttribute('href'), './?lang='+first+'#sit/71A')
  for (const [view,camera] of Object.entries({cockpit:'25-15',engine:'48-07',flight:'25-21',cabin:'01-42'})) {
    await click('#scene button[value='+view+']')
    await wait(name => document.querySelector('.early').src.endsWith(name+'-early.webp') && !document.querySelector('#lighting-view').hasAttribute('aria-busy'), view)
    assert.equal(await page.locator('#in-3d').getAttribute('href'), './?lang='+first+'#model/'+camera)
  }
  await page.locator('#wipe').press('Home')
  assert.equal(await page.locator('#wipe').inputValue(), '0')
  await page.locator('#wipe').press('End')
  assert.equal(await page.locator('#wipe').inputValue(), '100')
  await click('#rack [value=late]')
  assert.match(await read('#turn output'),/^66[.,]7 cm$/)
  await click('#numbers [value=tokens]')
  await visible('#tokens')
  assert.match(await read('#tokens'), /3[.,]037[.,]174[.,]110/)
  await assertFit()
  await click('.languages [lang='+other+']')
  await visible('.languages [lang='+other+'][aria-pressed=true]')
  assert.equal(await page.evaluate(() => localStorage.getItem('a380.language')), other)
  await assertFit()
  await page.goto(url+'#trailer', {waitUntil:'domcontentloaded'})
  await visible('#film[open]')
  await click('.player .close')
  await wait(() => !location.hash && !document.querySelector('#film').open)
  assert.equal(await page.evaluate(() => localStorage.getItem('a380.language')), other)
  await page.goto(home+'?lang='+first+'#films',{waitUntil:'domcontentloaded'})
  await visible('[data-ready=films] [data-view="films/launch"]')
  await click('button[data-view="films/launch"]')
  await checkPlayer()
  await click('#screen .grid')
  await visible('button[data-view="films/launch"]')
  await click('#menu')
  await click('#tabs [value=library]')
  await click('#cards a[data-view=build]')
  await visible('#watch')
  assert.equal(await page.locator('html').getAttribute('lang'),first)
  await back()
  await visible('#directory[open] #cards a[data-view=build]')
  await click('#find')
  await page.locator('#lookup input').fill('making of')
  await visible('#matches a[data-view=build]')
  await page.locator('#lookup input').press('Enter')
  await visible('#watch')
  await back()
  await visible('#matches a[data-view=build]')
  assert.equal(await page.locator('#lookup input').inputValue(),'making of')
  await click('#cancel')
  await page.goto(home+'?lang='+first+'#about')
  await click('a.build-link')
  await visible('#watch')
  // A shared trailer link can arrive without a browser gesture.
  await page.addInitScript(() => {
    const play = HTMLMediaElement.prototype.play
    HTMLMediaElement.prototype.play = function() {
      HTMLMediaElement.prototype.play = play
      return Promise.reject(new DOMException('Gesture required','NotAllowedError'))
    }
  })
  await page.goto(url+'#trailer',{waitUntil:'domcontentloaded'})
  await page.reload({waitUntil:'domcontentloaded'})
  await visible('button.start')
  const start = await page.locator('button.start').boundingBox()
  assert(Math.abs(start.x + start.width / 2 - width / 2) <= 1)
  assert(Math.abs(start.y + start.height / 2 - height / 2) <= 1)
  await click('button.start')
  await wait(() => document.querySelector('video').currentTime > .1)
  await click('.player .close')
  await page.addInitScript(() => {
    const getContext = HTMLCanvasElement.prototype.getContext
    HTMLCanvasElement.prototype.getContext = function(name, ...args) {
      return name === 'webgl2' ? null : getContext.call(this,name,...args)
    }
    Object.defineProperty(window,'localStorage',{get(){throw new Error('Storage disabled')}})
  })
  await page.goto(article+'?lang='+other)
  await visible('.languages [lang='+other+'][aria-pressed=true]')
  await click('.rail [value="1000"]')
  await visible('.scan-art.section .locator')
  await wait(() => document.querySelector('.xray').naturalWidth>0 && document.querySelector('.xray').src.endsWith('station.webp'))
  assert(![...requested].includes('/story/'+(film==='vertical'?'launch':'vertical')+'-rotation.mp4'))
  assert.deepEqual(failed, [])
  console.log(WEBKIT?'WebKit':'Chromium',width,height,film,'playback, captions, scan, comparisons, language, history and fallbacks passed')
})
