// Both the on-screen arrow and the browser gesture must return to the
// chosen view in context, even when leaving by way of a search result.
import {test,home,MOBILE} from './qa.mjs'
import assert from 'node:assert/strict'
await test(async({page,shot})=>{
  page.setDefaultTimeout(20000)
  const click=async selector=>page.locator(selector).first()[MOBILE?'tap':'click']()
  const directory='#directory[open]'
  const settle=()=>page.waitForTimeout(330)
  async function ready(hash){
    await page.waitForFunction(hash=>{
      const key=location.hash.slice(1)||'home'
      return !document.querySelector('#directory').open&&document.body.dataset.ready&&
        !document.body.hasAttribute('aria-busy')&&key.startsWith(hash)
    },hash,{timeout:49000})
  }
  async function saved(){
    return page.evaluate(()=>({
      section:document.querySelector('#tabs [aria-pressed=true]').value,
      top:Math.round(document.querySelector('#shelves').scrollTop),
      query:document.querySelector('#lookup input').value,
      count:document.querySelector('#matches').childElementCount,
      selected:document.activeElement?.dataset.view,
    }))
  }
  async function check(previous,selected){
    await page.locator(directory).waitFor()
    if(previous.query)await page.locator('#matches [data-view="'+selected+'"]').waitFor()
    await settle()
    const state=await saved()
    assert.equal(state.section,previous.section)
    assert.equal(state.selected,selected)
    if(previous.query){
      assert.equal(state.query,previous.query)
      assert.equal(state.count,previous.count)
    }
    assert.ok(Math.abs(state.top-previous.top)<2,JSON.stringify({previous,state,history:await page.evaluate(()=>history.state)}))
    console.log('Restored',state.section,selected,state.top,state.query)
  }
  const visit=async dest=>{
    const a=page.locator('#directory [data-view="'+dest+'"]:visible').first()
    await page.waitForTimeout(460)
    await a.scrollIntoViewIfNeeded()
    await settle()
    const before=await saved()
    await a[MOBILE?'tap':'click']()
    await ready(dest)
    return before
  }
  await page.goto(home+'#flight')
  await ready('flight')
  for(const [section,dest] of [['cabin','model/01-35'],['systems','model/42-01'],['library','scan']]){
    await click('#menu')
    await click('#tabs [value='+section+']')
    const before=await visit(dest)
    await click('#back')
    await check(before,dest)
    await shot(section)
    await page.goForward()
    await ready(dest)
    await page.goBack()
    await check(before,dest)
    await click('#cancel')
    await ready('flight')
  }
  await click('#menu')
  await click('#tabs [value=library]')
  const library=await visit('gallery')
  const wall=page.locator('#panels #wall')
  const dropdown=page.locator('#panels #compact select')
  if(await dropdown.isVisible())await dropdown.selectOption({label:'On board'})
  else await click('#panels [data-filter="On board"]')
  const tile=wall.locator('button').nth(31)
  await tile.scrollIntoViewIfNeeded()
  await settle()
  const position=await wall.evaluate(el=>el.scrollTop)
  const photo=await tile.getAttribute('data-view')
  assert(position>0)
  await tile[MOBILE?'tap':'click']()
  await ready(photo)
  await click('#panels [data-action=model]')
  await ready(photo.replace('gallery/','model/'))
  await click('#back')
  await ready(photo)
  await click('#back')
  await ready('gallery')
  await wall.waitFor({state:'visible'})
  await settle()
  await shot('restored-album')
  const resumed=await wall.evaluate(el=>({filter:el.getRootNode().querySelector('select').value,top:el.scrollTop,selected:el.getRootNode().activeElement?.dataset.view}))
  assert.equal(resumed.filter,'On board')
  assert.equal(resumed.selected,photo)
  assert(Math.abs(resumed.top-position)<2,JSON.stringify({position,resumed}))
  await click('#back')
  await check(library,'gallery')
  await click('#cancel')
  await ready('flight')
  console.log('Restored gallery grid',photo,resumed.top)
  await click('#inside')
  await click('#find')
  await page.locator('#lookup input').fill('seat')
  await click('#matches button')
  const target=await page.locator('#matches a').nth(78).getAttribute('data-view')
  const before=await visit(target)
  await click('#back')
  await check(before,target)
  await shot('search')
  await page.reload()
  await check(before,target)
  await click('#find')
  assert.equal((await saved()).section,'cabin')
  await click('#cancel')
  await ready('flight')
  await click('#inside')
  await visit('model/24-19')
  await click('#back')
  await page.locator(directory).waitFor()
  await visit('model/01-47')
  await click('#back')
  await page.locator(directory).waitFor()
  await click('#tohome')
  await ready('home')
  console.log('Repeated navigation and reload passed')
})
