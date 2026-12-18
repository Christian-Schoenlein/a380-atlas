// Run with FOLDER=build/flight7 against a site built with A380_OPERATOR_FILE,
// or set REMOTE to the root URL of the published site.
import { test, home, REMOTE, MOBILE, out } from './qa.mjs'
import assert from 'node:assert/strict'
import path from 'node:path'

await test(async ({page}) => {
  const de = process.env.LANGUAGE === 'de'
  const pages = de ? [['Impressum','impressum'],['Datenschutz','datenschutz']] :
    [['Legal notice','legal'],['Privacy policy','privacy']]
  await page.addInitScript(lang=>Object.defineProperty(navigator,'language',{value:lang}),de?'de-DE':'en-US')
  const sources = new Set()
  page.on('request', r => sources.add(new URL(r.url()).origin))
  const links = async selector => {
    const nav = page.locator(selector + ' .legal')
    await nav.waitFor()
    const labels = await nav.locator('a').evaluateAll(nodes => nodes.map(a => {
      const r = a.getBoundingClientRect()
      if (r.left < 0 || r.right > innerWidth || r.top < 0 || r.bottom > innerHeight ||
          !a.contains(document.elementFromPoint(r.x + r.width/2, r.y + r.height/2)))
        throw Error('Inaccessible link: '+a.textContent)
      return [a.innerText, new URL(a.href).pathname]
    }))
    assert.deepEqual(labels, pages.map(([title,file])=>[title.replace(' policy',''),'/'+file+'.html']))
  }
  await page.goto(home+'takes.html',{waitUntil:'domcontentloaded'})
  // Wait for the opening assets before leaving this page. The buttons alone
  // are available while WebKit can still cancel the in-flight requests.
  await page.waitForSelector('#stage.ready')
  await links('footer')
  assert.deepEqual(await page.evaluate(()=>Object.keys(localStorage)),[])
  await page.click('#list button:first-child')
  await page.click('#use')
  assert.equal(await page.evaluate(()=>localStorage.getItem('a380.opening')),'1')
  await page.click('#list button:last-child')
  await page.click('#use')
  assert.deepEqual(await page.evaluate(()=>Object.keys(localStorage)),[])
  if (REMOTE) {
    for (const [title] of pages) {
      const a=page.locator('footer .legal a',{hasText:title.replace(' policy','')})
      await a.focus()
      const [tab]=await Promise.all([page.waitForEvent('popup'),MOBILE?a.tap():page.keyboard.press('Enter')])
      try {
        await tab.waitForSelector('h1')
        assert.equal(await tab.locator('h1').innerText(),title)
        assert(await tab.evaluate(()=>window.opener===null))
      } finally { await tab.close() }
    }
  }
  for (const [title,file] of pages) {
    const url=home+file+'.html'
    await page.goto(url)
    assert.equal(await page.locator('h1').innerText(),title)
    assert(await page.locator('address a[href^="mailto:"]').count())
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
    assert.equal(await page.locator('script').count(),0)
    assert.equal(await page.locator('html').getAttribute('lang'),de?'de':'en')
    assert.equal(await page.locator('nav [hreflang]').getAttribute('hreflang'),de?'en':'de')
    if (file==='privacy'||file==='datenschutz') {
      assert.match(await page.innerText('main'),/a380.language/)
      // Check this specific use of a name, not the basis for ordinary page requests.
      const notice = await page.locator('#boarding-passes').evaluate(heading=>{
        const paragraphs=[]
        for(let el=heading.nextElementSibling;el?.tagName==='P';el=el.nextElementSibling)
          paragraphs.push(el.textContent)
        return paragraphs.join(' ')
      })
      assert.match(notice, de ? /Art\. 6 Abs\. 1 lit\. f DSGVO/ : /Article 6\(1\)\(f\) GDPR/)
      assert.match(notice, de ? /berechtigtes Interesse/ : /legitimate interest/)
      assert.match(notice, de ? /Spitznamen/ : /nickname/)
      assert.match(notice,/QR/)
    }
    if (file==='privacy') assert.match(await page.innerText('main'),/Cloudflare Pages and R2/)
    if (title==='Datenschutz') assert.match(await page.locator('main').innerText(),/Cloudflare Pages und R2/)
    await page.screenshot({path:path.join(out,title+'.png'),mask:[page.locator('address'),page.locator('p:has-text("Identifikationsnummer"),p:has-text("VAT identification")')]})
  }
  // Exercise the tour last. The aircraft keeps streaming artwork after
  // Escape, so a forced page navigation here would interrupt those requests.
  await page.goto(home,{waitUntil:'domcontentloaded'})
  await page.waitForSelector('body[data-ready]:not([data-boot]) #explore')
  await page.waitForTimeout(1000)
  for (const [width,height] of [[320,568],[375,667],[390,844],[844,390],[1024,768],[1440,900]]) {
    await page.setViewportSize({width,height})
    await page.waitForTimeout(120)
    await links('body >')
    const a=await page.locator('#landing').boundingBox(), b=await page.locator('body>.legal').boundingBox()
    assert(a.y+a.height<=b.y || b.x+b.width<=a.x, 'Control overlap at '+width)
  }
  await page.setViewportSize(MOBILE?{width:390,height:844}:{width:1440,height:900})
  await page.click('#browse')
  await page.waitForTimeout(450)
  await links('#directory >')
  await page.click('#cancel')
  await page.waitForTimeout(400)
  await page.click('#explore')
  await page.locator('body[data-view=tour]').waitFor()
  await page.locator('body>.legal').waitFor({state:'hidden'})
  // Let the tour start and exit through its own controls. Navigating away
  // mid-decode makes WebKit report cancelled artwork as a failed load.
  await page.waitForFunction(()=>Number(document.getElementById('time').value)>2,null,{timeout:60000})
  await page.keyboard.press('Escape')
  await page.waitForSelector('body[data-ready=flight]')
  assert.deepEqual([...sources].filter(s=>s!=='null'),[new URL(home).origin])
  assert.equal((await page.context().cookies()).length,0)
  console.log('Legal links, opening preference and first-party requests passed')
})
