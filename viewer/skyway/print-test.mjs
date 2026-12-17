// Follow a print through both public libraries, including the actual Save
// gesture and the file downloaded from the viewer. Use the packaged edition.
import {test,home,out,MOBILE,FOLDER,REMOTE} from './qa.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
const hash=data=>createHash('sha256').update(data).digest('hex')
const key=process.env.PRINT||'25-21'
await test(async({page,shot})=>{
  const click=el=>el[MOBILE?'tap':'click']({timeout:18000})
  const matches=[]
  page.on('response',resp=>{
    if(resp.url().includes('/4K/'))matches.push([decodeURIComponent(resp.url()),resp.status()])
  })
  await page.goto(home+'#photo/'+key)
  const frame=page.frameLocator('iframe')
  await click(frame.locator('.commands'))
  const save=frame.locator('#open')
  await save.waitFor({state:'visible'})
  const [href,download]=await save.evaluate(a=>[a.href,a.download])
  assert(href.includes('/4K/'),href)
  assert(download.endsWith('.webp'),download)
  assert.equal(download,decodeURIComponent(href.split('/').pop()))
  const contents=await fs.readFile(path.join(FOLDER,'4K',download))
  assert.equal(contents.toString('ascii',8,12),'WEBP')
  if(REMOTE){
    // Download navigations bypass the in-memory Playwright fixture, so
    // use the actual origin for this check, including the saved filename.
    const downloaded=page.waitForEvent('download',{timeout:30000})
    await click(save)
    const file=await downloaded
    assert.equal(file.suggestedFilename(),download)
    assert.equal(hash(contents),hash(await fs.readFile(await file.path())))
    await file.delete()
  }
  await page.goto(home+'#gallery/'+key)
  await click(page.locator('#panels .zoom'))
  const image=page.locator('#panels #frame img[src*="4K/"]')
  await image.waitFor({state:'visible',timeout:30000})
  const [url,w,h]=await image.evaluate(async img=>{await img.decode();return [img.currentSrc,img.naturalWidth,img.naturalHeight]})
  assert.equal(url,href)
  assert.equal(w,3840)
  assert(matches.some(([url,status])=>url===decodeURIComponent(href)&&status===200),JSON.stringify(matches))
  await page.waitForTimeout(380)
  await shot('print')
  console.log(key,download,w,h,contents.length,'bytes',hash(contents))
  await fs.writeFile(path.join(out,'print.json'),JSON.stringify({href,download,w,h,matches,digest:hash(contents)}))
},{acceptDownloads:true})
