// From the repository root, run DEEP=1 BOUNDS=1 TOUR=1 node viewer/skyway/sections/test.mjs.
// The local harness supplies only two corner controls to stand in for the parent shell.
import { chromium, webkit } from 'playwright'
import { build } from 'esbuild'
import { resolve } from 'node:path'
import { mkdir, readFile } from 'node:fs/promises'
import assert from 'node:assert/strict'
import { inflateSync } from 'node:zlib'
const out = 'qa/skyway/sections'
await mkdir(out, { recursive: true })
const assets = resolve(process.env.FOLDER || 'build/skyway', 'sections')
const bundle = (
  await build({
    entryPoints: ['viewer/skyway/sections/index.js', 'viewer/skyway/sections/geometry.js'],
    outdir: out,
    bundle: true,
    write: false,
    loader: { '.css': 'text' },
    format: 'esm',
  })
).outputFiles
const html = `<!doctype html><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"><style>body{margin:0;background:#08121f}#host{position:absolute;inset:0;overflow:hidden}.app{position:absolute;top:16px;width:44px;height:44px;display:grid;place-items:center;background:rgba(8,18,31,.76);border:1px solid #ffffff24;border-radius:50%;color:#f7faff;font:500 24px/1 system-ui;box-sizing:border-box}</style><main id="host"></main><div class="app" style="left:18px">‹</div><div class="app" style="right:18px;font-size:17px">•••</div>
<script type="module">import {mountSections} from './index.js'; window.routes=[];window.views=[]; window.mount=async(view)=>window.app=await mountSections(document.querySelector('#host'),{base:new URL('./',location.href),view,onView:x=>views.push(x),onError:e=>console.error(e),onOpen3D:x=>routes.push(x)}); await mount('scan')</script>`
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
    if (file.endsWith('.js'))
      return r.fulfill({
        contentType: 'text/javascript',
        body: bundle.find((b) => b.path.endsWith('/' + file)).text,
      })
    if (file === 'favicon.ico') return r.fulfill({ status: 204 })
    requested.push(file)
    const target = resolve(assets, file)
    if (!target.startsWith(resolve(assets) + '/')) return r.abort()
    return r.fulfill({ path: target })
  })
  page.setDefaultTimeout(5000)
  const $ = (q) => page.locator(q),
    key = (k) => page.keyboard.press(k)
  const click = async (q) => (phone ? $(q).tap() : $(q).click())
  const ready = async () => {
    await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))))
    await page.waitForFunction(
      () => document.querySelector('#host div')?.shadowRoot?.getElementById('sheet')?.dataset.ready === 'true',
      null,
      { timeout: 6000 },
    )
    return $('#sheet').evaluate((s) => ({ ...s.dataset }))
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
  const choose = async (name) => {
    if (await $('#sheetPicker').isVisible()) await click('#sheetPicker')
    await click('button[data-sheet=' + name + ']:visible')
    await ready()
  }
  try {
    await page.goto('https://test.local/')
    const s = await snap('Scan')
    console.log(k, 'boot', requested, s)
    assert.equal(s.station, '24064')
    for (const name of ['Profile', 'Front', 'Plan', 'Decks', 'Stations']) {
      await choose(name)
      await snap(name)
    }
    await go('seat/71A')
    await snap('71A')
    await click('#sliceSeat')
    const cut = await snap('71A-cut')
    assert.equal(cut.station, '28880')
    assert(cut.part.startsWith('71A · '))
    await click('#partSeat')
    assert.deepEqual(await page.evaluate(() => routes), ['sit/71A'])
    await click('#layers')
    await snap('Layers')
    await click('[data-layer=paths]')
    await click('#fit')
    await snap('Lines')
    await click('#parts')
    await snap('Parts')
    await click('#partsPaneClose')
    await click('#export')
    await snap('Export')
    await click('#saveCutClose')
    await click('#where')
    await snap('Finder')
    await click('#finderClose')
    await click('#help')
    await snap('Help')
    await click('#aboutClose')
    await go('profile')
    await click('#rotate')
    await snap('Rotate')
    if (phone) {
      await click('#sheetPicker')
      await snap('Picker')
      await click('#pickerClose')
    }
    if (process.env.DEEP) {
      const rows = JSON.parse(inflateSync(await readFile(assets + '/scan.bin'))).stations
      const book = JSON.parse(inflateSync(await readFile(assets + '/book.bin')))
      const layer = async (k, v) => {
        await click('#layers')
        await click('[data-' + k + '=' + v + ']')
        return ready()
      }
      const locate = async (value) => {
        if (!(await $('#finder').isVisible())) await click('#where')
        await $('#goto').fill(value)
        await key('Enter')
        return ready()
      }
      const step = async (d, n) => {
        const a = +(await ready()).section
        await click(d)
        assert.equal(+(await ready()).section, a + n)
      }
      const point = async (fx, fy) => {
        const r = await $('#sheet').boundingBox()
        const pt = [Math.round(r.x + r.width * fx), Math.round(r.y + r.height * fy)]
        await (phone ? page.touchscreen.tap(...pt) : page.mouse.click(...pt))
        return pt
      }
      const drag = async (a, b) => {
        await page.mouse.move(...a)
        await page.mouse.down()
        await page.mouse.move(...b, { steps: 10 })
        await page.mouse.up()
      }
      const download = async (id, ext, partial) => {
        const event = page.waitForEvent('download')
        await click(id)
        const result = await event
        const name = result.suggestedFilename()
        assert.equal(name.endsWith('.' + ext), true)
        assert.equal(name.includes('-part-'), partial)
        const text = await readFile(await result.path(), 'utf8')
        const n = Number(
          (await $('#saveMeta').innerText())
            .split(' · ')
            .at(-1)
            .match(/[0-9,]+/)[0]
            .replaceAll(',', ''),
        )
        if (ext === 'dxf') assert.equal((text.match(/\r\nLINE\r\n/g) || []).length, n)
        else assert.equal((text.match(/M-?\d+ -?\d+L-?\d+ -?\d+/g) || []).length, n)
        console.log(k, name, text.length, n)
      }
      await go('scan/24.064')
      await layer('layer', 'photo')
      // Station 81 crosses the cushion only. The plate shows the entire
      // seat back. Both should select the same seat without shifting to a
      // neighbouring section or fabricating additional CAD geometry.
      for (const [seat, y, z] of [['65F', -0.26, 6.29], ['65G', -0.77, 5.94], ['65F', -0.26, 5.57]]) {
        const sheet = $('#sheet')
        await page.waitForTimeout(360)
        const point = await sheet.evaluate((el, [u, v]) => [
          el.clientWidth / 2 + (u - el.dataset.x) * el.dataset.scale,
          el.clientHeight / 2 - (v - el.dataset.y) * el.dataset.scale
        ], [y, z])
        await sheet[phone ? 'tap' : 'click']({ position: { x: point[0], y: point[1] } })
        await page.waitForTimeout(150)
        assert.equal((await ready()).part, seat + ' · Economy')
        assert.equal(await $('#partSeat').isVisible(), true)
        assert.equal((await ready()).station, '24064')
        assert.equal(await page.evaluate(() => views.at(-1)), 'scan/24.064/' + seat)
      }
      await snap('VisibleSeat')
      await click('#partSeat')
      assert.equal(await page.evaluate(() => routes.at(-1)), 'sit/65F')
      await go('scan/24.064/65G')
      assert.equal((await ready()).part, '65G · Economy')
      await click('#unpick')
      await layer('bounds', 'span')
      assert.equal((await ready()).bounds, 'span')
      await layer('layer', 'edges')
      await snap('Overlay')
      await click('#parts')
      await $('#filter').fill('Centre wing box')
      await click('#partList details:visible button:visible >> nth=0')
      assert.ok((await ready()).part)
      await snap('Part')
      await click('#export')
      await download('#saveDxf', 'dxf', true)
      await download('#saveSvg', 'svg', true)
      await click('[data-scope=all]')
      await download('#saveSvg', 'svg', false)
      await download('#saveDxf', 'dxf', false)
      await click('#saveCutClose')
      await click('#unpick')
      await layer('bounds', 'body')
      await locate('FR 42')
      assert.equal(await $('#location').innerText(), 'Frame 42')
      await step('#following', 1)
      await step('#prior', -1)
      await locate('80.0')
      assert.equal(await $('#goto').getAttribute('aria-invalid'), 'true')
      const nose = await locate('2,81 m')
      assert.equal(nose.station, '2810')
      const hit = await page.evaluate(
        async (scan) => {
          const { decodeSection } = await import('./geometry.js')
          const row = scan.stations.find((r) => r.mm === 2810)
          const cut = decodeSection(row, new Uint8Array(await (await fetch(row.file)).arrayBuffer()), scan, [])
          const s = document.querySelector('#host div').shadowRoot.querySelector('#sheet')
          const q = [...cut.sections.values()].find((x) => x.x0 >= -1.6 && x.x1 <= 1.6 && x.y0 >= 5.6 && x.y1 < 7.7)
          const [u, v] = cut.raw.slice(q.first + 1, q.first + 3)
          const r = s.getBoundingClientRect()
          return [
            r.x + r.width / 2 + (u / scan.units_per_m - s.dataset.x) * s.dataset.scale,
            r.y + r.height / 2 - (v / scan.units_per_m - s.dataset.y) * s.dataset.scale,
          ]
        },
        JSON.parse(inflateSync(await readFile(assets + '/scan.bin'))),
      )
      await (phone ? page.touchscreen.tap(...hit) : page.mouse.click(...hit))
      assert.ok((await ready()).part)
      await click('#unpick')
      await click('#rule')
      const a = await point(0.21, 0.56),
        b = await point(0.61, 0.65)
      const metric = await snap('Measure')
      assert.equal(metric.measure, '2')
      const dist = Math.hypot(a[0] - b[0], a[1] - b[1]) / +metric.scale
      assert(Math.abs(parseFloat(await $('#hint').innerText()) - dist) < 0.018)
      await click('#metric')
      assert(Math.abs(parseFloat(await $('#hint').innerText()) - dist / 0.3048) < 0.06)
      await click('#metric')
      await click('#rule')
      const range = await $('#mini').boundingBox()
      const absolute = (x) => [range.x + range.width * x, range.y + range.height * 0.5]
      const from = requested.length
      await page.mouse.move(...absolute(0.035))
      await page.mouse.down()
      await page.mouse.move(...absolute(0.72), { steps: 20 })
      await page.waitForTimeout(150)
      await page.screenshot({ path: out + '/after-' + k + '-Scrub.png' })
      assert(!requested.slice(from).some((f) => f.startsWith('cuts/')))
      await page.mouse.up()
      const moved = +(await ready()).station
      assert(moved > 45000 && moved < 60000, 'Drag ended at ' + moved)
      await $('#stationRange').focus()
      await key('Home')
      assert.equal((await ready()).station, '55')
      assert(await $('#prior').isDisabled())
      await key('End')
      assert.equal((await ready()).station, '72618')
      assert(await $('#following').isDisabled())
      await layer('layer', 'photo')
      await go('profile')
      const screen = await $('#sheet').boundingBox()
      const before = await $('#divider').getAttribute('aria-valuenow')
      await drag(
        [screen.x + screen.width * 0.536, screen.y + screen.height * 0.46],
        [screen.x + screen.width * 0.29, screen.y + screen.height * 0.46],
      )
      assert.notEqual(await $('#divider').getAttribute('aria-valuenow'), before)
      await layer('view', 'Section')
      await snap('Cabins')
      await layer('view', 'Systems')
      await click('[data-mode=overlay]')
      await snap('Systems')
      await click('[data-mode=model]')
      const origin = await ready()
      if (phone) {
        await click('#help')
        await click('#zoomMore')
      } else await click('#in')
      assert(+(await ready()).scale > +origin.scale * 1.4)
      await drag(
        [screen.width * 0.27, screen.y + screen.height * 0.58],
        [screen.width * 0.56, screen.y + screen.height * 0.58],
      )
      assert(+(await ready()).x < +origin.x)
      await click('#fit')
      await choose('Decks')
      for (const id of ['1A', '71A', '99G']) {
        await click('#findSeat')
        await $('#number').fill(id.toLowerCase())
        await key('Enter')
        assert.equal((await ready()).seat, id)
      }
      await click('#findSeat')
      await $('#number').fill('71Z')
      await key('Enter')
      assert.equal(await $('#number').getAttribute('aria-invalid'), 'true')
      await click('#finderClose')
      await click('[data-zoom=Upper]')
      await snap('Upper')
      await click('[data-zoom=Lower]')
      await snap('Holds')
      await choose('Stations')
      for (const id of ['A', 'B', 'C']) {
        await click('[data-focus=' + id + ']')
        await snap('Station-' + id)
        assert(await $('#cross').isVisible())
      }
      await click('#cross')
      assert.equal((await ready()).station, '49605')
      if (!phone) {
        await key('m')
        assert.equal(await $('#rule').getAttribute('aria-pressed'), 'true')
        await key('Escape')
        assert.equal(await $('#rule').getAttribute('aria-pressed'), 'false')
      }
      const result = await page.evaluate(
        async ({ scan, book }) => {
          const { decodeSection } = await import('./geometry.js')
          let total = 0,
            images = 0
          const seen = new Set(),
            seats = new Set(),
            frames = new Set()
          for (const row of scan.stations) {
            const data = new Uint8Array(await (await fetch(row.file)).arrayBuffer())
            const cut = decodeSection(row, data, scan, [])
            const bytes = new Uint8Array(await crypto.subtle.digest('SHA-256', cut.raw))
            const hex = [...bytes].map((a) => a.toString(16).padStart(2, '0')).join('')
            if (hex !== row.hash) throw Error('Incorrect coordinates ' + row.mm)
            total += cut.raw.length / 5
            const names = new Set()
            for (const id of cut.sections.keys()) {
              seen.add(id)
              names.add(scan.parts[id][0].split(' · ')[0])
            }
            if (row.frame) frames.add(row.frame)
            for (const seat of row.seats || []) {
              if (!names.has(seat)) throw Error(seat)
              seats.add(seat)
            }
            for (const { t } of cut.tiles) {
              const image = new Image()
              image.src = t.image
              await image.decode()
              if (
                Math.abs(image.naturalWidth - 4 - t.w * 108) > 0.0001 ||
                Math.abs(image.naturalHeight - 4 - t.h * 108) > 0.0001
              )
                throw Error('Wrong tile scale ' + row.mm)
              images++
              image.removeAttribute('src')
            }
          }
          const canvas = document.querySelector('#host div').shadowRoot.querySelector('#sheet')
          for (const [id, x, y, deck] of book.seats) {
            await app.setView('seat/' + id)
            if (canvas.dataset.seat !== id) throw Error('Wrong seat ' + id)
          }
          return [total, seen.size, seats.size, frames.size, images]
        },
        { scan: JSON.parse(inflateSync(await readFile(assets + '/scan.bin'))), book },
      )
      console.log(k, 'verified', result)
      assert.deepEqual(result, [5900948, 3220, 509, 94, rows.reduce((n, r) => n + r.tiles.length, 0)])
      await page.evaluate(() => app.dispose())
      assert.equal(await $('#sheet').count(), 0)
      const start = requested.length
      await page.evaluate(() => mount('profile/systems'))
      assert.equal((await ready()).layer, 'Systems')
      assert(!requested.slice(start).some((f) => f === 'scan.bin' || f.startsWith('cuts/')))
      await go('scan/1A')
      assert((await ready()).part.startsWith('1A · '))
      await page.evaluate(async () => {
        for (const r of ['scan/1', 'scan/2', 'scan/10', 'scan/42', 'scan/71A']) await app.setView(r)
      })
      assert((await ready()).part.startsWith('71A · '))
      console.log(k, 'all interaction checks passed')
    }
    if (process.env.TOUR) {
      const rows = JSON.parse(inflateSync(await readFile(assets + '/scan.bin'))).stations
      const pixels = await page.evaluate(
        async (rows) => {
          const canvas = document.querySelector('#host div').shadowRoot.querySelector('#sheet')
          const small = document.createElement('canvas')
          small.width = 300
          small.height = 170
          const c = small.getContext('2d', { willReadFrequently: true })
          const frames = []
          for (const mm of rows) {
            await app.setView('scan/' + mm / 1000)
            for (let j = 0; j < 90; j++) {
              await new Promise((r) => requestAnimationFrame(r))
              if (
                +canvas.dataset.station === mm &&
                canvas.dataset.raster === 'true' &&
                canvas.dataset.ready === 'true'
              )
                break
            }
            if (+canvas.dataset.station !== mm || canvas.dataset.raster !== 'true')
              throw Error('Failed to display ' + mm)
            c.drawImage(canvas, 0, 0, small.width, small.height)
            const v = c.getImageData(0, 0, small.width, small.height).data
            let n = 0
            for (let i = 3; i < v.length; i += 4) if (v[i] > 90) n++
            if (!n) throw Error('No plate pixels on screen ' + mm)
            frames.push(n)
            c.clearRect(0, 0, small.width, small.height)
          }
          return [frames.length, Math.min(...frames), Math.max(...frames)]
        },
        rows.map((row) => row.mm),
      )
      console.log(k, 'rendered all stations', pixels)
      assert.equal(pixels[0], 267)
    }
    if (process.env.BOUNDS) {
      const issues = []
      for (const [width, height] of [
        [390, 844],
        [375, 667],
        [320, 568],
        [667, 375],
        [568, 320],
        [640, 360],
        [730, 420],
        [844, 390],
        [680, 550],
        [671, 568],
        [768, 1024],
        [834, 1194],
        [900, 670],
        [1000, 662],
        [1024, 768],
        [1440, 900],
      ]) {
        await page.setViewportSize({ width, height })
        for (const view of [
          'scan/24.064',
          'profile',
          'front',
          'plan',
          'decks',
          'seat/71A',
          'stations',
          'stations/a',
        ]) {
          await page.evaluate((v) => app.setView(v), view)
          const wrong = await page.evaluate(() => {
            const root = document.querySelector('#host div').shadowRoot
            const result = []
            const buttons = [...root.querySelectorAll('main button,#stationRange')].filter(
              (o) => o.offsetWidth && getComputedStyle(o).visibility !== 'hidden',
            )
            const name = (o) => o.id || o.innerText
            for (const o of buttons) {
              const a = o.getBoundingClientRect()
              const hit = root.elementFromPoint(a.x + a.width / 2, a.y + a.height / 2)
              if (
                a.x < -0.5 ||
                a.right > innerWidth + 0.5 ||
                a.bottom > innerHeight + 1 ||
                !o.contains(hit) ||
                o.scrollWidth > o.clientWidth + 1
              )
                result.push(name(o) + ' is outside')
              for (const b of buttons.slice(buttons.indexOf(o) + 1)) {
                const rect = b.getBoundingClientRect()
                if (
                  Math.min(a.right, rect.right) - Math.max(a.left, rect.left) > 2 &&
                  Math.min(a.bottom, rect.bottom) - Math.max(a.top, rect.top) > 2
                )
                  result.push(name(o) + ' intersects ' + name(b))
              }
            }
            return result
          })
          if (wrong.length) issues.push([width, height, view, wrong])
        }
      }
      console.log(k, JSON.stringify(issues))
      assert.deepEqual(issues, [])
    }
    assert.deepEqual(errors, [])
    console.log(k, 'passed without script errors')
  } catch (e) {
    console.error(k, e.stack)
    await page.screenshot({ path: out + '/failure-' + k + '.png' })
    process.exitCode = 1
  } finally {
    await browser.close()
  }
}
