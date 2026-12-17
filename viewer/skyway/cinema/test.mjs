import { chromium, webkit } from 'playwright'
import { build } from 'esbuild'
import { gpuFlags } from '../../qa-gpu.mjs'
import { open, readFile } from 'node:fs/promises'
import { icon } from '../symbols.js'
import path from 'node:path'
import { strict as assert } from 'node:assert'

const output = 'qa/skyway/cinema/'
const js = (
  await build({
    stdin: {
      contents: `import {mountCinema} from './index.js';Object.assign(window,{mountCinema})`,
      resolveDir: path.resolve('viewer/skyway/cinema'),
    },
    write: false,
    bundle: true,
    loader: { '.css': 'text' },
    minify: true,
  })
).outputFiles[0].text
const styles = await readFile(new URL('../ui.css', import.meta.url), 'utf8')
const nav = (await readFile(new URL('../index.html', import.meta.url), 'utf8'))
  .match(/<nav id="controls"[\s\S]+?<\/nav>/)[0]
  .replace(' hidden>', '>')
  .replace(/{{(\w+)}}/g, (_, name) => icon(name))
const shell = `<!doctype html><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<style>${styles}</style><main id="experience">
  <div id="panels"><div id="fixture"></div></div>
  ${nav}
</main><script>${js}</script>`
async function fixture(route) {
  const relative = decodeURIComponent(new URL(route.request().url()).pathname.slice(1))
  if (!relative) return route.fulfill({ contentType: 'text/html', body: shell })
  const file = path.resolve(
    process.env.FOLDER || (/^(cinema\/|story\/|trailer-)/.test(relative) ? 'build/skyway' : 'output/A380 Light'),
    relative,
  )
  if (file.endsWith('.mp4')) {
    const fd = await open(file)
    try {
      const { size } = await fd.stat()
      const range = route.request().headers().range || 'bytes=0-'
      const [, start, finish] = /bytes=(\d+)-(\d*)/.exec(range)
      const end = Math.min(Number(finish || size - 1), Number(start) + 2097151)
      const body = Buffer.alloc(end - Number(start) + 1)
      await fd.read(body, 0, body.length, Number(start))
      return await route.fulfill({
        body,
        status: 206,
        contentType: 'video/mp4',
        headers: { 'Accept-Ranges': 'bytes', 'Content-Range': `bytes ${start}-${end}/${size}` },
      })
    } finally {
      await fd.close()
    }
  }
  return route.fulfill({ path: file })
}
const configs = [
  [1440, 900],
  [390, 844],
  [844, 390],
  [320, 568],
  [1024, 768],
]
for (const engine of process.env.ENGINE ? [process.env.ENGINE] : ['chromium', 'webkit']) {
  const browser = await (engine === 'webkit'
    ? webkit.launch()
    : chromium.launch({ channel: 'chromium', args: gpuFlags }))
  try {
    for (const [width, height] of configs.slice(0, Number(process.env.N || 5))) {
      const mobile = width < 900
      const page = await browser.newPage({
        viewport: { width, height },
        isMobile: mobile,
        hasTouch: mobile,
      })
      const errors = []
      const requests = []
      page.setDefaultTimeout(7500)
      page.on('pageerror', (e) => errors.push(e.message))
      page.on('request', (req) => requests.push(req.url()))
      await page.route('https://a380.test/**', fixture)
      await page.goto('https://a380.test/')
      await page.evaluate(async () => {
        window.errors = []
        window.historyLog = []
        window.closeCount = 0
        window.ui = await mountCinema(document.getElementById('fixture'), {
          base: new URL('./cinema/', location.href).href,
          view: 'gallery',
          onError: (e) => errors.push(String(e)),
          onView: (v) => {
            historyLog.push(v)
            ui.setView(v)
          },
          onOpen3D: (v) => historyLog.push(v),
          onClose: () => closeCount++,
        })
        window.$ = (s) => document.querySelector('#fixture div').shadowRoot.querySelector(s)
      })
      const shot = async (key) => {
        await page.waitForTimeout(170)
        await page.screenshot({
          path: output + (engine === 'chromium' ? 'after' : 'webkit') + '-' + key + '-' + width + '.png',
        })
      }
      const click = async (sel) => (mobile ? page.tap(sel) : page.click(sel))
      const go = (view) => page.evaluate((view) => ui.setView(view), view)
      const last = () => page.evaluate(() => historyLog.at(-1))
      const read = (sel) => page.locator(sel).textContent()
      const thumb = (i) => page.locator('#wall button').nth(i)
      const ready = () =>
        page.waitForFunction(() =>
          [...$('#wall').querySelectorAll('img[src]')].every((i) => i.naturalWidth),
        )
      assert.equal(await page.locator('#wall button').count(), 485)
      await ready()
      await shot('wall')
      console.log(engine, width, 'initial requests', requests.length)
      assert.ok(requests.length < 65)
      await click('[data-view="gallery/25-21"]')
      assert.equal(await last(), 'gallery/25-21')
      await page.waitForFunction(() => $('#frame img:last-child').naturalWidth === 1920)
      await shot('gallery')
      await click('[data-action="model"]')
      assert.equal(await last(), 'model/25-21')
      await click('.zoom')
      await page.waitForFunction(() => $('#frame img:last-child').naturalWidth >= 3800)
      await shot('zoom')
      await page.keyboard.press('Escape')
      await page.waitForSelector('#canvas:not(.zoomed)')
      await click('.next')
      assert.equal(await last(), 'gallery/25-15')
      await page.keyboard.press('ArrowLeft')
      assert.equal(await last(), 'gallery/25-21')
      const x = width / 2,
        y = height / 2
      await page.mouse.move(x + 72, y)
      await page.mouse.down()
      await page.mouse.move(x - 72, y, { steps: 6 })
      await page.mouse.up()
      assert.equal(await last(), 'gallery/25-15')
      await page.mouse.dblclick(x, y)
      await page.waitForSelector('#canvas.zoomed')
      await page.keyboard.press('0')
      if (engine === 'chromium' && width === 390) {
        const cdp = await page.context().newCDPSession(page)
        const touch = (type, ...points) =>
          cdp.send('Input.dispatchTouchEvent', {
            type: 'touch' + type,
            touchPoints: points.map((px, id) => ({ x: px, y, id })),
          })
        await touch('Start', x - 24, x + 24)
        await touch('Move', x - 70, x + 70)
        await touch('End')
        await page.waitForSelector('#canvas.zoomed')
        await touch('Start', x)
        await touch('Move', x - 80)
        await touch('End')
        assert.equal(await last(), 'gallery/25-15')
        assert.ok(
          await page.evaluate(() => new DOMMatrix(getComputedStyle($('#frame')).transform).m41 < -70),
        )
        await page.keyboard.press('0')
        await touch('Start', x + 70)
        await touch('Move', x - 70)
        await touch('End')
        assert.equal(await last(), 'gallery/37-02')
        await cdp.detach()
      }
      await click('#photo .grid')
      assert.equal(await last(), 'gallery')
      if (width <= 980) await page.selectOption('select', 'Engines')
      else await click('[data-filter=Engines]')
      await ready()
      await shot('filtered')
      assert.equal(await thumb(0).getAttribute('data-view'), 'gallery/37-02')
      await page.evaluate(() => ($('#wall').scrollTop = 750))
      await page.waitForTimeout(50)
      const scroll = () => page.evaluate(() => $('#wall').scrollTop)
      const top = await scroll()
      await go('gallery/37-03')
      await page.keyboard.press('Escape')
      assert.equal(await scroll(), top)
      await page.keyboard.press('Escape')
      assert.equal(await page.evaluate(() => closeCount), 1)
      await go('films')
      await ready()
      assert.ok(await page.evaluate(() => $('#wall').scrollHeight <= $('#wall').clientHeight + 1))
      await shot('films')
      for (const id of ['launch', 'assembly', 'departure', 'motion', 'walk']) {
        await click('[data-view="films/' + id + '"]')
        const video = page.locator('video')
        assert.equal(await last(), 'films/' + id)
        await page.waitForFunction(() => $('video').currentTime > 0.04 || $('video').error)
        assert.equal(await video.evaluate((v) => v.error?.message), undefined)
        if (id === 'assembly') await shot('player')
        await click('#screen .grid')
        assert.equal(await video.count(), 0)
        if (width !== 390 && width !== 1440) break
      }
      await go('gallery/25-21')
      assert.equal(await read('#photo h2 span'), 'Above the clouds')
      await page.evaluate(() => ui.dispose())
      assert.equal(await page.locator('#fixture div').count(), 0)
      if (width === 1440) {
        await page.evaluate(async () => {
          window.ui = await mountCinema(document.getElementById('fixture'), {
            base: new URL('./cinema/', location.href).href,
            view: 'films/motion',
            onError: (e) => errors.push(String(e)),
          })
        })
        assert.ok(
          await page
            .locator('video')
            .getAttribute('src')
            .then((s) => s.includes('In%20motion.mp4')),
        )
        await go('gallery/50-14')
        await page.waitForFunction(() => $('#frame img:last-child').naturalWidth === 1920)
        assert.equal(await read('#photo h2 span'), 'En route')
        await go('gallery')
        await ready()
        assert.equal(await page.locator('#wall button').count(), 485)
        await page.evaluate(() => ui.dispose())
      }
      assert.deepEqual([...errors, ...(await page.evaluate(() => errors))], [])
      await page.close()
      console.log('passed', engine, width)
    }
  } finally {
    await browser.close()
  }
}
