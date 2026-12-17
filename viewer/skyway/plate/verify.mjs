import assert from 'node:assert/strict'

export async function verify({ page, meta, go, ready, click, key, phone, snap }) {
  const check = await page.evaluate(async () => {
    const { Tiles, readPlate } = await import('./tiles.js')
    const base = new URL('./plate/', location.href)
    const m = await readPlate(base)
    const t = new Tiles(
      base,
      m,
      () => {},
      (e) => {
        throw e
      },
    )
    let parts = 0,
      marks = 0,
      images = 0
    for (const key of m.pick) {
      const map = await t.codes(key)
      if (!map) throw Error('Missing ' + key)
      const check = async (x, y, code) => {
        if (Math.floor(x / m.unit) + '_' + Math.floor(y / m.unit) !== key) return false
        if ((await t.hit(x, y)) !== code) throw Error('Pick mismatch ' + code)
        return true
      }
      for (const [code, q] of Object.entries(m.parts)) if (await check(q[3], q[4], Number(code))) parts++
      for (const q of m.markers) if (await check(q.x, q.y, q.index)) marks++
    }
    if ((await t.hit(-1, -1)) || (await t.hit(m.width, m.height))) throw Error('Edge picking')
    t.dispose()
    for (const key of m.image) {
      const im = new Image()
      im.src = new URL('../Atlas/Cutaway/' + key + '.jpg', base)
      await im.decode()
      if (!im.naturalWidth || !im.naturalHeight) throw Error(key)
      images++
      im.removeAttribute('src')
    }
    return { parts, marks, images }
  })
  assert.deepEqual(check, { parts: 1702, marks: 40, images: 186 })
  console.log('Verified', check)
  const levels = new Set()
  for (const [i, m] of meta.markers.entries()) {
    const state = await go(String(i + 1))
    assert.equal(+state.mark, i + 1)
    assert.equal(+state.selected, meta.parts[m.index][0])
    assert.equal(await page.locator('#note').textContent(), m.note)
    levels.add(state.level)
  }
  console.log('All 40 views, LODs', levels)
  await click('#next')
  assert.equal((await ready()).mark, '1')
  await click('#visit')
  assert.equal(await page.evaluate(() => routes.at(-1)), meta.markers[0].view)
  await click('#prev')
  assert.equal((await ready()).mark, '40')
  await key('ArrowRight')
  assert.equal((await ready()).mark, '1')
  await go('id/1029')
  assert.equal((await ready()).selected, '1029')
  await go('')
  await click('#labels')
  await ready()
  assert.equal(await page.locator('#tags button:visible').count(), 0)
  const s = await ready()
  const [x, y, mx, my, scale, angle] = s.transform.split(',').map(Number)
  const q = Object.values(meta.parts).find((q) => q[0] === 281)
  const a = scale * Math.cos(angle),
    b = scale * Math.sin(angle)
  const px = mx + a * (q[3] - x) - b * (q[4] - y),
    py = my + b * (q[3] - x) + a * (q[4] - y)
  if (phone) await page.touchscreen.tap(px, py)
  else {
    await page.mouse.move(px, py)
    await page.locator('#tip').waitFor({ state: 'visible' })
    assert.equal(await page.locator('#tip').textContent(), q[1])
    await page.mouse.click(px, py)
  }
  await page.waitForFunction(() => views.at(-1)?.startsWith('p'))
  assert.equal((await ready()).selected, '281')
  await snap('picked')
  await click('#fit')
  await ready()
  await click('#labels')
  await ready()
  assert.ok((await page.locator('#tags button:visible').count()) >= 3)
  await click('[data-landmark="3"]')
  await ready()
  await click('#scan')
  const target = meta.parts[meta.markers[2].index][5]
  assert.equal(
    await page.evaluate(() => scans.at(-1)),
    'scan/' + (typeof target === 'string' ? target : target / 1000),
  )
  await click('#close')
  assert.equal((await ready()).selected, '')
  await click('#more')
  const z = (await ready()).transform.split(',').map(Number)
  await page.mouse.move(mx, my)
  await page.mouse.down()
  await page.mouse.move(mx + 50, my - 40, { steps: 10 })
  await page.mouse.up()
  const after = (await ready()).transform.split(',').map(Number)
  assert.notEqual(z[0], after[0])
  if (!phone) {
    await page.mouse.wheel(0, -180)
    await page.waitForTimeout(140)
    assert.ok(Number((await ready()).transform.split(',')[4]) > z[4])
  }
  await go('')
  await click('#next')
  await page.waitForTimeout(175)
  await page.screenshot({ path: 'qa/skyway/plate/after-' + (phone ? 'phone' : 'wide') + '-motion.png' })
  await page.evaluate(async () => {
    app.dispose()
    await mount('p2670,10230')
  })
  assert.ok((await ready()).selected)
  await page.evaluate(async () => {
    app.dispose()
    app.dispose()
    await mount('')
  })
  await ready()
  console.log('Passed routes, scan, isolation, pointer, gestures and remount')
}

export async function bounds({ page, go }) {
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
    for (const view of ['', '3', '33']) {
      await go(view)
      const check = await page.evaluate(() => {
        const root = document.querySelector('#host div').shadowRoot
        const problems = []
        for (const b of root.querySelectorAll('main button')) {
          const { x, y, width: w, height: h } = b.getBoundingClientRect()
          if (!w) continue
          const hit = root.elementFromPoint(x + w / 2, y + h / 2)
          if (!b.contains(hit))
            problems.push([b.id || b.textContent, 'blocked by', hit?.id || hit?.textContent?.slice(0, 20)])
          if (x < 0 || y < 0 || x + w > innerWidth || y + h > innerHeight)
            problems.push([b.id || b.textContent, 'clipped'])
        }
        const step = root.querySelector('#step').getBoundingClientRect()
        if (step.left < 62 || step.right > innerWidth - 62) problems.push('parent')
        return problems
      })
      if (check.length) issues.push([width, height, view, check])
    }
  }
  console.log('Viewport issues', JSON.stringify(issues))
  assert.deepEqual(issues, [])
}

// Dispatch two real touch contacts through the test browser's input subsystem.
export async function pinch(page, go, ready) {
  const cdp = await page.context().newCDPSession(page)
  const state = await go('')
  const step = async (type, n) =>
    cdp.send('Input.dispatchTouchEvent', {
      type,
      touchPoints: n ? [-1, 1].map((dir, id) => ({ x: 195 + dir * n, y: 422, id })) : [],
    })
  await step('touchStart', 32)
  for (let n = 37; n <= 132; n += 5) await step('touchMove', n)
  await step('touchEnd', 0)
  const after = await ready()
  const zoom = (s) => Number(s.transform.split(',')[4])
  const factor = zoom(after) / zoom(state)
  assert.ok(factor > 3.9 && factor < 4.4)
  assert.equal(after.selected, '')
  console.log('Pinch', factor)
  await cdp.detach()
}
