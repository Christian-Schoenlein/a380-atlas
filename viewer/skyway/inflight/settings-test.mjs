// Returning to the cabin preserves an open setting on the physical
// seat display as well as in the enlarged player, separately per seat.
import assert from 'node:assert/strict'
import {test,home,MOBILE} from '../qa.mjs'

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
  await visit('1A')
  await open('1A','home')
  const box=panel.locator('aside')
  const current=key=>panel.locator('aside .box.'+key)
  const glass=async()=>{
    const [[x,y],[right],[,bottom]]=corners
    const png=await page.screenshot({clip:{x:x*width,y:y*height,width:(right-x)*width,height:(bottom-y)*height}})
    return page.evaluate(async data=>{
      const img=new Image()
      img.src='data:image/png;base64,'+data
      await img.decode()
      const canvas=document.createElement('canvas'),c=canvas.getContext('2d')
      canvas.width=img.width;canvas.height=img.height
      c.drawImage(img,0,0)
      let count=0
      // The selected language is a wide amber stripe near the centre.
      const pixels=c.getImageData(0,0,img.width,img.height).data
      for(let p=0;p<pixels.length;p+=4){
        if(pixels[p]>155&&pixels[p+1]>100&&pixels[p]>pixels[p+2]+45)count++
      }
      return count/(img.height*img.width)
    },png.toString('base64'))
  }
  await tap('language')
  await current('language').waitFor()
  await close()
  await note('language-in-bed')
  assert.ok(await glass()>.012,'Language selection missing from the seat')
  await visit('2D')
  await open('2D','home')
  assert.equal(await box.isVisible(),false,'Settings leaked to another seat')
  await close()
  await visit('1A')
  await open('1A','home')
  await current('language').waitFor()
  await note('language-resumed')
  await press(panel.locator('[data-lang=de]'))
  assert.equal(await box.isVisible(),false)
  await tap('music')
  for(const key of ['volume','brightness','clock']){
    await tap(key)
    const slider=box.locator('input')
    if(key!=='clock')await slider.fill('51')
    await close(key!=='volume')
    await open('1A','music')
    await current(key).waitFor()
    if(key!=='clock')assert.equal(await slider.inputValue(),'51')
    assert.equal(await panel.locator('dialog').getAttribute('lang'),'de')
    await page.keyboard.press('Escape')
    assert.equal(await box.isVisible(),false)
  }
  await close()
  await open('1A','music')
  assert.equal(await box.isVisible(),false,'Explicitly dismissed setting reopened')
  await tap('off')
  await panel.waitFor({state:'detached'})
  await wait(350)
  await open('1A','home')
  assert.equal(await box.isVisible(),false)
  await close()
  console.log('Seat settings passed on the glass, returning, independent seats, history and power-off')
})
