// Run against a production folder. Inspect the rendered glass through
// actual screen pixels, independent of the interactive panel's saved page.
import assert from 'node:assert/strict'
import {test,home,MOBILE,REMOTE} from '../qa.mjs'

await test(async({page,shot,width,height})=>{
  const wait=ms=>page.waitForTimeout(ms)
  const panel=page.locator('#seatback')
  const press=b=>b.first()[MOBILE?'tap':'click']()
  const tap=k=>press(panel.locator('[data-act="'+k+'"]'))
  const visible=k=>panel.locator('[data-page="'+k+'"]').waitFor()
  const note=async key=>{if(process.env.RECORD)await shot(key)}
  let corners
  async function visit(seat){
    await page.goto(home+'#bed/'+seat+'/27-01')
    await page.waitForFunction(()=>document.querySelector('iframe')?.contentDocument?.querySelector('#aircraft')?.dataset.stream==='complete',null,{timeout:85000})
    const frame=page.frames().find(f=>f.url().includes('model.html'))
    await frame.waitForFunction(()=>!document.body.hasAttribute('aria-busy')&&!document.body.classList.contains('waiting'))
    await wait(670)
  }
  async function open(id,view){
    if(MOBILE)await page.touchscreen.tap(width*.5,height*.467)
    else await page.mouse.click(width*.5,height*.467)
    await visible(view)
    const screen=await page.evaluate(()=>history.state.screen)
    assert.equal(screen.key,id)
    corners=screen.corners
    await wait(570)
  }
  async function close(back=false){
    if(back)await page.evaluate(()=>history.back())
    else await tap('leave')
    await panel.waitFor({state:'detached'})
    await wait(270)
  }
  async function check(kind){
    // Both first-class beds face their screen head on. Sample a small patch
    // of each cover, the gold category selector and the off-white page.
    const [[l,top],[r],[,bottom]]=corners
    const png=await page.screenshot({clip:{x:l*width,y:top*height,width:(r-l)*width,height:(bottom-top)*height}})
    const [red,blue,peach,filter,paper]=await page.evaluate(async data=>{
      const img=new Image()
      img.src='data:image/png;base64,'+data
      await img.decode()
      const canvas=document.createElement('canvas'),c=canvas.getContext('2d')
      canvas.width=img.width;canvas.height=img.height
      c.drawImage(img,0,0)
      function sample(x,y){
        const pixels=c.getImageData(Math.round(x*img.width)-2,Math.round(y*img.height)-2,4,4).data
        return [0,1,2].map(channel=>{
          let sum=0
          for(let i=channel;i<pixels.length;i+=4)sum+=pixels[i]
          return Math.round(sum/16)
        })
      }
      return [sample(.08,.36),sample(.08,.56),sample(.08,.76),sample(.35,.30),sample(.65,.53)]
    },png.toString('base64'))
    console.log(kind,{red,blue,peach,filter,paper})
    if(kind==='off'){
      assert(Math.max(...paper)<90,'A late cover download turned the monitor back on')
      return
    }
    assert(Math.min(...paper)>150,'Expected the pale catalogue on the physical display')
    if(kind==='music'){
      assert(red[0]>red[2]+25&&blue[2]>blue[0]+40&&peach[0]>peach[2]+10,'Missing or misordered album covers')
    }else assert(filter[0]>filter[2]+60,'Missing category selector')
  }

  await visit('1A')
  await open('1A','home')
  if(!REMOTE)await page.route('**/cover-2.webp',async route=>{
    await wait(870)
    await route.fallback()
  },{times:1})
  await tap('music')
  await visible('music')
  await close(true)
  await wait(700)
  await note('01-music-fast-return')
  await check('music')

  await visit('2D')
  await open('2D','home')
  await tap('language')
  await press(panel.locator('[data-lang=de]'))
  await tap('movies')
  await visible('movies')
  const filter=panel.locator('[data-select=filter]'),sort=panel.locator('[data-select=sort]')
  await filter.selectOption('machines')
  await sort.selectOption('length')
  await close()
  await note('02-filtered-films')
  await check('movies')
  await open('2D','movies')
  assert.equal(await panel.locator('dialog').getAttribute('lang'),'de')
  assert.equal(await filter.inputValue(),'machines')
  assert.equal(await sort.inputValue(),'length')
  assert.deepEqual(await panel.locator('[data-item]').evaluateAll(nodes=>nodes.map(el=>el.dataset.item)),['assembly','motion'])
  await filter.selectOption('all')
  const list=panel.locator('.rows')
  const end=await list.evaluate(el=>{el.scrollTop=el.scrollHeight;return el.scrollTop})
  assert(end>0)
  await close(true)
  await check('movies')
  await open('2D','movies')
  assert(Math.abs(await list.evaluate(el=>el.scrollTop)-end)<2,'Movie list jumped back to the top')
  await note('03-scroll-restored')
  // Hold a poster past close, immediate reopen and power-off. A delayed
  // refresh from the previous panel must never overwrite that decision.
  let release
  const held=new Promise(resolve=>{release=resolve})
  if(!REMOTE)await page.route('**/cover-3.webp',async route=>{
    await held
    await route.fallback()
  },{times:1})
  await tap('music')
  await visible('music')
  await close(true)
  await open('2D','music')
  await tap('off')
  await panel.waitFor({state:'detached'})
  release()
  await wait(500)
  await check('off')
  await open('2D','home')
  await close()

  await visit('1A')
  await check('music')
  await open('1A','music')
  await note('04-music-restored')
  assert.equal(await panel.locator('dialog').getAttribute('lang'),'en')
  assert.equal(await panel.locator('[data-item]').count(),3)
  await close()
})
