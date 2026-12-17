import { de, t as translate } from '../lang/core.js'
import { localizePanel, panelText, decimalLabel } from '../lang/panels.js'
import style from './style.css'
import { markup, sheets } from './ui.js'
import { saveSection } from './export.js'
import { unzlibSync } from 'fflate'
import { decodeSection } from './geometry.js'

export async function mountSections(host, { base, view = 'scan', onView, onOpen3D, onError }) {
  const wrapper = document.createElement('div')
  const root = wrapper.attachShadow({ mode: 'open' })
  const $ = (q) => root.getElementById(q)
  const life = new AbortController()
  const { signal } = life
  const binaries = new Map()
  const load = async (file) => {
    const res = await fetch(new URL(file, base), { signal })
    if (!res.ok) throw Error('Could not load ' + file + ' (' + res.status + ')')
    return new Uint8Array(await res.arrayBuffer())
  }
  function compressed(key) {
    if (!binaries.has(key)) {
      binaries.set(
        key,
        load(key + '.bin')
          .then((b) => JSON.parse(new TextDecoder().decode(unzlibSync(b))))
          .catch((e) => {
            binaries.delete(key)
            throw e
          }),
      )
    }
    return binaries.get(key)
  }
  async function scanBook() {
    const [index, silhouettes] = await Promise.all([compressed('scan'), compressed('silhouettes').catch(() => null)])
    return { ...index, silhouettes }
  }
  const [book, scan] = await Promise.all([compressed('book'), /^scan(?:\/|$)/i.test(view) ? scanBook() : null])
  if (scan) book.scan = scan
  root.innerHTML = '<style>' + style + '</style>' + markup
  localizePanel(root)
  host.append(wrapper)
  const surface = $('surface'),
    viewport = root.querySelector('.stage')
  let scanner,
    rotated = false,
    manualTurn = false,
    routeVersion = 0,
    applying = false,
    lastRoute = '',
    publishing = false
  function fail(e) {
    if (signal.aborted) return
    override = 'Could not load the drawing. Try again.'
    $('wait').hidden = true
    refresh()
    onError?.(e)
  }
  const popup = (id) => {
    if (!$(id).open) $(id).showModal()
  }
  for (const dlg of root.querySelectorAll('dialog')) {
    dlg.addEventListener('click', (e) => {
      if (e.target !== dlg) return
      const r = dlg.getBoundingClientRect()
      if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) dlg.close()
    })
  }
  function closeDialogs() {
    for (const dlg of root.querySelectorAll('dialog[open]')) dlg.close()
  }
  // Stage coordinates use the actual unscaled aircraft in metres.

  const stage = $('sheet'),
    ctx = stage.getContext('2d', { alpha: true }),
    divider = $('divider')
  const { dims, plates, outlines, seats } = book
  const options = (key) => Array.from(root.querySelectorAll('button[data-' + key + ']'))
  const geometry = {
    Scan: { title: 'Transverse scan', cx: 0, cy: 5.76, w: 12, h: 12, x: 'Y', y: 'Z' },
    Profile: { title: 'Side elevation', cx: 36.4, cy: 12.05, w: 75.5, h: 27.2, x: 'X', y: 'Z' },
    Front: { title: 'Front elevation', cx: 0, cy: 12.05, w: 82, h: 27.2, x: 'Y', y: 'Z' },
    Plan: { title: 'Plan view', cx: 36.4, cy: 0, w: 75, h: 81, x: 'X', y: 'Y' },
    Decks: { title: 'Passenger decks and cargo holds', cx: 29, cy: 0, w: 61, h: 36, x: 'X', y: 'Y' },
    Stations: { title: 'Transverse sections', cx: 0, cy: 6.53, w: 34.2, h: 11.7, x: 'Y', y: 'Z' },
  }
  const decks = [
    ['Upper', 12, 'Upper deck'],
    ['Main', 0, 'Main deck'],
    ['Lower', -12, 'Cargo holds'],
  ]
  const stations = [
    ['A', -12.602, 12.45, 'First and Premium Economy'],
    ['B', 0, 24.064, 'Business and Economy'],
    ['C', 12.602, 49.605, 'Rear Economy cabins'],
  ]
  const seatsById = new Map(seats.map((s) => [s[0], s]))
  const clamp = (a, b, c) => Math.min(c, Math.max(a, b))
  const feet = 1 / 0.3048
  const colors = { model: '#eff6ff', cad: '#9eeaff', ink: '#0a2033', accent: '#a8d7ff', dim: '#c4ddee' }
  const mono = '"SFMono-Regular",Menlo,Consolas,monospace'
  let units = 'm',
    plane = 'Profile',
    mode = 'split',
    section = 'Profile',
    ratio = 0.536
  let cx = 0,
    cy = 0,
    scale = 1,
    W = 0,
    H = 0,
    dpr = 1,
    narrow = false,
    initial = 0
  let focus = null,
    inspecting = false,
    measure = [],
    hover = null,
    seat = null,
    override = ''
  let pending = false,
    dividerTouch = null,
    one = null,
    two = null,
    tap = null
  const pointers = new Map(),
    loaded = new Map(),
    cache = new Map()
  const src = (k) => plates[k].sameAs || k
  const face = () => (plane === 'Profile' ? section : plane)
  const exterior = () => outlines.includes(plane)
  const verticalDeck = () => rotated && plane === 'Decks'
  const stacked = () => plane === 'Stations' && H > W * 1.14
  const split = () => mode === 'split' && exterior()
  const toScreen = ([x, y]) => [W / 2 + (x - cx) * scale, H / 2 - (y - cy) * scale]
  const toWorld = ([x, y]) => [cx + (x - W / 2) / scale, cy - (y - H / 2) / scale]
  const tuple = (e) => {
    const b = stage.getBoundingClientRect()
    return verticalDeck()
      ? [e.clientY - b.top, b.right - e.clientX]
      : rotated
        ? [b.bottom - e.clientY, e.clientX - b.left]
        : [e.clientX - b.left, e.clientY - b.top]
  }
  const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1])
  const mid = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]
  const quantity = (x) => x * (units === 'm' ? 1 : feet)
  const format = (x, n = 2) => decimalLabel(Number(quantity(x).toFixed(n)).toFixed(n)) + ' ' + units
  const caption = () =>
    plane === 'Profile'
      ? { Profile: 'Side elevation', Section: 'Passenger cabins', Systems: 'Wings and systems' }[section]
      : geometry[plane].title
  const partAt = ([x, y]) =>
    plane === 'Decks'
      ? decks[y > 6 ? 0 : y < -6 ? 2 : 1]
      : plane === 'Stations'
        ? stations[stacked() ? (y > 12.831 ? 0 : y < 0.229 ? 2 : 1) : x < -6.301 ? 0 : x > 6.301 ? 2 : 1]
        : null
  const nice = (q) => {
    const s = 10 ** Math.floor(Math.log10(q))
    return ([1, 2, 5, 10].find((d) => d * s >= q) || 10) * s
  }
  const hide = (id, test) => ($(id).hidden = !!test)
  function setButton(key, value) {
    for (const b of options(key)) b.setAttribute('aria-pressed', String(b.dataset[key] === value))
  }
  function whenDrawn() {
    if (pending || signal.aborted) return
    pending = requestAnimationFrame(() => {
      pending = 0
      draw()
    })
  }
  function imageFor(name) {
    const key = src(name)
    if (loaded.has(key)) return loaded.get(key)
    const bank = plates[key].tiles.map((t) => ({ t, im: null }))
    loaded.set(key, bank)
    return bank
  }
  function requestImage(file) {
    const im = new Image()
    im.decoding = 'async'
    im.onload = whenDrawn
    im.onerror = () => fail(Error('Unable to decode ' + file))
    im.src = new URL(file, base)
    return im
  }
  function dropImages(tiles) {
    for (const tile of tiles)
      if (tile.im) {
        tile.im.onload = tile.im.onerror = null
        tile.im.removeAttribute('src')
        tile.im = null
      }
  }
  function route() {
    if (plane === 'Scan') return scanner.route()
    if (seat) return 'seat/' + seat[0]
    if (plane === 'Profile' && section !== 'Profile')
      return section === 'Section' ? 'profile/cabins' : 'profile/systems'
    return plane.toLowerCase() + (focus ? '/' + focus.toLowerCase() : '')
  }
  function publish() {
    if (applying || publishing || scanner?.scrubbing()) return
    publishing = true
    queueMicrotask(() => {
      publishing = false
      if (signal.aborted || applying) return
      const target = route()
      if (target !== lastRoute) {
        lastRoute = target
        onView?.(target)
      }
    })
  }
  function findDialog() {
    const isSeat = plane === 'Decks'
    $('finderHeading').textContent = isSeat ? panelText('Find a seat') : panelText('Find a section')
    const input = $(isSeat ? 'number' : 'goto')
    input.removeAttribute('aria-invalid')
    $('error').textContent = ''
    $('examples').replaceChildren()
    for (const value of isSeat ? ['1A', '71A', '99G'] : ['71A', de ? 'Spant 42' : 'FR 42', decimalLabel('12.45 m')]) {
      const b = document.createElement('button')
      b.textContent = value
      b.onclick = () => {
        input.value = value
        input.form.requestSubmit()
      }
      $('examples').append(b)
    }
    popup('finder')
    input.focus()
    input.select()
  }

  function refresh() {
    const isScan = plane === 'Scan'
    surface.classList.toggle('scanning', isScan)
    surface.dataset.plane = plane
    if (isScan) scanner.refreshPanel()
    else {
      scanner?.suspend()
      hide('partCard', true)
      stage.style.cursor = ''
    }
    const isCAD = exterior(),
      side = plane === 'Profile',
      variable = split()
    hide('modes', !isCAD)
    hide('cuts', !side || mode === 'lines')
    hide('rowPick', plane !== 'Decks')
    hide('seat', plane !== 'Decks')
    hide('frames', plane !== 'Stations')
    hide('seatCard', !seat || inspecting)
    hide('openSeat', !onOpen3D)
    if (seat) $('seatName').textContent = seat[0] + ' · ' + panelText(seat[3])
    hide('findSeat', plane !== 'Decks')
    hide('cross', plane !== 'Stations' || !focus)
    for (const id of ['parts', 'export', 'scanLayers', 'framing', 'navigator', 'locator']) hide(id, !isScan)
    hide('layers', !isScan && (!side || mode === 'lines'))
    if (side) $('layers').setAttribute('aria-label', panelText('Side view layers'))
    hide('rotate', !['Profile', 'Front', 'Decks'].includes(plane))
    $('rotate').setAttribute('aria-pressed', String(rotated))
    $('layerPaneHeading').textContent = isScan ? panelText('Scan layers') : panelText('Side view')
    $('layers').querySelector('span').textContent = panelText(
      isScan ? scanner.layerName() : { Profile: 'Exterior', Section: 'Cabins', Systems: 'Systems' }[section],
    )
    $('sheetPicker').querySelector('span').textContent = panelText(sheets[plane])
    hide('sourceKey', !isCAD)
    hide('modelChip', mode === 'lines')
    hide('cadChip', mode === 'model')
    $('sourceKey').classList.toggle('split', variable)
    $('modelChip').textContent = panelText(
      side ? { Profile: 'Model', Section: 'Cabins', Systems: 'Systems' }[section] : 'Model',
    )
    hide('divider', !variable)
    divider.style.pointerEvents = inspecting ? 'none' : 'auto'
    divider.setAttribute('aria-valuenow', String(Math.round(ratio * 100)))
    divider.style.left = ratio * 100 + '%'
    setButton('sheet', plane)
    setButton('mode', mode)
    setButton('view', section)
    setButton('focus', focus || 'all')
    setButton('zoom', seat ? seat[3] : focus || 'all')
    $('metric').setAttribute('aria-label', panelText(units === 'm' ? 'Switch to feet' : 'Switch to metres'))
    $('rule').setAttribute('aria-pressed', String(inspecting))
    stage.classList.toggle('measuring', inspecting)
    let title = plane === 'Scan' ? scanner.readout() : panelText(caption())
    if (plane === 'Profile') title += '   ·   ' + format(dims[0]) + (de ? ' Länge' : ' long')
    if (plane === 'Front' || plane === 'Plan') title += '   ·   ' + format(dims[1]) + (de ? ' Spannweite' : ' span')
    if (plane === 'Decks')
      title = seat
        ? (de ? 'Sitz ' : 'Seat ') + seat[0] + '   ·   ' + panelText(seat[3] + ' deck')
        : focus
          ? panelText(decks.find((d) => d[0] === focus)[2])
          : panelText('509 seats   ·   Two passenger decks')
    if (plane === 'Stations' && focus) {
      const f = stations.find((a) => a[0] === focus)
      title = panelText(f[3]) + '   ·   ' + format(f[2]) + (de ? ' ab Flugzeugnase' : ' from the nose')
    }

    const hint = inspecting
      ? measure.length === 0
        ? 'Pick the first point'
        : measure.length === 1
          ? 'Pick the second point in this view'
          : format(dist(measure[0], measure[1])) + (de ? ' projiziert · Für neue Messung erneut tippen' : ' projected · Pick again to restart')
      : plane === 'Scan'
        ? 'Looking aft · Select a cut edge'
        : plane === 'Decks'
          ? 'Enter a seat number or select a seat'
          : plane === 'Stations'
            ? 'Looking aft · Stations measured from the nose'
            : variable
              ? 'Drag the divider · Pinch or scroll to zoom'
              : mode === 'overlay'
                ? 'Blue lines follow the model edges'
                : 'Orthographic outlines from the 3D model'
    $('hint').textContent = panelText(override || hint)
    hide('hint', !override && !inspecting)
    publish()
    stage.dataset.ready = 'false'
    stage.setAttribute('aria-label', title + '. ' + $('hint').textContent)
    stage.dataset.sheet = plane
    stage.dataset.mode = mode
    stage.dataset.layer = face()
    stage.dataset.measure = String(measure.length)
    stage.dataset.seat = seat?.[0] || ''
    // Changing controls on small screens can change the available height.
    dimensions(false)
    whenDrawn()
  }
  function place(x, y, w, h) {
    const margin = narrow ? 17 : Math.min(W * 0.054, 82)
    const hgap = H < 350 ? Math.min(103, H * 0.47) : narrow ? 97 : Math.min(126, H * 0.26)
    return [x, y, Math.max(0.01, Math.min((W - 2 * margin) / w, (H - hgap) / h))]
  }
  function centered() {
    if (plane === 'Scan') return scanner.centered()
    if (stacked()) return [0, 6.53, Math.min((W - 32) / 11, (H - 36) / 36.8)]
    if (verticalDeck()) return [0.5 + 29, 0, Math.min((W - 56) / 61, (H - 22) / 36)]
    const a = geometry[plane]
    return place(a.cx, a.cy, a.w, a.h)
  }
  function fit() {
    if (override) {
      for (const [key, p] of cache) if (!p) cache.delete(key)
      for (const tiles of loaded.values()) dropImages(tiles)
    }
    if (plane === 'Scan') scanner.clear()
    ;[cx, cy, scale] = centered()
    initial = scale
    focus = seat = null
    $('number').value = ''
    $('number').removeAttribute('aria-invalid')
    hover = null
    measure = []
    override = ''
    refresh()
  }
  function dimensions(restore = true) {
    if (!manualTurn && plane === 'Decks') {
      rotated = viewport.clientHeight > viewport.clientWidth * 1.14
    } else if (viewport.clientHeight < viewport.clientWidth && matchMedia('(max-height:550px)').matches) {
      rotated = false
    }
    $('rotate').setAttribute('aria-pressed', String(rotated))
    const w = rotated ? viewport.clientHeight : viewport.clientWidth,
      h = rotated ? viewport.clientWidth : viewport.clientHeight
    const turn = verticalDeck() ? 'translateX(' + h + 'px) rotate(90deg)' : 'translateY(' + w + 'px) rotate(-90deg)'
    $('drawing').style.cssText = rotated ? 'width:' + w + 'px;height:' + h + 'px;transform:' + turn : ''
    surface.classList.toggle('turned', rotated)
    if (!(w && h) || (w === W && h === H)) return
    const ratio = scale / (initial || scale)
    const wasStacked = stacked()
    W = w
    H = h
    narrow = W <= 670
    if (wasStacked !== stacked() && restore) {
      const origin = focus ? stations.find((a) => a[0] === focus)[1] : 0
      cx = stacked() ? 0 : origin
      cy = 6.53 - (stacked() ? origin : 0)
      measure = []
    }
    dpr = Math.min(window.devicePixelRatio || 1, 2.25, Math.sqrt(10000000 / (W * H)))
    stage.width = Math.round(W * dpr)
    stage.height = Math.round(H * dpr)
    initial = centered()[2]
    if (restore) scale = ratio * initial
    whenDrawn()
  }
  function choose(next) {
    if (!Object.hasOwn(geometry, next)) return
    rotated = false
    manualTurn = false
    tap = null
    plane = next
    for (const [k, v] of loaded) {
      dropImages(v)
      loaded.delete(k)
    }
    if (next === 'Profile') section = 'Profile'
    focus = seat = null
    override = ''
    $('number').removeAttribute('aria-invalid')
    pointers.clear()
    one = two = null
    refresh()
    fit()
  }
  function zoom(x, y, amount) {
    const old = toWorld([x, y])
    scale = clamp(scale * amount, initial * 0.63, Math.max(initial * 44, plane === 'Scan' ? 3700 : 240))
    const next = toWorld([x, y])
    cx += old[0] - next[0]
    cy += old[1] - next[1]
    constrain()
    whenDrawn()
  }
  function constrain() {
    const o = stacked() ? { cx: 0, cy: 6.53, w: 11.7, h: 37 } : geometry[plane]
    cx = clamp(cx, o.cx - o.w * 0.55, o.cx + o.w * 0.55)
    cy = clamp(cy, o.cy - o.h * 0.6, o.cy + o.h * 0.6)
  }
  // The release includes two real pixels outside each tile. Paint the
  // guard too and clip at the same physical pixel on both sides of a seam.
  function paint(im, x, y, w, h) {
    const round = (v) => Math.round(v * dpr) / dpr
    const a = round(x),
      b = round(y),
      right = round(x + w),
      bottom = round(y + h)
    const dx = (w * 2) / (im.width - 4),
      dy = (h * 2) / (im.height - 4)
    ctx.save()
    ctx.beginPath()
    ctx.rect(a, b, right - a, bottom - b)
    ctx.clip()
    ctx.drawImage(im, x - dx, y - dy, w + 2 * dx, h + 2 * dy)
    ctx.restore()
  }
  function drawImage(key, dy = 0, dx = 0) {
    const tiles = imageFor(key)
    let ok = true
    for (const tile of tiles) {
      const { t } = tile
      const [x, y] = toScreen([t.x + dx, t.y + dy]),
        w = t.w * scale,
        h = t.h * scale
      if (x + w < 0 || x > W || y + h < 0 || y > H) continue
      if (split() && x > ratio * W) continue
      const im = (tile.im ??= requestImage(t.image))
      if (!im.complete || !im.naturalWidth) {
        ok = false
        continue
      }
      paint(im, x, y, w, h)
    }
    return ok
  }
  function segment(x, y, x1, y1, color, weight = 1) {
    ctx.beginPath()
    ctx.moveTo(x, y)
    ctx.lineTo(x1, y1)
    ctx.lineWidth = weight
    ctx.strokeStyle = color
    ctx.stroke()
  }
  function grid() {
    const f = units === 'm' ? 1 : feet
    const step = nice((18 * f) / scale) / f
    const [left, top] = toWorld([0, 0]),
      [right, bottom] = toWorld([W, H])
    const paint = (x, y, x2, y2, k) => {
      const strong = k % 5 === 0,
        zero = k === 0
      segment(x, y, x2, y2, zero ? '#b9dfff23' : strong ? '#9fceef12' : '#8fc3e50a', 1)
    }
    for (let k = Math.ceil(left / step); k * step <= right; k++) {
      const x = toScreen([k * step, 0])[0]
      paint(x, 0, x, H, k)
    }
    for (let j = Math.ceil(bottom / step); j * step <= top; j++) {
      const y = toScreen([0, j * step])[1]
      paint(0, y, W, y, j)
    }
    const fade = ctx.createLinearGradient(0, 0, 0, H)
    fade.addColorStop(0, 'transparent')
    fade.addColorStop(0.14, 'black')
    fade.addColorStop(0.86, 'black')
    fade.addColorStop(1, 'transparent')
    ctx.save()
    ctx.globalCompositeOperation = 'destination-in'
    ctx.fillStyle = fade
    ctx.fillRect(0, 0, W, H)
    ctx.restore()
  }
  function lines(key, over) {
    if (!cache.has(key)) {
      cache.set(key, null)
      compressed('plates/' + key.toLowerCase())
        .then((trace) => {
          if (signal.aborted) return
          cache.set(key, new Path2D(trace))
          whenDrawn()
        })
        .catch(fail)
    }
    if (!cache.get(key)) return false
    const p = cache.get(key)
    ctx.save()
    ctx.translate(W / 2 - cx * scale, H / 2 + cy * scale)
    ctx.scale(scale, -scale)
    ctx.lineJoin = 'round'
    ctx.lineCap = 'round'
    const width = clamp(0.49 + 0.17 * Math.log2(Math.max(0.5, scale / 5)), 0.46, 1.42)
    if (over) {
      ctx.strokeStyle = '#032c47b0'
      ctx.lineWidth = (width + 1.24) / scale
      ctx.stroke(p)
      ctx.strokeStyle = '#41c9ee'
      ctx.lineWidth = width / scale
    } else {
      ctx.strokeStyle = '#abedff'
      ctx.lineWidth = (width + 0.16) / scale
    }
    ctx.stroke(p)
    ctx.restore()
    return true
  }
  function text(value, x, y, options = {}) {
    const {
      tint = colors.dim,
      size = narrow ? 10 : 12,
      align = 'center',
      badge = false,
      technical = false,
    } = options
    ctx.save()
    ctx.font =
      (technical ? '500 ' : '550 ') +
      size +
      'px ' +
      (technical ? mono : '-apple-system, BlinkMacSystemFont, Arial, sans-serif')
    if (verticalDeck()) {
      ctx.translate(x, y)
      ctx.rotate(-Math.PI / 2)
      x = y = 0
    }
    ctx.textAlign = align
    ctx.textBaseline = 'middle'
    if (badge) {
      const width = ctx.measureText(value).width
      ctx.fillStyle = '#091a2deb'
      ctx.beginPath()
      ctx.roundRect(x - width / 2 - 9, y - size * 0.5 - 5, width + 18, size + 10, 6)
      ctx.fill()
    }
    ctx.fillStyle = tint
    ctx.fillText(value, x, y)
    ctx.restore()
  }
  function dimension(a, b, y, label) {
    const start = toScreen([a, 0])[0],
      end = toScreen([b, 0])[0]
    const mid = (start + end) / 2
    ctx.strokeStyle = '#c2dfef92'
    ctx.fillStyle = colors.dim
    const pad = narrow ? 41 : 50
    if (end - start < 2 * pad + 17) return
    for (const [x, dir] of [
      [start, 1],
      [end, -1],
    ]) {
      segment(x, y - 8, x, y + 5, '#b9ddee91')
      segment(x, y, mid - dir * pad, y, '#b9ddee91')
      ctx.beginPath()
      ctx.moveTo(x, y)
      ctx.lineTo(x + dir * 6, y - 2.25)
      ctx.lineTo(x + dir * 6, y + 2.25)
      ctx.closePath()
      ctx.fill()
    }
    text(label, mid, y, { technical: true })
  }
  function labels() {
    if (scale / initial > 1.17 || inspecting || seat) return
    if (plane === 'Profile' || plane === 'Front') {
      const at = toScreen([0, 0])[1]
      const y = Math.min(at + (H < 290 ? 19 : 28), H - 44)
      if (y - at < 13) return
      if (plane === 'Profile') dimension(0, dims[0], y, format(dims[0]))
      else dimension(-dims[1] / 2, dims[1] / 2, y, format(dims[1]))
    }
    if (plane === 'Plan') {
      const y = toScreen([0, -40])[1]
      if (y + 17 < H - 11) dimension(0, dims[0], y + 19, format(dims[0]))
    }
  }
  function dot(x, y, r, fill, line) {
    ctx.beginPath()
    ctx.arc(x, y, r, 0, Math.PI * 2)
    ctx.fillStyle = fill
    ctx.fill()
    if (line) {
      ctx.strokeStyle = line
      ctx.lineWidth = 1.5
      ctx.stroke()
    }
  }
  function decorate() {
    if (plane === 'Decks') {
      for (const [k, dy, name] of decks) {
        const [x, y] = toScreen(verticalDeck() ? [-2, dy] : [1.3, dy + 4.57])
        if (!focus && !seat && scale < initial * 1.35)
          text(panelText(name), x, y, {
            align: verticalDeck() ? 'center' : 'left',
            size: verticalDeck() ? 12 : narrow ? 10 : 12,
            tint: colors.dim,
          })
      }
      if (seat) {
        const row = decks.find((d) => d[0] === seat[3])
        const [x, y] = toScreen([seat[1], row[1] + seat[2]])
        ctx.save()
        ctx.shadowColor = '#172638'
        ctx.shadowBlur = 5
        dot(x, y, clamp(0.32 * scale, 9, 38), '#58acff5c', colors.accent)
        dot(x, y, 3.8, colors.accent)
        text(seat[0], verticalDeck() ? x - 35 : x, Math.min(H - 30, Math.max(28, verticalDeck() ? y : y - 27)), {
          badge: true,
          tint: colors.accent,
          size: 13,
        })
        ctx.restore()
      }
    }
    if (plane === 'Stations' && focus && !inspecting && scale <= initial * 3.4) {
      const f = stations.find((a) => a[0] === focus)
      text(panelText(f[3]) + ' · ' + format(f[2], 3), W / 2, 24, { badge: true, size: 13 })
    }
    if (plane === 'Stations' && !focus)
      for (const [id, x, station] of stations) {
        const p = toScreen(stacked() ? [0, 1.25 - x] : [x, 1.48])
        text(id + '  ' + format(station, 3), p[0], p[1], {
          technical: true,
          size: stacked() ? 12 : narrow ? 9 : 12,
          tint: colors.dim,
        })
      }
  }
  function ruler() {
    const p = measure[0]
    if (!p) return
    const a = toScreen(p)
    const q = measure[1] || hover
    if (q && partAt(q) === partAt(p)) {
      const b = toScreen(q)
      segment(...a, ...b, '#102233e8', 3.7)
      segment(...a, ...b, colors.accent, 1.7)
      dot(...b, 5, colors.ink, colors.accent)
      const middle = mid(a, b)
      text(format(dist(q, p)), clamp(middle[0], 56, W - 56), clamp(middle[1] - 21, 18, H - 18), {
        badge: true,
        tint: colors.accent,
        size: 13,
        technical: true,
      })
    }
    dot(...a, 5, colors.ink, colors.accent)
  }
  function scaleBar() {
    const f = units === 'm' ? 1 : feet
    let s = nice(((narrow ? 17 : 38) / scale) * f)
    const label = decimalLabel(Number(s.toPrecision(3)).toString()) + ' ' + units
    $('tick').style.width = (s / f) * scale + 'px'
    $('length').textContent = label
  }
  function draw() {
    if (!W || !H) return
    if (plane === 'Scan' && scanner.scrubbing() && !scanner.previewReady()) return
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
    ctx.clearRect(0, 0, W, H)
    grid()
    let ready
    if (plane === 'Scan') ready = scanner.draw()
    else {
      ready = true
      const compare = split(),
        edge = Math.round(ratio * W)
      if (compare) {
        ctx.save()
        ctx.beginPath()
        ctx.rect(0, 0, edge, H)
        ctx.clip()
      }
      if (plane === 'Decks') {
        for (const [key, y] of decks) ready = drawImage(key, y) && ready
      } else if (plane === 'Stations' && (stacked() || focus)) {
        for (const [id, offset] of stations) {
          if (focus && id !== focus) continue
          const x = toScreen([(stacked() ? 0 : offset) - 6.301, 0])[0]
          ctx.save()
          ctx.beginPath()
          ctx.rect(x, 0, 12.602 * scale, H)
          ctx.clip()
          const shift = stacked() ? -offset : 0
          ready = drawImage('Stations', shift, shift) && ready
          ctx.restore()
        }
      } else if (!exterior() || mode !== 'lines') ready = drawImage(face())
      if (compare) {
        ctx.restore()
        ctx.save()
        ctx.beginPath()
        ctx.rect(edge, 0, W - edge, H)
        ctx.clip()
      }
      if (exterior() && mode !== 'model') ready = lines(plane, mode === 'overlay') && ready
      if (compare) ctx.restore()
      labels()
      decorate()
    }
    hide('wait', ready || override || (plane === 'Scan' && scanner.scrubbing()))
    ruler()
    scaleBar()
    stage.dataset.ready = ready ? 'true' : 'false'
    stage.dataset.scale = scale.toFixed(5)
    stage.dataset.x = cx.toFixed(6)
    stage.dataset.y = cy.toFixed(6)
    stage.dataset.revision = String(Number(stage.dataset.revision || 0) + 1)
  }

  function cursor(pt) {
    if (!pt) {
      if (plane === 'Scan') scanner.indicate(null)
      hover = null
      $('readX').textContent = $('readY').textContent = ''
      whenDrawn()
      return
    }
    const a = geometry[plane]
    let [x, y] = toWorld(pt)
    if (inspecting && measure.length === 1 && snap) {
      const [u, v] = measure[0]
      if (Math.abs(x - u) > Math.abs(y - v)) y = v
      else x = u
    }
    hover = [x, y]
    const group = partAt(hover)
    if (plane === 'Decks') y -= group[1]
    if (plane === 'Stations') {
      if (stacked()) y += group[1]
      else x -= group[1]
    }
    if (plane === 'Scan') scanner.indicate(hover)
    if (plane === 'Front' || plane === 'Stations' || plane === 'Scan') x = -x
    $('readX').textContent = a.x + ' ' + format(x)
    $('readY').textContent = a.y + ' ' + format(y)
    if (inspecting) whenDrawn()
  }
  function sheetFocus(row) {
    if (row === 'all') {
      fit()
      return
    }
    focus = row
    seat = null
    override = ''
    measure = []
    cursor(null)
    $('number').value = ''
    $('number').removeAttribute('aria-invalid')
    if (plane === 'Stations') {
      const pos = stations.find((s) => s[0] === row)
      ;[cx, cy, scale] = place(stacked() ? 0 : pos[1], 6.53 - (stacked() ? pos[1] : 0), 9.75, 10.5)
    } else {
      const dy = decks.find((s) => s[0] === row)[1]
      ;[cx, cy, scale] = place(29, dy, narrow ? 22 : 47, 9)
    }
    refresh()
  }
  function seatView(a) {
    if (!a) return
    seat = a
    focus = null
    override = ''
    measure = []
    const row = decks.find((d) => d[0] === a[3])
    cx = seat[1]
    cy = seat[2] + row[1]
    scale = place(0, 0, narrow ? 4.7 : 9.5, 5.6)[2]
    $('number').value = a[0]
    $('number').removeAttribute('aria-invalid')
    $('number').blur()
    cursor(null)
    refresh()
  }
  function choosePoint(pt) {
    cursor(pt)
    if (inspecting) {
      if (measure.length === 2) measure = []
      if (measure.length && partAt(measure[0]) !== partAt(hover)) {
        override = 'Pick both points in the same section or deck.'
        refresh()
        return
      }
      measure.push(hover)
      override = ''
      refresh()
      return
    }
    if (plane === 'Scan') {
      scanner.select(hover)
      return
    }
    const item = partAt(hover)
    if (plane === 'Stations' && item) {
      sheetFocus(item[0])
      return
    }
    if (plane === 'Decks') {
      const [x, y] = hover
      let best = Math.min(1.0, Math.max(14 / scale, 0.38)),
        record = null
      for (const candidate of seats) {
        if (item[0] !== candidate[3]) continue
        const d = Math.hypot(candidate[1] - x, candidate[2] + item[1] - y)
        if (d < best) {
          best = d
          record = candidate
        }
      }
      if (record) {
        seatView(record)
        return
      }
      if (!seat && scale <= initial * 1.1) {
        sheetFocus(item[0])
        return
      }
    }
  }
  function setMode(k) {
    if (!exterior()) return
    mode = k
    override = ''
    refresh()
  }
  function setSplit(k) {
    ratio = clamp(k, Math.max(0.017, 17 / W), 1 - Math.max(0.017, 17 / W))
    divider.setAttribute('aria-valuenow', String(Math.round(ratio * 100)))
    divider.style.left = ratio * 100 + '%'
    whenDrawn()
  }
  function setRuler(active) {
    inspecting = active
    measure = []
    override = ''
    cursor(null)
    // A pointer should always reach the drawing during measurement.
    if (active && split()) mode = 'overlay'
    refresh()
  }
  options('sheet').forEach(
    (b) =>
      (b.onclick = () => {
        closeDialogs()
        setView(b.dataset.sheet.toLowerCase(), true).catch(fail)
      }),
  )
  $('sheetPicker').onclick = () => {
    $('picker').style.setProperty('--thumbs', 'url("' + new URL('drawings.webp', base) + '")')
    popup('picker')
  }
  $('layers').onclick = () => popup('layerPane')
  $('findSeat').onclick = $('where').onclick = findDialog
  $('openSeat').onclick = () => {
    if (seat) onOpen3D?.('sit/' + seat[0])
  }
  $('sliceSeat').onclick = () => {
    if (seat) setView('scan/' + seat[0], true).catch(fail)
  }
  $('cross').onclick = () => {
    if (focus) setView('scan/' + stations.find((a) => a[0] === focus)[2], true).catch(fail)
  }
  $('rotate').onclick = () => {
    manualTurn = true
    rotated = !rotated
    dimensions(false)
    if (seat) seatView(seat)
    else if (focus) sheetFocus(focus)
    else fit()
  }
  $('zoomLess').onclick = () => {
    closeDialogs()
    $('out').click()
  }
  $('zoomMore').onclick = () => {
    closeDialogs()
    $('in').click()
  }
  options('mode').forEach((b) => (b.onclick = () => setMode(b.dataset.mode)))
  options('view').forEach(
    (b) =>
      (b.onclick = () => {
        section = b.dataset.view
        closeDialogs()
        refresh()
      }),
  )
  options('focus').forEach((b) => (b.onclick = () => sheetFocus(b.dataset.focus)))
  options('zoom').forEach((b) => (b.onclick = () => sheetFocus(b.dataset.zoom)))
  $('rule').onclick = () => setRuler(!inspecting)
  $('help').onclick = () => $('about').showModal()
  $('metric').onclick = () => {
    units = units === 'm' ? 'ft' : 'm'
    cursor(null)
    refresh()
  }
  $('fit').onclick = fit
  $('out').onclick = () => zoom(W / 2, H / 2, 1 / 1.53)
  $('in').onclick = () => zoom(W / 2, H / 2, 1.53)
  $('number').oninput = () => {
    $('number').removeAttribute('aria-invalid')
    $('error').textContent = ''
  }
  $('seat').onsubmit = (e) => {
    e.preventDefault()
    const seatId = $('number').value.trim().toUpperCase().replace(/\s+/g, '')
    const a = seatsById.get(seatId)
    if (a) {
      closeDialogs()
      if (inspecting) setRuler(false)
      seatView(a)
    } else {
      $('number').setAttribute('aria-invalid', 'true')
      $('error').textContent = panelText('Seat not found. Try 1A or 71A.')
    }
  }
  let snap = false
  divider.onpointerdown = (e) => {
    if (!e.isPrimary || e.button !== 0) return
    divider.setPointerCapture(e.pointerId)
    dividerTouch = [e.pointerId, tuple(e)[0], ratio]
    e.preventDefault()
  }
  divider.onpointermove = (e) => {
    if (dividerTouch && e.pointerId === dividerTouch[0])
      setSplit(dividerTouch[2] + (tuple(e)[0] - dividerTouch[1]) / W)
  }
  divider.onlostpointercapture = () => {
    dividerTouch = null
  }
  divider.onkeydown = (e) => {
    const shift = e.shiftKey ? 0.01 : 0.05
    const value = { ArrowLeft: ratio - shift, ArrowRight: ratio + shift, Home: 0, End: 1 }[e.key]
    if (value !== undefined) {
      e.preventDefault()
      e.stopPropagation()
      setSplit(value)
    }
  }
  stage.onwheel = (e) => {
    e.preventDefault()
    const unit = e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? H : 1
    zoom(...tuple(e), Math.exp(clamp(-e.deltaY * unit * (e.ctrlKey ? 0.012 : 0.0024), -0.65, 0.65)))
    cursor(tuple(e))
  }
  stage.onpointerdown = (e) => {
    if (e.button !== 0) return
    e.preventDefault()
    const p = tuple(e)
    pointers.set(e.pointerId, p)
    stage.setPointerCapture(e.pointerId)
    if (pointers.size === 1) {
      one = { pt: p, cx, cy, scale, moved: false }
      cursor(p)
    } else if (pointers.size === 2) {
      const [a, b] = pointers.values()
      two = { distance: Math.max(1, dist(a, b)), target: toWorld(mid(a, b)), scale }
      one = null
      tap = null
    }
  }
  stage.onpointermove = (e) => {
    const pt = tuple(e)
    if (!pointers.has(e.pointerId)) {
      cursor(pt)
      return
    }
    pointers.set(e.pointerId, pt)
    if (pointers.size === 1 && one) {
      if (dist(pt, one.pt) > 4) one.moved = true
      if (one.moved) {
        cx = one.cx - (pt[0] - one.pt[0]) / one.scale
        cy = one.cy + (pt[1] - one.pt[1]) / one.scale
        constrain()
        whenDrawn()
      }
    } else if (pointers.size === 2 && two) {
      const [a, b] = pointers.values(),
        [x, y] = mid(a, b)
      scale = clamp(
        (two.scale * dist(a, b)) / two.distance,
        initial * 0.63,
        Math.max(initial * 44, plane === 'Scan' ? 3700 : 240),
      )
      cx = two.target[0] - (x - W / 2) / scale
      cy = two.target[1] + (y - H / 2) / scale
      constrain()
      whenDrawn()
    }
    cursor(pt)
  }
  function release(e) {
    if (!pointers.has(e.pointerId)) return
    const pt = tuple(e)
    pointers.delete(e.pointerId)
    if (e.type === 'pointerup' && one && !one.moved && dist(pt, one.pt) < 6) {
      const now = performance.now()
      if (!inspecting && tap && now - tap.time < 320 && dist(tap.point, pt) < 19) {
        zoom(...pt, 2.4)
        tap = null
      } else {
        tap = { point: pt, time: now }
        choosePoint(pt)
      }
    } else tap = null
    two = null
    if (pointers.size === 1) one = { pt: Array.from(pointers.values())[0], cx, cy, scale, moved: true }
    else one = null
  }
  stage.onpointerup = stage.onpointercancel = stage.onlostpointercapture = release
  stage.onpointerleave = () => {
    if (!pointers.size) cursor(null)
  }
  stage.oncontextmenu = (e) => e.preventDefault()
  window.addEventListener(
    'keydown',
    (e) => {
      const target = e.composedPath()[0]
      if (
        e.defaultPrevented ||
        !host.isConnected ||
        !host.offsetWidth ||
        root.querySelector('dialog[open]') ||
        (target !== document.body && target.getRootNode() !== root) ||
        target.nodeName === 'INPUT'
      )
        return
      if (e.altKey || e.ctrlKey || e.metaKey) return
      if (scanner?.key(e)) {
        e.preventDefault()
        return
      }
      snap = e.shiftKey
      if (e.repeat && ['m', 'M'].includes(e.key)) return
      const commands = {
        m: () => setRuler(!inspecting),
        M: () => setRuler(!inspecting),
        0: fit,
        '-': () => zoom(W / 2, H / 2, 1 / 1.45),
        '=': () => zoom(W / 2, H / 2, 1.45),
        '+': () => zoom(W / 2, H / 2, 1.45),
        Escape: () => (inspecting ? setRuler(false) : fit()),
        ArrowLeft: () => {
          cx -= 55 / scale
        },
        ArrowRight: () => {
          cx += 55 / scale
        },
        ArrowUp: () => {
          cy += 55 / scale
        },
        ArrowDown: () => {
          cy -= 55 / scale
        },
      }
      if (Object.hasOwn(commands, e.key)) {
        e.preventDefault()
        commands[e.key]()
        constrain()
        whenDrawn()
      }
    },
    { signal },
  )
  window.addEventListener(
    'keyup',
    (e) => {
      snap = e.shiftKey
    },
    { signal },
  )
  window.addEventListener(
    'blur',
    () => {
      snap = false
    },
    { signal },
  )

  async function setView(next = 'scan', internal = false) {
    const version = ++routeVersion
    if (signal.aborted) return
    const [name, param = '', selected = ''] = String(next || 'scan').split('/')
    const key = name.toLowerCase()
    let target =
      Object.keys(sheets).find((k) => k.toLowerCase() === key) ||
      { seat: 'Decks', side: 'Profile', top: 'Plan', sections: 'Stations' }[key] ||
      'Scan'
    if (target === 'Scan' && !scanner) {
      book.scan ??= await scanBook()
      if (signal.aborted || version !== routeVersion) return
      scanner = createScanner()
    }
    closeDialogs()
    applying = true
    inspecting = false
    choose(target)
    if (target === 'Scan' && param) scanner.go(param, selected)
    if (target === 'Profile' && param) {
      section = { cabins: 'Section', systems: 'Systems' }[param.toLowerCase()] || 'Profile'
      refresh()
    }
    if (target === 'Decks' && param) {
      const spot = seatsById.get(param.toUpperCase())
      if (spot) seatView(spot)
      else {
        const k = decks.find((d) => d[0].toLowerCase() === param.toLowerCase())
        if (k) sheetFocus(k[0])
      }
    }
    if (target === 'Stations' && ['A', 'B', 'C'].includes(param.toUpperCase())) sheetFocus(param.toUpperCase())
    applying = false
    if (internal) publish()
    else lastRoute = route()
  }
  const observer = new ResizeObserver(() => dimensions())
  function dispose() {
    if (signal.aborted) return
    life.abort()
    observer.disconnect()
    if (pending) cancelAnimationFrame(pending)
    scanner?.dispose()
    for (const tiles of loaded.values()) dropImages(tiles)
    closeDialogs()
    wrapper.remove()
  }
  try {
    await setView(view)
    observer.observe(viewport)
    return { dispose, setView }
  } catch (e) {
    dispose()
    throw e
  }
  // Optical cuts of the parked aircraft. Compressed records are decoded only
  // when their station is visited. Each segment preserves its original mesh ID.
  function createScanner() {
    const { stations: stops, parts, groups, units_per_m: quantum } = book.scan
    const metres = 1 / quantum
    function frame(x, y, w, h) {
      return [x, y, Math.max(0.01, Math.min((W - Math.min(W * 0.1, 85)) / w, (H - Math.min(74, H * 0.17)) / h))]
    }
    const t = $('stationRange'),
      list = $('partList')
    const palettes = ['#bce3ff', '#67c7eb', '#cad0ff', '#77dec4', '#a8daf8', '#9abbea', '#a5d6ff', '#a2ecc7']
    const data = new Map(),
      seatIndex = new Map(),
      frames = new Map()
    stops.forEach((s, i) => {
      if (s.frame) frames.set(s.frame, i)
      for (const name of s.seats || []) seatIndex.set(name, i)
    })
    let layer = 'photo',
      bounds = 'body',
      index = stops.findIndex((s) => s.mm === 24064)
    let active = -1,
      current = null,
      pointed = -1,
      updateFrame = 0
    let needsList = true,
      held = false,
      requested = null
    const entry = () => stops[index],
      step = () => String(index + 1).padStart(3, '0')
    const natural = (code) => code.replaceAll('  ', ' ').trim()
    const nameOf = (id) => natural(translate(parts[id][0])).replace(/^P42 E(\d) ([LR]) /, 'E$1 $2 · ')
    const moduleOf = (id) => translate(groups[parts[id][1]][0])
    const previews = new Map()
    let targetSeat = '',
      task = null
    function prepare() {
      if (current?.mm === entry().mm) return current
      return null
    }
    function finish() {
      if (signal.aborted || plane !== 'Scan') return
      if (targetSeat) {
        const found = [...current.seats.keys(), ...current.sections.keys()].find((q) => parts[q][0].startsWith(targetSeat + ' · '))
        if (found != null) pick(found, seatIndex.get(targetSeat) === index)
        else targetSeat = ''
      }
      needsList = true
      indexParts()
      whenDrawn()
    }
    function loadCut() {
      const row = entry()
      if (held || task?.row === row) return
      if (data.has(row.mm)) {
        current = data.get(row.mm)
        data.delete(row.mm)
        data.set(row.mm, current)
        finish()
        return
      }
      const job = (task = { row, tiles: row.tiles.map((t) => ({ t, im: null })), ac: new AbortController() })
      fetch(new URL(row.file, base), { signal: job.ac.signal })
        .then((response) => {
          if (!response.ok) throw Error('Could not load section ' + row.mm)
          return response.arrayBuffer()
        })
        .then((buf) => {
          if (task !== job) return
          current = decodeSection(row, new Uint8Array(buf), book.scan, palettes)
          current.tiles = job.tiles
          task = null
          data.set(row.mm, current)
          while (data.size > 3) {
            const first = data.keys().next().value
            dropImages(data.get(first).tiles)
            data.delete(first)
          }
          finish()
        })
        .catch((e) => {
          if (task === job && !job.ac.signal.aborted) {
            task = null
            fail(e)
          }
        })
    }
    function suspend() {
      if (updateFrame) cancelAnimationFrame(updateFrame)
      if (plane !== 'Scan') for (const q of data.values()) dropImages(q.tiles)
      held = false
      decoding = null
      display?.im.close()
      display = null
      updateFrame = 0
      if (task) {
        task.ac.abort()
        dropImages(task.tiles)
        task = null
      }
    }
    let display = null,
      decoding = null
    async function requestPreview(row) {
      decoding = row
      const [id, offset, n, ppm] = row.preview
      if (!previews.has(id)) previews.set(id, load('preview-' + id + '.bin'))
      try {
        const bytes = await previews.get(id)
        if (!held || row !== decoding || signal.aborted) return
        const im = await createImageBitmap(new Blob([bytes.subarray(offset, offset + n)], { type: 'image/png' }))
        if (!held || row !== decoding || signal.aborted) {
          im.close()
          return
        }
        display?.im.close()
        display = { im, row, ppm }
        whenDrawn()
      } catch {
        // The optional drag preview can fail without blocking the full section.
        previews.delete(id)
      }
    }
    function previewReady() {
      if (decoding !== entry()) requestPreview(entry())
      return !!display
    }
    function previewStill() {
      if (!display) return
      const { im, row, ppm } = display
      const [x, y] = toScreen([row.bounds[0] - 1 / ppm, row.bounds[3] + 1 / ppm])
      ctx.save()
      ctx.globalAlpha = 0.91
      ctx.drawImage(im, x, y, (im.width * scale) / ppm, (im.height * scale) / ppm)
      ctx.restore()
    }

    const button = (label, title, action) => {
      const b = document.createElement('button')
      b.type = 'button'
      b.textContent = label
      b.title = title
      b.addEventListener('click', action)
      return b
    }
    function panel(open) {
      if (open) {
        $('filter').value = ''
        needsList = true
        popup('partsPane')
        indexParts()
      } else $('partsPane').close()
    }
    function indexParts() {
      if (!needsList || !prepare() || held || plane !== 'Scan' || !$('partsPane').open) return

      needsList = false
      const old = [...list.querySelectorAll('details[open]')].map((e) => Number(e.dataset.group))
      const frag = document.createDocumentFragment()
      const selected = active < 0 ? null : parts[active][1]
      for (const [g, ids] of current.byGroup) {
        const folder = document.createElement('details'),
          head = document.createElement('summary')
        folder.dataset.group = g
        folder.open = old.includes(g) || selected === g
        head.style.setProperty('--item', palettes[groups[g][1]])
        const title = document.createElement('span'),
          count = document.createElement('span')
        title.textContent = translate(groups[g][0])
        count.textContent = String(ids.length)
        head.append(title, count)
        folder.append(head)
        for (const id of ids) {
          const b = button(nameOf(id), nameOf(id), () => pick(id, true))
          b.setAttribute('aria-pressed', String(id === active))
          b.dataset.part = id
          folder.append(b)
        }
        frag.append(folder)
      }
      const prev = list.scrollTop
      list.replaceChildren(frag)
      list.scrollTop = prev
      filter()
    }
    function filter() {
      const fold = (s) => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/ß/g, 'ss')
      const needle = fold($('filter').value.trim())
      const matches = (label, original) => fold(label).includes(needle) || (de && fold(original).includes(needle))
      let visible = 0
      for (const group of list.querySelectorAll('details')) {
        const matched = matches(group.querySelector('summary span').textContent, groups[group.dataset.group][0])
        let hits = 0
        for (const b of group.querySelectorAll('button')) {
          b.hidden = !matched && !matches(b.textContent, parts[b.dataset.part][0])
          if (!b.hidden) hits++
        }
        if (needle || group.dataset.filtered) {
          group.open = !!needle && hits > 0
          group.dataset.filtered = needle
        }
        group.hidden = hits === 0
        visible += hits
      }
      hide('noParts', visible > 0)
    }
    function title() {
      const row = entry()
      const labels = row.seats?.map((k) => k.slice(0, -1))
      return row.frame
        ? (de ? 'Spant ' : 'Frame ') + row.frame
        : labels
          ? (de ? 'Reihe ' : 'Row ') + [...new Set(labels)].join(' / ')
          : (de ? 'Schnitt ' : 'Section ') + (index + 1)
    }
    function readout() {
      return (de ? 'Schnitt ' : 'Cut ') + (index + 1) + (de ? ' von ' : ' of ') + stops.length + '   ·   ' + format(entry().mm * 0.001, 3)
    }

    function refreshPanel() {
      const row = entry()
      t.value = row.mm
      t.setAttribute('aria-valuetext', title() + ', ' + format(row.mm * 0.001, 3))
      $('planeNeedle').style.left = (100 * row.mm) / 72730 + '%'
      $('location').textContent = title()
      $('position').textContent = format(row.mm * 0.001, 3)
      $('prior').disabled = index === 0
      $('following').disabled = index === stops.length - 1
      $('partTotal').textContent = de
        ? row.objects + (row.objects === 1 ? ' geschnittenes Teil' : ' geschnittene Teile')
        : row.objects + (row.objects === 1 ? ' intersected part' : ' intersected parts')
      $('layers').setAttribute('aria-label', panelText('Scan layers and framing'))
      const browse = de
        ? row.objects + (row.objects === 1 ? ' Teil anzeigen' : ' Teile anzeigen')
        : 'Browse ' + row.objects + ' parts'
      $('parts').setAttribute('aria-label', browse)
      $('parts').title = browse
      $('where').setAttribute('aria-label', readout() + '. ' + panelText('Find a seat, frame or distance'))
      $('stationRange').setAttribute('aria-description', de
        ? 'Ziehen, um durch ' + stops.length + ' Schnitte zu blättern'
        : 'Drag to move through ' + stops.length + ' sections')
      hide('partSeat', !targetSeat || !onOpen3D)
      setButton('layer', layer)
      setButton('bounds', active >= 0 ? 'custom' : bounds)
      if (active >= 0) {
        $('partName').textContent = nameOf(active)
        $('partParent').textContent = moduleOf(active)
      }
      hide('partCard', active < 0 || inspecting)
      const p = geometry.Scan
      p.w = row.width
      p.cx = 0
      p.cy = row.base + row.height / 2
      p.h = row.height
    }

    function centered() {
      const rec = entry(),
        w = rec.width,
        h = rec.height
      if (rec.mm >= 70150 && bounds === 'body') {
        const [a, b, c, d] = rec.bounds
        const z = b + (d - b) * 0.5
        return frame((c + a) * 0.5, z, Math.max(1, c - a + 0.28), Math.max(1, d - b + 0.28))
      }
      if (bounds === 'span') return frame(0, rec.base + h / 2, w, h)
      const z = rec.mm < 1459 ? 5.3 : rec.mm < 4700 ? 4.7 : rec.mm < 52000 ? 6.15 : rec.mm < 60000 ? 6.6 : 8
      return frame(
        0,
        z,
        rec.mm < 1459 ? 5.5 : rec.mm < 4700 ? 7.2 : rec.mm > 60200 ? 5.5 : 8.95,
        rec.mm < 1459 ? 5.9 : rec.mm < 4700 ? 9.8 : rec.mm > 60200 ? 6 : 10.75,
      )
    }
    function clear() {
      if (override && current) dropImages(current.tiles)
      targetSeat = ''
      active = -1
      pointed = -1
      hide('partCard', true)
      list.querySelector('[aria-pressed=true]')?.setAttribute('aria-pressed', 'false')
      setButton('bounds', bounds)
    }
    function pick(id, magnify = false) {
      const seat = layer !== 'paths' && prepare()?.seats.get(id)
      const q = seat || prepare()?.sections.get(id)
      if (!q) return
      clear()
      active = id
      override = ''
      measure = []
      inspecting = false
      const prefix = parts[id][0].split(' · ')[0]
      if (seatIndex.has(prefix)) targetSeat = prefix
      const hit = list.querySelector('button[data-part="' + id + '"]')
      if (hit) {
        hit.setAttribute('aria-pressed', 'true')
        if ($('partsPane').open) {
          hit.parentElement.open = true
          const clip = list.getBoundingClientRect(),
            at = hit.getBoundingClientRect()
          if (at.bottom > clip.bottom || at.top < clip.top) list.scrollTop += at.top - clip.top - 36
        }
      }
      if (magnify) {
        const minimum = layer === 'paths' ? 0.74 : 2.55
        const w = Math.max(minimum, (q.x1 - q.x0) * 1.6),
          h = Math.max(minimum, (q.y1 - q.y0) * 1.68)
        ;[cx, cy, scale] = frame((q.x0 + q.x1) / 2, (q.y0 + q.y1) / 2, w, h)
        if (layer !== 'paths') scale = Math.min(248, scale)
        panel(false)
      }
      refresh()
    }
    function show(i, id = null) {
      index = clamp(i, 0, stops.length - 1)
      if (task && task.row !== entry()) {
        task.ac.abort()
        dropImages(task.tiles)
        task = null
      }
      if (!prepare()) current = null
      needsList = true
      list.replaceChildren()
      clear()
      override = ''
      measure = []
      cursor(null)
      $('goto').removeAttribute('aria-invalid')
      if (plane !== 'Scan') choose('Scan')
      else {
        refresh()
        ;[cx, cy, scale] = centered()
        initial = scale
      }
      targetSeat = id || ''
      if (prepare() && targetSeat) finish()
      if (!held && !prepare()) loadCut()
      whenDrawn()
    }

    function closest(mm) {
      let best = 0
      for (let j = 1; j < stops.length; j++)
        if (Math.abs(stops[j].mm - mm) < Math.abs(stops[best].mm - mm)) best = j
      return best
    }
    function go(text, selected = '') {
      let key = String(text).trim().toUpperCase().replace(/\s+/g, '').replace(',', '.').replace(/^SPANT/, 'FR').replace(/^SITZ/, '')
      if (seatIndex.has(key)) {
        show(seatIndex.get(key), key)
        return true
      }
      if (key.startsWith('FR') && frames.has(key.slice(2))) {
        show(frames.get(key.slice(2)))
        return true
      }
      if (/^\d*(?:\.\d+)?M?$/.test(key) && /\d/.test(key)) {
        const mm = parseFloat(key) * 1000
        if (mm >= 0 && mm <= 72730) {
          const i = closest(mm)
          show(i, seatIndex.has(selected) ? selected : null)
          if (Math.abs(entry().mm - mm) > 0.5) {
            override = (de ? 'Nächster Schnitt · ' : 'Nearest cut · ') + format(entry().mm / 1000, 3)
            refresh()
          }
          return true
        }
      }
      return false
    }
    const tester = document.createElement('canvas').getContext('2d')
    function nearest(x, y, r) {
      if (!prepare()) return -1
      const { sections, raw, seats } = prepare()
      if (layer !== 'paths') {
        for (const [id, q] of seats) {
          if (x >= q.x0 && x <= q.x1 && y >= q.y0 && y <= q.y1 && tester.isPointInPath(q.path, x, y, 'evenodd'))
            return id
        }
      }
      let best = -1,
        best2 = r * r
      for (const q of sections.values()) {
        if (x < q.x0 - r || x > q.x1 + r || y < q.y0 - r || y > q.y1 + r) continue
        for (let k = q.first; k < q.end; k += 5) {
          const ax = raw[k + 1] * metres,
            ay = raw[k + 2] * metres,
            u = raw[k + 3] * metres - ax,
            v = raw[k + 4] * metres - ay
          const t = clamp(((x - ax) * u + (y - ay) * v) / (u * u + v * v), 0, 1)
          const dx = x - (ax + u * t),
            dy = y - (ay + v * t)
          const d = dx * dx + dy * dy
          if (d < best2) {
            best2 = d
            best = q.id
          }
        }
      }
      return best
    }
    function indicate(p) {
      if (inspecting || pointers.size || held) return
      const k = p ? nearest(p[0], p[1], 6 / scale) : -1
      if (k !== pointed) {
        pointed = k
        whenDrawn()
      }
    }
    function select([x, y]) {
      const k = nearest(x, y, (narrow ? 13 : 8) / scale)
      if (k < 0) {
        clear()
        refresh()
        return
      }
      pick(k)
    }
    function images(row) {
      if (!row.tiles.length) return false
      let ok = true
      for (const tile of row.tiles) {
        const t = tile.t
        const [x, y] = toScreen([t.x, t.y])
        const w = t.w * scale,
          h = t.h * scale
        if (x + w < 0 || x > W || y + h < 0 || y > H) continue
        if (!tile.im) {
          tile.im = requestImage(t.image)
        }
        const im = tile.im
        if (!im.complete || !im.naturalWidth) {
          ok = false
          continue
        }
        paint(im, x, y, w, h)
      }
      return ok
    }
    function draw() {
      stage.dataset.station = entry().mm
      stage.dataset.raster = 'false'
      stage.dataset.section = step()
      $('export').disabled = !prepare() || held
      if (held) {
        previewStill()
        return false
      }
      if (!prepare() && !task && !override) loadCut()
      const cur = prepare()
      if (!cur) {
        if (display?.row === entry()) previewStill()
        if (task && layer !== 'paths') images(task)
        return false
      }
      display?.im.close()
      display = null
      const withPlate = layer !== 'paths' && !!cur.tiles.length
      const ready = !withPlate || images(cur)
      const full = withPlate && ready
      ctx.save()
      ctx.translate(W * 0.5 - cx * scale, H * 0.5 + cy * scale)
      ctx.scale(scale, -scale)
      ctx.lineJoin = 'round'
      ctx.lineCap = 'round'
      if (!full || layer === 'edges') {
        ctx.lineWidth = clamp(0.64 + Math.log2(scale / 18) * 0.14, 0.55, 1.42) / scale
        ctx.globalAlpha = full ? 0.79 : 0.96
        const l = toWorld([0, H]),
          r = toWorld([W, 0])
        for (const p of cur.sections.values()) {
          if (p.x1 < l[0] || p.x0 > r[0] || p.y1 < l[1] || p.y0 > r[1]) continue
          ctx.strokeStyle = full ? '#00ceff' : p.color
          ctx.stroke(p.path)
        }
        ctx.globalAlpha = 1
      }
      for (const id of [pointed === active ? -1 : pointed, active]) {
        if (id < 0 || inspecting) continue
        const silhouette = full && cur.seats.get(id)
        const q = silhouette || cur.sections.get(id)
        if (!q) continue
        if (silhouette) {
          ctx.fillStyle = id === active ? '#57b7ff5b' : '#cdeeff31'
          ctx.fill(q.path, 'evenodd')
        }
        ctx.lineWidth = (id === active ? 4.1 : 3.3) / scale
        ctx.strokeStyle = '#071421be'
        ctx.stroke(q.path)
        ctx.lineWidth = (id === active ? 2.45 : 1.55) / scale
        ctx.strokeStyle = id === active ? colors.accent : '#def9ff'
        ctx.stroke(q.path)
      }
      ctx.restore()
      indexParts()
      stage.dataset.cutMode = layer
      stage.dataset.part = active < 0 ? '' : parts[active][0]
      stage.dataset.bounds = bounds
      stage.dataset.edges = entry().segments
      stage.dataset.objectCount = entry().objects
      stage.dataset.raster = full ? 'true' : 'false'
      stage.style.cursor = inspecting ? 'crosshair' : pointers.size ? 'grabbing' : pointed >= 0 ? 'pointer' : 'grab'
      return ready
    }
    function setFrame(value) {
      bounds = value
      clear()
      closeDialogs()
      fit()
    }
    function key(e) {
      if (plane !== 'Scan') return false
      if (e.key === 'e' || e.key === 'E') {
        openExport()
        return true
      }
      if (e.key === 'Escape') {
        if ($('partsPane').open) {
          panel(false)
          return true
        }
        if (active >= 0 && !inspecting) {
          clear()
          refresh()
          return true
        }
      }
      if (e.key === '[' || e.key === ']') {
        show(index + (e.key === '[' ? -1 : 1))
        return true
      }
      return false
    }
    async function openExport() {
      panel(false)
      if (!prepare() || $('saveCut').open) return
      const prev = current
      try {
        book.scan.cad ??= await compressed('export')
        if (signal.aborted || plane !== 'Scan' || current !== prev || root.querySelector('dialog[open]')) return
        saveSection({ current, row: entry(), index: index + 1, active, book, $, setButton, options })
      } catch (e) {
        fail(e)
      }
    }
    $('export').onclick = openExport
    $('profileThumb').src = new URL('profile.webp', base)
    $('filter').oninput = filter
    $('partSeat').onclick = () => {
      if (targetSeat) onOpen3D?.('sit/' + targetSeat)
    }

    $('prior').onclick = () => show(index - 1)
    $('following').onclick = () => show(index + 1)
    $('parts').onclick = () => panel(true)
    $('unpick').onclick = () => {
      clear()
      refresh()
    }
    $('locator').onsubmit = (e) => {
      e.preventDefault()
      if (go($('goto').value)) {
        $('goto').value = ''
        $('goto').blur()
        closeDialogs()
      } else {
        $('goto').setAttribute('aria-invalid', 'true')
        $('error').textContent = panelText('Try 71A, FR 42 or 24.064 m.')
      }
    }
    $('goto').oninput = () => {
      $('goto').removeAttribute('aria-invalid')
      $('error').textContent = ''
    }
    function finishSlide() {
      held = false
      decoding = null
      if (updateFrame) {
        cancelAnimationFrame(updateFrame)
        updateFrame = 0
        show(requested)
      }
      publish()
      whenDrawn()
    }
    function moveTo(mm) {
      requested = closest(mm)
      if (!updateFrame)
        updateFrame = requestAnimationFrame(() => {
          updateFrame = 0
          show(requested)
        })
    }
    function pull(e) {
      if (!held || !e.isPrimary) return
      const rect = $('mini').getBoundingClientRect()
      moveTo(clamp((e.clientX - rect.x) / rect.width, 0, 1) * 72730)
    }
    t.addEventListener('pointerdown', (e) => {
      if (!e.isPrimary || e.button !== 0) return
      e.preventDefault()
      t.focus({ preventScroll: true })
      held = true
      t.setPointerCapture(e.pointerId)
      pull(e)
    })
    t.addEventListener('pointermove', pull)
    t.addEventListener('pointerup', (e) => {
      pull(e)
      finishSlide()
    })
    t.addEventListener('pointercancel', finishSlide)
    t.addEventListener('lostpointercapture', () => {
      if (held) finishSlide()
    })
    t.addEventListener('input', () => {
      if (!held) moveTo(+t.value)
    })
    t.onkeydown = (e) => {
      const v = {
        ArrowUp: index + 1,
        ArrowRight: index + 1,
        ArrowLeft: index - 1,
        ArrowDown: index - 1,
        Home: 0,
        End: stops.length - 1,
        PageDown: index - 10,
        PageUp: index + 10,
      }[e.key]
      if (v != null) {
        e.preventDefault()
        e.stopPropagation()
        show(v)
      }
    }
    options('layer').forEach(
      (b) =>
        (b.onclick = () => {
          layer = b.dataset.layer
          pointed = -1
          if (active >= 0 && layer === 'paths' && !prepare()?.sections.has(active)) clear()
          closeDialogs()
          refresh()
        }),
    )
    options('bounds').forEach((b) => (b.onclick = () => setFrame(b.dataset.bounds)))

    return {
      refreshPanel,
      centered,
      draw,
      readout,
      clear,
      select,
      indicate,
      go,
      key,
      suspend,
      previewReady,
      layerName: () => ({ photo: 'Model', edges: 'Overlay', paths: 'Cut lines' })[layer],
      route: () => 'scan/' + (seatIndex.get(targetSeat) === index
        ? targetSeat
        : String(entry().mm / 1000) + (targetSeat ? '/' + targetSeat : '')),
      scrubbing: () => held,
      dispose: () => {
        suspend()
        for (const row of data.values()) dropImages(row.tiles)
        display?.im.close()
        previews.clear()
        data.clear()
      },
    }
  }
}
