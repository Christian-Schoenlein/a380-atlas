import {de, lang} from '../lang/core.js'
import {trailer} from './trailer.js'

const $ = selector => document.querySelector(selector)
const phrase = (en, german) => de ? german : en
const reduced = matchMedia('(prefers-reduced-motion:reduce)')
const viewLink = view => './?lang=' + lang + (view === 'home' ? '' : '#' + view)

if (de) {
  document.title = 'So entstand der A380 · A380 Atlas'
  $('meta[property="og:title"]').content = document.title
  $('meta[name="description"]').content = 'Der Trailer in 45 Sekunden. Erfahre, wie aus öffentlichen Zeichnungen mit Hilfe von KI ein begehbarer Airbus A380 mit 509 Sitzen entstand.'
  $('meta[property="og:description"]').content = 'Vom Flugzeug bis zu Sitz 71A. Sieh dir den Film an, entdecke die Querschnitte und vergleiche die Beleuchtung.'
}
for (const node of document.querySelectorAll('[data-label]')) {
  node.setAttribute('aria-label', phrase(...node.dataset.label.split('|')))
}
for (const a of document.querySelectorAll('[data-view]')) a.href = viewLink(a.dataset.view)
for (const button of document.querySelectorAll('.languages button')) {
  button.setAttribute('aria-pressed', String(lang === button.lang))
  button.onclick = () => {
    if (lang === button.lang) return
    const url = new URL(location.href)
    url.searchParams.set('lang', button.lang)
    try { localStorage.setItem('a380.language', button.lang) } catch {}
    location.replace(url)
  }
}

function choose(id, onChange) {
  const buttons = document.querySelectorAll('#' + id + ' button')
  for (const button of buttons) button.onclick = () => {
    if (button.getAttribute('aria-pressed') === 'true') return
    for (const sibling of buttons) sibling.setAttribute('aria-pressed', String(sibling === button))
    onChange(button.value)
  }
}

// The film has an address of its own. Opening a shared link, closing with
// Escape and pressing Back after a click all return to the same article.
const dialog = $('#film'), player = $('.player'), video = $('video'), watch = $('#watch')
const start = $('.start'), finished = $('.finished')
let screening = 0
function resetPlayer() {
  start.hidden = finished.hidden = true
  video.controls = true
}
function play() {
  const ticket = ++screening
  resetPlayer()
  video.play().catch(error => {
    // A shared link has no user gesture. Offer a single clear play button
    // without auto-muting the score or restarting a closed player.
    if (ticket !== screening || !dialog.open || error.name !== 'NotAllowedError') return
    video.controls = false
    start.hidden = false
    start.focus({preventScroll:true})
  })
}
start.onclick = $('.again').onclick = () => {
  if (video.ended) video.currentTime = 0
  play()
  video.focus({preventScroll:true})
}
video.onplay = resetPlayer
video.onended = () => {
  if (!dialog.open) return
  finished.hidden = false
  video.controls = false
  finished.querySelector('a').focus({preventScroll:true})
}
function showFilm() {
  if (dialog.open) return
  player.removeAttribute('data-error')
  video.onerror = () => {
    resetPlayer()
    player.setAttribute('data-error', '')
  }
  player.classList.toggle('vertical', trailer(video))
  $('.fallback').href = video.src
  dialog.showModal()
  $('.close').focus({preventScroll:true})
  play()
}
function hideFilm() {
  if (!dialog.open) return
  screening++
  video.onerror = null
  video.pause()
  resetPlayer()
  video.removeAttribute('src')
  video.replaceChildren()
  video.load()
  dialog.close()
  watch.focus({preventScroll:true})
}
function dismiss() {
  if (history.state?.film) history.back()
  else {
    history.replaceState(null, '', location.pathname + location.search)
    hideFilm()
  }
}
watch.addEventListener('click', event => {
  if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || !dialog.showModal) return
  event.preventDefault()
  history.pushState({film:true}, '', '#trailer')
  showFilm()
})
$('.close').onclick = dismiss
dialog.oncancel = event => { event.preventDefault(); dismiss() }
dialog.addEventListener('click', event => {
  if (event.target === dialog || event.target === player) dismiss()
})
const sync = () => location.hash === '#trailer' ? showFilm() : hideFilm()
addEventListener('hashchange', sync)
addEventListener('pagehide', () => video.pause())
sync()

const split = $('#lighting-view'), wipe = $('#wipe')
const cameras = {cabin:'01-42', cockpit:'25-15', engine:'48-07', flight:'25-21'}
let request = 0
function compare() {
  split.style.setProperty('--left', wipe.value + '%')
  const before = wipe.valueAsNumber, after = 100 - before
  wipe.setAttribute('aria-valuetext', phrase(before + '% before, ' + after + '% after', before + ' % vorher, ' + after + ' % nachher'))
  const labels = split.querySelector('figcaption').children
  labels[0].hidden = before < 20
  labels[1].hidden = after < 20
}
wipe.oninput = compare
compare()
choose('scene', async name => {
  const ticket = ++request
  split.setAttribute('aria-busy','true')
  const pair = ['baked','early'].map(kind => {
    const im = new Image(1280,1000)
    im.alt = ''
    im.className = kind
    im.src = 'story/' + name + '-' + kind + '.webp'
    return im
  })
  // Keep the previous matching pair in view until both plates have decoded.
  try {
    await Promise.all(pair.map(im => im.decode()))
    if (ticket !== request) return
    const old = split.querySelectorAll('img')
    pair.forEach((im, i) => old[i].replaceWith(im))
    const link = $('#in-3d')
    link.dataset.view = 'model/' + cameras[name]
    link.href = viewLink(link.dataset.view)
  } catch {
    if (ticket === request) {
      for (const button of document.querySelectorAll('#scene button'))
        button.setAttribute('aria-pressed', String($('#in-3d').dataset.view === 'model/' + cameras[button.value]))
    }
  } finally {
    if (ticket === request) split.removeAttribute('aria-busy')
  }
})
choose('rack', value => {
  const recessed = value === 'late'
  $('#turn').toggleAttribute('data-recessed', recessed)
  $('#turn output').textContent = (recessed ? 66.7 : 35.8).toLocaleString(lang) + ' cm'
})
choose('numbers', value => {
  $('#time').hidden = value !== 'time'
  $('#tokens').hidden = value !== 'tokens'
})

const art = $('.scan-art'), control = $('#focus'), pin = $('.locator')
let display, motion, drag
const current = () => control.valueAsNumber / 1000
function draw() {
  const progress = current()
  control.style.setProperty('--focus', progress * 100 + '%')
  control.setAttribute('aria-valuetext', progress === 0 ? phrase('Whole aircraft','Ganzes Flugzeug')
    : progress === 1 ? '71A' : phrase('Towards 71A, ','Richtung 71A, ') + Math.round(progress * 100) + '%')
  if (display) display(progress)
  else {
    const image = progress > .6 ? 'station' : 'xray'
    if (!$('.xray').src.endsWith('/' + image + '.webp')) $('.xray').src = 'story/' + image + '.webp'
    art.classList.toggle('section', progress > .6)
    pin.hidden = progress <= .6
  }
}
control.oninput = () => { cancelAnimationFrame(motion); draw() }
for (const endpoint of document.querySelectorAll('.rail button')) {
  endpoint.onclick = () => {
    cancelAnimationFrame(motion)
    const start = performance.now(), from = current(), to = Number(endpoint.value) / 1000
    const duration = reduced.matches || !display ? 0 : Math.abs(to - from) * 1950
    function move(now) {
      const t = duration ? Math.min(1, (now - start) / duration) : 1
      control.value = Math.round(1000 * (from + (to - from) * t * t * (3 - 2*t)))
      draw()
      if (t < 1) motion = requestAnimationFrame(move)
    }
    move(start)
  }
}
art.onpointerdown = event => {
  if (event.button !== 0 || !event.isPrimary) return
  cancelAnimationFrame(motion)
  art.setPointerCapture(event.pointerId)
  drag = {value:current(), x:event.clientX, id:event.pointerId}
}
art.onpointermove = event => {
  if (!drag || drag.id !== event.pointerId) return
  control.value = Math.round(1000 * (drag.value + (event.clientX - drag.x) / (.63 * art.clientWidth)))
  draw()
}
art.onlostpointercapture = () => { drag = null }
function fallback() {
  display = null
  art.removeAttribute('data-loaded')
  pin.hidden = true
  draw()
}
draw()
const observer = new IntersectionObserver(async items => {
  if (!items.some(item => item.isIntersecting)) return
  observer.disconnect()
  try {
    const {makeScan} = await import('./scan.js')
    display = await makeScan(art.querySelector('canvas'), pin, fallback)
    art.setAttribute('data-loaded','')
    art.classList.remove('section')
    draw()
    new ResizeObserver(draw).observe(art)
  } catch { fallback() }
}, {rootMargin:'350px'})
observer.observe(art)
