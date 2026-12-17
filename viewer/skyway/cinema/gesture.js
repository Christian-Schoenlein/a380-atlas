// Coordinates in CSS pixels from the image centre, independent of resolution.
export function imageGesture(canvas, frame, step, changed, signal) {
  let scale = 1,
    x = 0,
    y = 0
  let width, height, start, previous, tap
  const pointers = new Map()
  const clamp = (n, extent) => Math.min(extent, Math.max(-extent, n))
  const resize = () => {
    width = canvas.clientWidth
    height = canvas.clientHeight
    apply(scale, x, y)
  }
  function apply(next, dx, dy) {
    const fit = Math.min(width / 40, height / 23)
    scale = next
    x = clamp(dx, Math.max(0, (fit * 40 * scale - width) / 2))
    y = clamp(dy, Math.max(0, (fit * 23 * scale - height) / 2))
    frame.style.transform = `translate3d(${x}px,${y}px,0) scale(${scale})`
    canvas.classList.toggle('zoomed', scale > 1)
    changed(scale)
  }
  function zoom(ratio, u = 0, v = 0, dx = 0, dy = 0) {
    const next = Math.min(8, Math.max(1, scale * ratio))
    apply(next, u + ((x - u) * next) / scale + dx, v + ((y - v) * next) / scale + dy)
  }
  function reset() {
    pointers.clear()
    tap = null
    scale = 1
    resize()
  }
  function toggle(u, v) {
    if (scale > 1) reset()
    else zoom(Math.min(5, Math.max(2.2, height / ((width * 23) / 40))), u, v)
  }
  function position(event) {
    const rect = canvas.getBoundingClientRect()
    return { u: event.clientX - rect.left - width / 2, v: event.clientY - rect.top - height / 2 }
  }
  function measure() {
    const [a, b] = pointers.values()
    return b
      ? { u: (a.u + b.u) / 2, v: (a.v + b.v) / 2, span: Math.max(1, Math.hypot(a.u - b.u, a.v - b.v)) }
      : a
  }
  const listen = (type, handler) => canvas.addEventListener(type, handler, { signal, passive: false })
  listen('pointerdown', (event) => {
    if (event.button !== 0 || pointers.size === 2) return
    canvas.setPointerCapture(event.pointerId)
    pointers.set(event.pointerId, position(event))
    previous = measure()
    start = pointers.size === 1 ? { ...previous, t: event.timeStamp } : null
    if (!start) tap = null
  })
  listen('pointermove', (event) => {
    if (!pointers.has(event.pointerId)) return
    pointers.set(event.pointerId, position(event))
    const now = measure()
    if (now.span || scale > 1)
      zoom(
        now.span ? now.span / previous.span : 1,
        previous.u,
        previous.v,
        now.u - previous.u,
        now.v - previous.v,
      )
    previous = now
  })
  function end(event) {
    if (!pointers.delete(event.pointerId)) return
    if (pointers.size) previous = measure()
    if (!start || event.type !== 'pointerup') return
    const { u, v } = position(event)
    const dx = u - start.u,
      dy = v - start.v,
      t = event.timeStamp
    if (scale === 1 && Math.abs(dx) > Math.max(36, Math.abs(dy) * 1.3)) step(dx < 0 ? 1 : -1)
    else if (Math.hypot(dx, dy) < 10 && t - start.t < 350) {
      if (tap && t - tap.t < 340 && Math.hypot(tap.u - u, tap.v - v) < 35) {
        toggle(u, v)
        tap = null
      } else tap = { u, v, t }
    }
  }
  for (const type of ['pointerup', 'pointercancel', 'lostpointercapture']) listen(type, end)
  listen('wheel', (event) => {
    event.preventDefault()
    const { u, v } = position(event)
    zoom(Math.exp(-event.deltaY * (event.ctrlKey ? 0.012 : 0.0025)), u, v)
  })
  const observer = new ResizeObserver(resize)
  observer.observe(canvas)
  signal.addEventListener('abort', () => observer.disconnect())
  return { reset, zoom, toggle, zoomed: () => scale > 1 }
}
