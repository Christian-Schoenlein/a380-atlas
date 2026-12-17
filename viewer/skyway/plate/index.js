import { de, t as translate } from '../lang/core.js'
import { localizePanel, panelText, decimalLabel } from '../lang/panels.js'
import { readPlate, Tiles } from './tiles.js'
import { Camera, clamp } from './camera.js'
import { Labels, number } from './labels.js'
import { html, icon } from './ui.js'
import style from './style.css'

const normalize = (s) =>
  s
    .toLowerCase()
    .replace(/ß/g, 'ss')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[^a-z0-9]+/g, ' ')
    .trim()
const distance = (a, b) => Math.hypot(a.x - b.x, a.y - b.y)
const mid = (a, b) => ({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 })

export async function mountPlate(host, { base, view = '', onView, onOpen3D, onScan, onError, onClose, onGallery }) {
  const meta = await readPlate(base)
  const wrapper = document.createElement('div')
  const root = wrapper.attachShadow({ mode: 'open' })
  root.innerHTML = '<style>' + style + '</style>' + html
  localizePanel(root)
  host.append(wrapper)
  const $ = (id) => root.getElementById(id)
  const stage = $('stage'),
    canvas = $('picture'),
    ctx = canvas.getContext('2d')
  const life = new AbortController(),
    { signal } = life
  const pointers = new Map()
  const records = Object.entries(meta.parts).map(([code, part]) => {
    const name = translate(part[1])
    const path = translate(part[2])
    return {
      code: Number(code),
      id: part[0],
      name,
      path,
      x: part[3],
      y: part[4],
      radius: part[7],
      text: normalize([part[1], part[2], ...(de ? [name, path] : [])].join(' ')),
    }
  })
  const byId = new Map(records.map((r) => [r.id, r]))
  const markers = meta.markers.map((m, i) => {
    const label = translate(m.label)
    const group = translate(m.group)
    return {
      ...m, i, label, group, note: translate(m.note),
      text: normalize([number(i + 1), m.label, m.group, ...(de ? [label, group] : [])].join(' ')),
    }
  })
  let raf = 0,
    dpr = 1,
    selected = null,
    showLabels = true,
    token = 0,
    hoverToken = 0,
    home = true,
    last = '',
    touching = null,
    hoverTimer,
    zoomEnd
  let tab = 'landmarks',
    results = [],
    shown = 0,
    turnOverride = null,
    zooming = false
  const cam = new Camera(meta, draw)
  const tiles = new Tiles(base, meta, draw, fail)
  const labels = new Labels($, { markers }, (index) => go(index))
  cam.prefetch = (to) => tiles.prefetch(Object.assign(Object.create(cam), to), dpr)
  let layout = ''
  function fail(err) {
    if (signal.aborted) return
    $('problem').hidden = false
    onError?.(err)
  }
  function draw() {
    if (raf || signal.aborted) return
    raf = requestAnimationFrame(render)
  }
  function render(t) {
    raf = 0
    if (!cam.w || !cam.h || signal.aborted) return
    cam.advance(t)
    const moving = !!cam.glide || pointers.size > 0 || zooming
    ctx.setTransform(1, 0, 0, 1, 0, 0)
    ctx.clearRect(0, 0, canvas.width, canvas.height)
    const tint = selected?.index == null ? selected?.code : null
    const { level, ready } = tiles.paint(ctx, cam, dpr, moving, tint)
    canvas.dataset.level = String(level)
    canvas.dataset.settled = String(ready)
    canvas.dataset.transform = [cam.x, cam.y, cam.mx, cam.my, cam.scale, cam.angle].join(',')
    canvas.dataset.selected = selected ? String(meta.parts[selected.code][0]) : ''
    canvas.dataset.mark = selected?.index != null ? String(selected.index + 1) : ''
    $('wait').hidden = ready || moving || [...tiles.images.values()].some((t) => t.ready)
    const key = [
      cam.x,
      cam.y,
      cam.angle,
      cam.scale,
      cam.w,
      cam.h,
      cam.mx,
      cam.my,
      selected?.code,
      showLabels,
      home,
      moving,
    ].join('|')
    if (key !== layout) {
      labels.layout(cam, showLabels, selected, home, moving)
      layout = key
    }
    const zoom = turnOverride == null ? cam.zoom : cam.scale / cam.frame(turnOverride).scale
    $('zoom').textContent = (home && !moving ? '1' : decimalLabel(zoom.toFixed(zoom < 10 ? 1 : 0).replace(/\.0$/, ''))) + '×'
    $('less').disabled = home && !moving
    $('more').disabled = cam.scale >= 2.799
  }
  function resize() {
    const w = stage.clientWidth,
      h = stage.clientHeight
    if (!w || !h) return
    const top = $('step').getBoundingClientRect().bottom - stage.getBoundingClientRect().top + 9
    const bottom = $('tools').getBoundingClientRect().top - stage.getBoundingClientRect().top - 9
    const prevScale = cam.scale / (cam.base || cam.scale)
    cam.resize(w, h, top, bottom)
    dpr = Math.min(devicePixelRatio || 1, 2.5, Math.sqrt(10000000 / (w * h)))
    canvas.width = Math.round(w * dpr)
    canvas.height = Math.round(h * dpr)
    labels.measure()
    layout = ''
    if (home) cam.snap(cam.frame(turnOverride ?? cam.normal))
    else if (selected) focus(false)
    else cam.snap({ scale: clamp(prevScale * cam.base, cam.base, 2.8), mx: w / 2, my: (top + bottom) / 2 })
  }
  function publish(route, external) {
    const changed = route !== last
    last = route
    if (changed && !external) onView?.(route)
  }
  function hideTip() {
    hoverToken++
    clearTimeout(hoverTimer)
    $('tip').hidden = true
    canvas.style.cursor = ''
  }
  function info() {
    hideTip()
    const card = $('info')
    card.hidden = !selected
    layout = ''
    if (!selected) return
    const m = markers[selected.index]
    const p = meta.parts[selected.code]
    $('group').textContent = m ? m.group : panelText('Selected part')
    $('name').textContent = m ? m.label : translate(p[1])
    $('note').textContent = m ? m.note : translate(p[2])
    $('note').hidden = !$('note').textContent
    const gallery = !onOpen3D && onGallery
    $('visit').hidden = !gallery && (!m || !onOpen3D)
    if (gallery) {
      $('visit').querySelector('span').textContent = panelText('Gallery')
      $('visit').title = panelText('Open gallery')
      $('visit').setAttribute('aria-label', panelText('Open gallery'))
    }
    $('isolate').hidden = !onOpen3D
    $('scan').hidden = !onScan
    $('actions').hidden = !onOpen3D && !onScan && !gallery
    card.scrollTop = 0
  }
  function update() {
    info()
    const i = selected?.index
    $('counter').textContent = i == null ? panelText('Landmarks') : number(i + 1) + ' / ' + markers.length
    $('labels').setAttribute('aria-pressed', String(showLabels))
    $('labels').querySelector('svg').outerHTML = icon(showLabels ? 'labels' : 'hidden')
    draw()
  }
  function fit(ease = true, external = false) {
    token++
    selected = null
    home = true
    turnOverride = null
    update()
    cam.move(cam.frame(cam.normal), ease)
    publish('', external)
  }
  function close() {
    token++
    selected = null
    update()
    if (cam.glide) cam.glide = null
    publish('', false)
  }
  function toggleLabels() {
    showLabels = !showLabels
    update()
  }
  function focus(ease, keep = false) {
    const m = markers[selected.index]
    const box = $('info').getBoundingClientRect(),
      outer = stage.getBoundingClientRect()
    let mx = cam.w / 2,
      my = (cam.top + box.top - outer.top) / 2
    if (cam.h <= 550) {
      mx = (cam.w + box.right - outer.left) / 2
      my = (cam.top + cam.bottom) / 2
    }
    const p = meta.parts[selected.code]
    const factor = m ? m.zoom : clamp(850 / Math.max(1, p[7]), 7, 22)
    const scale = keep ? cam.scale : clamp(cam.detail * factor, cam.base, 2.8)
    const to = { x: selected.x, y: selected.y, mx, my, scale, angle: 0 }
    if (keep) {
      const at = cam.project(selected.x, selected.y)
      if (at.x > 24 && at.x < cam.w - 24 && at.y > cam.top && at.y < box.top - outer.top - 20) {
        cam.glide = null
        draw()
        return
      }
      to.angle = cam.angle
    }
    cam.move(to, ease)
  }
  function go(index, ease = true, external = false) {
    const m = markers[index]
    if (!m) return
    token++
    home = false
    turnOverride = null
    selected = { index, code: m.index, x: m.x, y: m.y }
    update()
    focus(ease)
    publish(number(index + 1), external)
  }
  function step(by) {
    const i = selected?.index
    go(i == null ? (by > 0 ? 0 : markers.length - 1) : (i + by + markers.length) % markers.length)
  }
  function choose(code, x, y, ease = true, external = false, keep = false) {
    if (!meta.parts[code]) return
    token++
    home = false
    turnOverride = null
    selected = { code, x, y }
    update()
    focus(ease, keep)
    publish('p' + x + ',' + y, external)
  }
  async function pick(x, y, external = false) {
    const seq = ++token
    hideTip()
    x = Math.floor(x)
    y = Math.floor(y)
    const code = await tiles.hit(x, y)
    if (seq !== token || signal.aborted) return
    if (!code) {
      if (external) fit(false, true)
      else close()
      return
    }
    choose(code, x, y, !external, external, !external && !home && cam.zoom > 2.2)
  }
  async function setView(ref = '') {
    if (signal.aborted) return
    const value = String(ref || '').replace(/^#?(?:atlas|plate)\/?/, '')
    $('library').close()
    if (/^\d+$/.test(value) && Number(value) >= 1 && Number(value) <= markers.length)
      go(Number(value) - 1, false, true)
    else if (/^p\d+,\d+$/.test(value)) {
      const [x, y] = value.slice(1).split(',').map(Number)
      await pick(x, y, true)
    } else if (/^id\/\d+$/.test(value) && byId.has(Number(value.slice(3)))) {
      const q = byId.get(Number(value.slice(3)))
      choose(q.code, q.x, q.y, false, true)
    } else fit(false, true)
  }
  function turn() {
    hideTip()
    const angle = Math.abs(cam.angle) > 0.1 ? 0 : (Math.PI * 80) / 180
    if (home) {
      turnOverride = angle
      cam.move(cam.frame(angle))
    } else cam.move({ x: cam.x, y: cam.y, mx: cam.mx, my: cam.my, angle, scale: cam.scale })
  }
  function jump(isolate) {
    if (!selected) return
    const shot = markers[selected.index]?.view
    if (!onOpen3D) {
      onGallery?.(shot || '41-01')
      return
    }
    onOpen3D(!isolate && shot ? shot : 'part/' + meta.parts[selected.code][0])
  }
  function scan() {
    if (!selected || !onScan) return
    const value = meta.parts[selected.code][5]
    onScan('scan/' + (typeof value === 'number' ? value / 1000 : value))
  }
  function entry(q) {
    const btn = document.createElement('button')
    const text = document.createElement('strong')
    const caption = document.createElement('span')
    if (tab === 'landmarks') {
      const img = document.createElement('i')
      img.style.setProperty('--x', (q.i % 5) * 25 + '%')
      img.style.setProperty('--y', (Math.floor(q.i / 5) * 100) / 7 + '%')
      text.textContent = q.label
      caption.textContent = number(q.i + 1)
      btn.append(img, text, caption)
      btn.dataset.index = q.i + 1
      btn.setAttribute('aria-current', String(q.i === selected?.index))
      btn.onclick = () => {
        $('library').close()
        go(q.i)
      }
    } else {
      text.textContent = q.name
      caption.textContent = q.path
      btn.append(text, caption)
      btn.dataset.part = q.id
      btn.setAttribute('aria-current', String(q.code === selected?.code))
      btn.onclick = () => {
        $('library').close()
        choose(q.code, q.x, q.y)
      }
    }
    return btn
  }
  function append() {
    const list = $('results'),
      frag = document.createDocumentFragment()
    const end = Math.min(results.length, shown + 52)
    for (; shown < end; shown++) {
      const item = results[shown]
      if (tab === 'landmarks' && item.group !== results[shown - 1]?.group) {
        const group = document.createElement('h3')
        group.textContent = item.group
        frag.append(group)
      }
      frag.append(entry(item))
    }
    list.append(frag)
  }
  function filter() {
    const q = normalize($('query').value)
    const all = tab === 'landmarks' ? markers : records
    results = !q ? all : all.filter((item) => q.split(' ').every((k) => item.text.includes(k)))
    if (tab === 'parts' && q)
      results.sort((a, b) => Number(normalize(b.name) === q) - Number(normalize(a.name) === q))
    const list = $('results')
    list.replaceChildren()
    list.scrollTop = 0
    shown = 0
    if (!results.length) {
      const p = document.createElement('p')
      p.textContent = panelText('No matches.')
      list.append(p)
    } else append()
  }
  function setTab(key, clear = false) {
    tab = key
    for (const id of ['parts', 'landmarks']) $(id).setAttribute('aria-pressed', String(tab === id))
    $('query').placeholder = key === 'landmarks' ? panelText('Find a landmark') : panelText('Find a part or seat')
    if (clear) $('query').value = ''
    filter()
  }
  function library() {
    hideTip()
    $('library').style.setProperty('--thumbs', 'url("' + new URL('landmarks.webp', base) + '")')
    setTab('landmarks', true)
    $('library').showModal()
    const active = $('results').querySelector('[aria-current=true]')
    active?.scrollIntoView({ block: 'nearest' })
    if (!cam.mobile) $('query').focus()
  }
  $('library').onclick = (e) => {
    if (e.target !== $('library')) return
    const r = e.target.getBoundingClientRect()
    if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) e.target.close()
  }
  $('count').textContent = meta.visible.toLocaleString(de ? 'de-DE' : 'en-US')
  $('results').onscroll = () => {
    const r = $('results')
    if (shown < results.length && r.scrollTop + r.clientHeight > r.scrollHeight - 280) append()
  }
  $('landmarks').onclick = () => setTab('landmarks')
  $('parts').onclick = () => setTab('parts')
  $('query').oninput = filter
  $('query').onkeydown = (e) => {
    if (e.key === 'Enter') $('results').querySelector('button')?.click()
  }
  $('exit').onclick = () => $('library').close()
  $('prev').onclick = () => step(-1)
  $('next').onclick = () => step(1)
  $('index').onclick = library
  $('labels').onclick = toggleLabels
  $('turn').onclick = turn
  $('more').onclick = () => zoom(1.52)
  $('less').onclick = () => zoom(1 / 1.52)
  $('fit').onclick = () => fit()
  $('close').onclick = close
  $('visit').onclick = () => jump(false)
  $('isolate').onclick = () => jump(true)
  $('scan').onclick = scan
  function zoom(factor, pt = { x: cam.mx, y: cam.my }) {
    ++token
    hideTip()
    if (factor < 1 && cam.scale * factor <= cam.frame(cam.angle).scale) {
      fit(false)
      return
    }
    home = false
    cam.adjust(pt, pt, factor)
    zooming = true
    clearTimeout(zoomEnd)
    zoomEnd = setTimeout(() => {
      zooming = false
      draw()
    }, 90)
  }
  function relative(e) {
    const b = stage.getBoundingClientRect()
    return { x: e.clientX - b.left, y: e.clientY - b.top }
  }
  function hover(pt) {
    const seq = ++hoverToken
    clearTimeout(hoverTimer)
    hoverTimer = setTimeout(async () => {
      if (cam.glide || signal.aborted || pointers.size || zooming) return
      const { x, y } = cam.pos(pt.x, pt.y)
      const code = await tiles.hit(x, y)
      if (seq !== hoverToken || signal.aborted || pointers.size) return
      const tip = $('tip')
      tip.hidden = !code
      canvas.style.cursor = code ? 'pointer' : ''
      if (code) {
        tip.textContent = translate(meta.parts[code][1])
        tip.style.left = clamp(pt.x + 14, 5, cam.w - tip.offsetWidth - 5) + 'px'
        tip.style.top = clamp(pt.y + 16, 5, cam.h - tip.offsetHeight - 6) + 'px'
      }
    }, 55)
  }
  canvas.addEventListener(
    'wheel',
    (e) => {
      e.preventDefault()
      const delta = e.deltaY * (e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? cam.h : 1)
      zoom(Math.exp(-clamp(delta, -200, 200) * (e.ctrlKey ? 0.009 : 0.0037)), relative(e))
    },
    { passive: false },
  )
  canvas.onpointerdown = (e) => {
    if (e.button !== 0) return
    ++token
    hideTip()
    cam.glide = null
    canvas.setPointerCapture(e.pointerId)
    const pt = relative(e)
    pointers.set(e.pointerId, pt)
    touching = pointers.size === 1 ? pt : null
  }
  canvas.onpointermove = (e) => {
    const id = e.pointerId,
      from = pointers.get(id),
      to = relative(e)
    if (!from) {
      if (!pointers.size && e.pointerType === 'mouse') hover(to)
      return
    }
    pointers.set(id, to)
    if (touching && distance(touching, to) > 5) touching = null
    if (touching) return
    home = false
    if (pointers.size === 1) cam.adjust(from, to)
    else if (pointers.size === 2) {
      const b = pointers.get([...pointers.keys()].find((k) => k !== id))
      cam.adjust(mid(from, b), mid(to, b), distance(to, b) / Math.max(1, distance(from, b)))
    }
  }
  const release = (e) => {
    if (!pointers.has(e.pointerId)) return
    pointers.delete(e.pointerId)
    const pt = relative(e)
    if (e.type === 'pointerup' && touching && distance(touching, pt) < 6) {
      const { x, y } = cam.pos(pt.x, pt.y)
      pick(x, y)
    } else if (!pointers.size && cam.scale <= cam.frame(cam.angle).scale * 1.001) {
      home = true
      cam.snap(cam.frame(cam.angle))
    }
    touching = null
    draw()
  }
  canvas.onpointercancel = canvas.onlostpointercapture = canvas.onpointerup = release
  canvas.onpointerleave = hideTip
  window.addEventListener(
    'keydown',
    (e) => {
      if (
        e.defaultPrevented ||
        !host.isConnected ||
        !host.offsetWidth ||
        e.altKey ||
        e.ctrlKey ||
        e.metaKey ||
        $('library').open
      )
        return
      const t = e.composedPath()[0]
      if ((t !== document.body && t.getRootNode() !== root) || (t.closest('button') && e.key === 'Enter')) return
      const back = () => {
        if (selected || !home) fit()
        else onClose?.()
      }
      const commands = {
        arrowleft: () => step(-1),
        arrowright: () => step(1),
        '+': () => zoom(1.4),
        '=': () => zoom(1.4),
        '-': () => zoom(1 / 1.4),
        0: () => fit(),
        home: () => fit(),
        l: toggleLabels,
        i: library,
        a: () => onClose?.(),
        escape: back,
        enter: () => jump(false),
      }
      const key = e.key.toLowerCase()
      if (!Object.hasOwn(commands, key)) return
      if ((key === 'escape' || key === 'a') && !onClose && home && !selected) return
      e.preventDefault()
      e.stopPropagation()
      commands[key]()
    },
    { signal },
  )
  const observer = new ResizeObserver(() => {
    if (stage.clientWidth !== cam.w || stage.clientHeight !== cam.h) resize()
  })
  function dispose() {
    if (signal.aborted) return
    life.abort()
    ++token
    hideTip()
    observer.disconnect()
    tiles.dispose()
    clearTimeout(zoomEnd)
    if (raf) cancelAnimationFrame(raf)
    pointers.clear()
    $('library').close()
    wrapper.remove()
    canvas.width = canvas.height = 1
  }
  try {
    resize()
    await setView(view)
    observer.observe(stage)
    return { dispose, setView }
  } catch (e) {
    dispose()
    throw e
  }
}
