import { de, t as translate } from '../lang/core.js'
import { localizePanel, panelText } from '../lang/panels.js'
import style from './style.css'
import { icon as sharedIcon } from '../symbols.js'
import { imageGesture } from './gesture.js'
import { launch, trailer } from '../story/trailer.js'

const icons = {
  prev: 'M15 5l-7 7 7 7',
  next: 'M9 5l7 7-7 7',
  zoom: 'M16.5 16.5L21 21M18.5 10.5a8 8 0 1 1-16 0 8 8 0 1 1 16 0M7 10.5h7M10.5 7v7',
  fit: 'M16.5 16.5L21 21M18.5 10.5a8 8 0 1 1-16 0 8 8 0 1 1 16 0M7 10.5h7',
  filter:
    'M3 7h3m5 0h10M3 17h10m5 0h3M11 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0M18 17a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0',
}
const icon = (name) =>
  !icons[name]
    ? sharedIcon(name === 'grid' ? 'library' : name)
    : `<svg aria-hidden="true" viewBox="0 0 24 24"><path d="${icons[name]}"/></svg>`
const button = (action, label) =>
  `<button data-action="${action}" class="glass icon ${action}" aria-label="${label}" title="${label}">${icon(action)}</button>`
const groups = ['All', 'Exterior', 'On board', 'Structure', 'Engines', 'Systems']
const template = `
  <section id="browse" hidden>
    <header>
      <h1 tabindex="-1"><span></span><small aria-live="polite"></small></h1>
      <div id="filters" role="group" aria-label="Filter images">
        ${groups.map((group) => `<button data-filter="${group}">${group}</button>`).join('')}
      </div>
      <label id="compact" class="glass">${icon('filter')}<span></span>
        <select aria-label="Filter images">${groups.map((group) => `<option value="${group}">${group}</option>`).join('')}</select>
      </label>
    </header>
    <div id="wall"></div>
  </section>
  <section id="photo" aria-label="Photo viewer" hidden>
    <div id="canvas"><div id="frame"></div></div>
    <h2 tabindex="-1" aria-live="polite"><span></span><small></small></h2>
    ${button('prev', 'Previous image')}${button('next', 'Next image')}
    <div id="tools">
      ${button('grid', 'Gallery')}${button('zoom', 'Zoom in')}
      <button data-action="model">${icon('cube')}View in 3D</button>
    </div>
  </section>
  <section id="screen" hidden>
    <div id="screenTitle">${button('grid', 'Films')}<h2 tabindex="-1"></h2></div>
  </section>`

export async function mountCinema(host, { base, view = 'gallery', wallState, onView, onTitle, onOpen3D, onError, onClose }) {
  const wrapper = document.createElement('div')
  const root = wrapper.attachShadow({ mode: 'open' })
  root.innerHTML = `<style>${style}</style>${template}`
  const $ = (sel) => root.querySelector(sel)
  const controller = new AbortController()
  const { signal } = controller
  const browse = $('#browse'),
    wall = $('#wall'),
    screen = $('#screen'),
    photo = $('#photo')
  const frame = $('#frame'),
    zoom = $('.zoom')
  const link = (path) => new URL('../' + path, base).href
  const report = (error) => {
    if (!signal.aborted) onError?.(error)
  }
  const response = await fetch(new URL('index.json', base))
  if (!response.ok) throw new Error('Gallery unavailable (' + response.status + ')')
  const { gallery, films } = await response.json()
  if (de) for (const row of [...gallery, ...films]) row.title = translate(row.title)
  films.unshift(launch)
  const photos = new Map(gallery.map((row) => [row.id, row]))
  const movies = new Map(films.map((row) => [row.id, row]))
  let active = '',
    section = '',
    filter = 'All',
    rows = gallery,
    index = 0,
    video,
    preview,
    hi
  let hiTimer,
    drawn = '',
    lastFocus,
    savedScroll = 0
  localizePanel(root)
  host.append(wrapper)
  // A 3D visit tears down this panel. Restore the exact collection again
  // before choosing the current photograph, including its previous order.
  if (wallState && groups.includes(wallState.filter)) {
    filter = wallState.filter
    rows = filter === 'All' ? gallery : gallery.filter((row) => row.group === filter)
  }

  // Keep the entire contact sheet keyboard-accessible but decoded images only near the viewport.
  const observer = new IntersectionObserver(
    (entries) => {
      for (const { target, isIntersecting } of entries) {
        if (!target.isConnected) continue
        if (isIntersecting) target.src = target.dataset.src
        else if (target.hasAttribute('src')) target.removeAttribute('src')
      }
    },
    { root: wall, rootMargin: '85% 0px' },
  )
  function draw(kind) {
    const isGallery = kind === 'gallery'
    browse.classList.toggle('gallery', isGallery)
    $('h1 span').textContent = panelText(isGallery ? 'Gallery' : 'Films')
    $('h1 small').textContent = isGallery ? rows.length : ''
    for (const item of root.querySelectorAll('[data-filter]'))
      item.setAttribute('aria-pressed', String(item.dataset.filter === filter))
    $('select').value = filter
    $('#compact span').textContent = panelText(filter)
    observer.disconnect()
    const fragment = document.createDocumentFragment()
    for (const [i, row] of (isGallery ? rows : films).entries()) {
      const tile = document.createElement('button')
      tile.dataset.view = kind + '/' + row.id
      if (isGallery) tile.setAttribute('aria-label', row.title + ', ' + (i + 1) + (de ? ' von ' : ' of ') + rows.length)
      const img = new Image()
      img.alt = ''
      img.draggable = false
      img.decoding = 'async'
      img.onerror = () => {
        if (!img.isConnected || !img.hasAttribute('src')) return
        if (img.dataset.src && img.dataset.src !== link(row.file)) {
          img.src = img.dataset.src = link(row.file)
        } else report(new Error('Cannot display ' + row.title))
      }
      const poster = isGallery ? row : row === launch ? { file: launch.poster } : photos.get(row.poster)
      if (isGallery && i > 0) {
        img.dataset.src = new URL('thumb/' + row.id + '.webp', base).href
        observer.observe(img)
      } else {
        img.fetchPriority = 'high'
        img.src = link(poster.file)
      }
      tile.innerHTML = isGallery
        ? '<span></span>'
        : `<i class="glass">${icon('play')}</i><span></span><small>${row.duration}</small>`
      tile.querySelector('span').textContent = row.title
      tile.prepend(img)
      fragment.append(tile)
    }
    wall.replaceChildren(fragment)
    savedScroll = wallState?.top || 0
    wall.scrollTop = savedScroll
    drawn = kind
    lastFocus = wallState && [...wall.children].find(tile => tile.dataset.view === wallState.item)
    wallState = null
  }
  function select(group) {
    if (filter === group) return
    filter = group
    rows = filter === 'All' ? gallery : gallery.filter((row) => row.group === filter)
    drawn = ''
    if (!browse.hidden) draw('gallery')
  }
  const step = (delta) => navigate('gallery/' + rows[(index + delta + rows.length) % rows.length].id)
  function load4K(scale) {
    const row = rows[index]
    if (photo.hidden || hi || !row.print) return
    clearTimeout(hiTimer)
    if (scale > 1) return requestPrint(row)
    if (Math.min(frame.clientWidth, (frame.clientHeight * 40) / 23) * devicePixelRatio > 1920)
      hiTimer = setTimeout(() => requestPrint(row), 260)
  }
  function requestPrint(row) {
    const img = (hi = new Image())
    img.alt = ''
    img.draggable = false
    img.decoding = 'async'
    img.src = link(row.print)
    img
      .decode()
      .then(() => {
        if (hi === img && !signal.aborted) frame.append(img)
      })
      .catch((error) => {
        if (hi === img) report(error)
      })
  }
  const gestures = imageGesture(
    $('#canvas'),
    frame,
    step,
    (scale) => {
      const label = panelText(scale === 1 ? 'Zoom in' : 'Fit image')
      if (zoom.title !== label) {
        zoom.innerHTML = icon(scale === 1 ? 'zoom' : 'fit')
        zoom.title = label
        zoom.setAttribute('aria-label', label)
      }
      load4K(scale)
    },
    signal,
  )

  function showPhoto(row) {
    if (!rows.includes(row)) select('All')
    index = rows.indexOf(row)
    $('#photo h2 span').textContent = row.title
    $('#photo small').textContent = index + 1 + ' / ' + rows.length
    const img = (preview = new Image())
    img.alt = row.title
    img.draggable = false
    img.fetchPriority = 'high'
    img.onerror = () => {
      if (img === preview) report(new Error('Cannot display ' + row.title))
    }
    img.src = link(row.file)
    // Keep a cached wall thumbnail in view during the high-resolution request.
    const thumb = new Image()
    thumb.alt = ''
    thumb.src = new URL('thumb/' + row.id + '.webp', base).href
    frame.replaceChildren(thumb, img)
    gestures.reset()
  }

  function showFilm(row) {
    const player = (video = document.createElement('video'))
    $('#screen h2').textContent = row.title
    player.setAttribute('aria-label', row.title)
    player.controls = player.playsInline = true
    player.preload = 'metadata'
    if (row === launch) trailer(player)
    else {
      player.poster = link(photos.get(row.poster).file)
      player.src = link(row.file)
    }
    player.onerror = () => {
      if (video === player) report(new Error('Cannot play ' + row.title))
    }
    screen.append(player)
    player.play().catch((error) => {
      if (
        video === player &&
        !['NotAllowedError', 'AbortError', 'NotSupportedError'].includes(error.name)
      )
        report(error)
    })
  }
  function clearMedia() {
    if (video) {
      video.onerror = null
      video.pause()
      video.removeAttribute('src')
      video.load()
      video.remove()
      video = null
    }
    if (preview) {
      clearTimeout(hiTimer)
      preview.onerror = null
      preview.removeAttribute('src')
      hi?.removeAttribute('src')
      preview = hi = null
      frame.replaceChildren()
    }
  }
  function setView(next) {
    const [kind, id] = next.split('/')
    const isGallery = kind === 'gallery'
    const row = (isGallery ? photos : movies).get(id)
    const canonical = row ? next : kind
    if (active === canonical || signal.aborted) return
    const wasOpen = active && !browse.hidden
    if (wasOpen) savedScroll = wall.scrollTop
    clearMedia()
    section = kind
    active = canonical
    browse.hidden = !!row
    screen.hidden = !row || isGallery
    photo.hidden = !row || !isGallery
    if (row) {
      queueMicrotask(() => onTitle?.({ view: canonical, title: row.title }))
      if (isGallery) showPhoto(row)
      else showFilm(row)
      if (!root.activeElement || !root.activeElement.closest('section:not([hidden])'))
        $(isGallery ? '#photo h2' : '#screen h2').focus({ preventScroll: true })
    } else {
      if (drawn !== section) draw(section)
      wall.scrollTop = savedScroll
      const focus = lastFocus?.isConnected ? lastFocus : $('h1')
      focus.focus({ preventScroll: true })
    }
  }
  function navigate(next) {
    if (next === active) return
    setView(next)
    onView?.(active, { filter, top: savedScroll, item: lastFocus?.dataset.view })
  }
  root.addEventListener(
    'click',
    (event) => {
      const item = event.target.closest('button')
      if (!item) return
      if (item.dataset.view) {
        lastFocus = item
        navigate(item.dataset.view)
      } else if (item.dataset.filter) select(item.dataset.filter)
      else
        switch (item.dataset.action) {
          case 'grid':
            navigate(section)
            break
          case 'prev':
            step(-1)
            break
          case 'next':
            step(1)
            break
          case 'zoom':
            gestures.toggle()
            break
          case 'model':
            onOpen3D?.('model/' + rows[index].id)
            break
        }
    },
    { signal },
  )
  $('select').addEventListener('change', (event) => select(event.target.value), { signal })
  window.addEventListener(
    'keydown',
    (event) => {
      if (
        event.defaultPrevented ||
        event.metaKey ||
        event.ctrlKey ||
        event.altKey ||
        !wrapper.isConnected ||
        (!root.activeElement && document.activeElement !== document.body) ||
        root.activeElement?.tagName === 'SELECT'
      )
        return
      if (event.key === 'Escape') {
        if (video?.webkitDisplayingFullscreen || document.fullscreenElement) return
        if (!photo.hidden && gestures.zoomed()) gestures.reset()
        else if (!browse.hidden) onClose?.()
        else navigate(section)
      } else if (!photo.hidden) {
        switch (event.key) {
          case 'ArrowRight':
            step(1)
            break
          case 'ArrowLeft':
            step(-1)
            break
          case '+':
          case '=':
            gestures.zoom(1.5)
            break
          case '-':
            gestures.zoom(1 / 1.5)
            break
          case '0':
            gestures.reset()
            break
          default:
            return
        }
      } else return
      event.preventDefault()
    },
    { signal },
  )
  setView(view)
  return {
    setView,
    dispose() {
      controller.abort()
      observer.disconnect()
      clearMedia()
      wrapper.remove()
    },
  }
}
