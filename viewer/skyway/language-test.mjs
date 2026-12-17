// Run with FOLDER=build/flight7 after compiling with A380_OPERATOR_FILE.
import assert from 'node:assert/strict'
import {test, home} from './qa.mjs'

await test(async ({page}) => {
  page.setDefaultTimeout(12000)
  const open = async path => {
    await page.goto(home + path, {waitUntil:'domcontentloaded'})
    await page.waitForSelector('body[data-ready]')
  }
  const menu = async () => {
    await page.click('#menu')
    await page.waitForSelector('#directory[open]')
  }
  const switchTo = async lang => {
    await page.click('.language [lang='+lang+']')
    await page.waitForSelector('html[lang='+lang+'] #directory[open] [lang='+lang+'][aria-pressed=true]')
  }
  const search = async (term, view) => {
    await page.fill('#lookup input',term)
    await page.waitForSelector('#matches a[data-view="'+view+'"]')
    return page.locator('#matches a[data-view="'+view+'"]').innerText()
  }
  await page.addInitScript(()=>Object.defineProperty(navigator,'language',{value:'de-CH'}))
  await open('#about')
  assert.match(await page.innerText('.about'),/digitale Rekonstruktion/)
  assert.equal(await page.evaluate(()=>localStorage.length),0)
  await menu()
  await page.click('#tabs button[value=systems]')
  for (const [width,height] of [[320,568],[357,675],[375,667],[390,844],[700,375],[740,360],[844,390],[820,1180],[980,700],[1440,900]]) {
    await page.setViewportSize({width,height})
    await page.waitForTimeout(100)
    const bad = await page.evaluate(()=>{
      const nodes=Array.from(document.querySelectorAll('#directory .dir-head button:not([hidden])'))
      return nodes.filter(el=>{
        const r=el.getBoundingClientRect()
        return r.left<0 || r.right>innerWidth || el.scrollWidth>el.clientWidth+1 ||
          nodes.some(other=>{
            if (other===el) return false
            const o=other.getBoundingClientRect()
            return r.x<o.right && o.x<r.right && r.y<o.bottom && o.y<r.bottom
          })
      }).map(el=>el.id||el.textContent)
    })
    assert.deepEqual(bad,[], 'Overlapping menu at '+width+' '+bad.join(', '))
  }
  await switchTo('en')
  assert.equal(await page.innerText('#tabs [aria-pressed=true]'),'Engineering')
  assert.equal(await page.evaluate(()=>localStorage.getItem('a380.language')),'en')
  await page.click('#find')
  assert.match(await search('Triebwerk','model/42-01'),/Engines/)
  assert.match(await search('Sitz 71A','sit/71A'),/Seat 71A/)
  await switchTo('de')
  assert.equal(await page.inputValue('#lookup input'),'Sitz 71A')
  assert.match(await search('Seat 71A','sit/71A'),/Sitz 71A/)
  assert.match(await search('Fluegel','model/09-01'),/Tragfläche/)
  await page.click('#cancel')
  await page.waitForSelector('#directory',{state:'hidden'})
  await page.waitForSelector('html[lang=de] body[data-ready=about]')
  assert.equal(new URL(page.url()).hash,'#about')
  await open('?lang=en#about')
  assert.match(await page.innerText('.about'),/digital reconstruction/)
  await menu()
  await switchTo('de')
  await page.click('#cancel')
  await page.waitForSelector('html[lang=de] body[data-ready=about]')
  assert.notEqual(new URL(page.url()).searchParams.get('lang'),'en')
  await open('#model/25-15')
  const frame=page.frameLocator('#panels iframe')
  await frame.locator('html[lang=de]').waitFor()
  await frame.getByText('Werkzeuge',{exact:true}).first().waitFor({timeout:30000})
  await page.goto(home+'takes.html?take=10&lang=de')
  await page.waitForSelector('#list button')
  assert.equal(await page.innerText('#compare'),'Vergleichen')
  await page.click('#compare')
  await page.click('#list button:first-child')
  await page.click('#use')
  assert.equal(await page.innerText('#use'),'Aktiv')
  assert.equal(new URL(await page.getAttribute('#watch','href'),page.url()).searchParams.get('take'),'1')
  await page.addInitScript(()=>Object.defineProperty(window,'localStorage',{get:()=>{throw new Error('Storage disabled')}}))
  await open('?lang=de#about')
  await menu()
  await switchTo('en')
  await page.click('#cancel')
  await page.waitForSelector('html[lang=en] body[data-ready=about]')
  assert.equal(new URL(page.url()).searchParams.get('lang'),'en')
  console.log('Language, controls, search, history, inspector, animation picker and blocked storage passed.')
})
