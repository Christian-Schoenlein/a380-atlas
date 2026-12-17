import { verify, bounds, pinch } from './verify.mjs'
import { chromium, webkit } from 'playwright'
import { build } from 'esbuild'
import { resolve } from 'node:path'
import { mkdir, readFile } from 'node:fs/promises'
import assert from 'node:assert/strict'
import { inflateSync } from 'node:zlib'
const out = 'qa/skyway/plate'
await mkdir(out, { recursive: true })
const assets = 'build/skyway/plate'
const cutaway = 'output/A380 Light/Atlas/Cutaway'
const bundle = (
  await build({
    entryPoints: ['viewer/skyway/plate/index.js', 'viewer/skyway/plate/tiles.js'],
    outdir: out,
    minify: true,
    bundle: true,
    write: false,
    loader: { '.css': 'text' },
    format: 'esm',
    target: ['safari17', 'chrome116', 'firefox121'],
  })
).outputFiles
const meta = JSON.parse(inflateSync(await readFile(assets + '/plate.bin')))
const html = `<!doctype html><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"><style>body{margin:0;background:#08121f}#host{position:absolute;inset:0;overflow:hidden}.app{position:absolute;top:16px;width:44px;height:44px;display:grid;place-items:center;background:rgba(8,18,31,.76);border:1px solid #ffffff24;border-radius:50%;color:#f7faff;font:500 24px/1 system-ui;box-sizing:border-box}</style><main id="host"></main><div class="app" style="left:18px">‹</div><div class="app" style="right:18px;font-size:17px">•••</div>
<script type="module">import {mountPlate} from './index.js'; window.routes=[];window.views=[];window.scans=[];window.mount=async(view)=>window.app=await mountPlate(document.querySelector('#host'),{base:new URL('./plate/',location.href),view,onView:x=>views.push(x),onError:e=>console.error(e),onOpen3D:x=>routes.push(x),onScan:x=>scans.push(x)}); await mount('')</script>`
const engines = {
  wide: [chromium, false],
  phone: [webkit, true],
  touch: [chromium, true],
  desktop: [webkit, false],
}
for (const k of process.argv.slice(2).length ? process.argv.slice(2) : ['wide', 'phone']) {
  const [engine, phone] = engines[k]
  const browser = await engine.launch({ headless: true, ...(engine === chromium ? { channel: 'chromium' } : {}) })
  const page = await browser.newPage({
    viewport: phone ? { width: 390, height: 844 } : { width: 1440, height: 900 },
    isMobile: phone,
    hasTouch: phone,
    deviceScaleFactor: +process.env.DPR || 1,
  })
  const errors = [],
    requested = []
  page.on('pageerror', (e) => {
    errors.push(e.message)
    console.error(e.stack)
  })
  page.on('console', (m) => {
    if (m.type() === 'error') {
      errors.push(m.text())
      console.error(m.text())
    }
  })
  await page.route('**/*', async (r) => {
    const u = new URL(r.request().url()),
      file = u.pathname.slice(1)
    if (u.hostname !== 'test.local') return r.abort()
    if (!file) return r.fulfill({ contentType: 'text/html', body: html })
    if (['index.js', 'tiles.js'].includes(file))
      return r.fulfill({
        contentType: 'text/javascript',
        body: bundle.find((b) => b.path.endsWith('/' + file)).text,
      })
    if (file === 'favicon.ico') return r.fulfill({ status: 204 })
    requested.push(file)
    const target = file.startsWith('plate/')
      ? resolve(assets, file.slice(6))
      : resolve(cutaway, file.replace('Atlas/Cutaway/', ''))
    if (!target.startsWith(resolve(assets) + '/') && !target.startsWith(resolve(cutaway) + '/')) return r.abort()
    return r.fulfill({ path: target })
  })
  page.setDefaultTimeout(5000)
  const $ = (q) => page.locator(q),
    key = (k) => page.keyboard.press(k)
  const click = async (q) => (phone ? $(q).tap() : $(q).click())
  const ready = async () => {
    await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))))
    await page.waitForFunction(
      () => document.querySelector('#host div')?.shadowRoot?.getElementById('picture')?.dataset.settled === 'true',
      null,
      { timeout: 6000 },
    )
    return $('#picture').evaluate((s) => ({ ...s.dataset }))
  }
  const go = async (view) => {
    await page.evaluate((v) => app.setView(v), view)
    return ready()
  }
  const snap = async (name) => {
    const s = await ready()
    await page.waitForTimeout(210)
    await page.screenshot({ path: out + '/after-' + k + '-' + name + '.png' })
    return s
  }
  try {
    await page.goto('https://test.local/')
    const s = await snap('home')
    console.log(k, 'boot', requested, s)
    assert.ok(requested.every((x) => x === 'plate/plate.bin' || x.endsWith('.jpg')))
    await click('#index')
    await snap('list')
    await click('[data-index="3"]')
    await snap(3)
    for (const n of [24, 33, 40]) {
      const state = await go(String(n))
      assert.equal(+state.mark, n)
      await snap(n)
    }
    await go('p2670,10230')
    await snap('part')
    await click('#index')
    await click('#parts')
    await $('#query').fill('71A')
    await snap('search')
    await click('[data-part="1029"]')
    assert.equal((await ready()).selected, '1029')
    await snap('seat')
    await click('#scan')
    assert.deepEqual(await page.evaluate(() => scans), ['scan/71A'])
    await click('#isolate')
    assert.deepEqual(await page.evaluate(() => routes), ['part/1029'])
    await click('#fit')
    await ready()
    await click('#turn')
    await snap('turned')
    if (k === 'touch') await pinch(page, go, ready)
    if (process.env.DEEP) await verify({ page, meta, go, ready, click, key, phone, snap })
    if (process.env.BOUNDS) await bounds({ page, go })
    assert.deepEqual(errors, [])
  } catch (e) {
    console.error(k, e.stack)
    await page.screenshot({ path: out + '/failure-' + k + '.png' })
    process.exitCode = 1
  } finally {
    await browser.close()
  }
}
