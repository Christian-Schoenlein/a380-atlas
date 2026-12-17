export const clamp = (n, lo, hi) => Math.max(lo, Math.min(n, hi))
const turn = (80 * Math.PI) / 180
const mix = (a, b, t) => a + (b - a) * t
export class Camera {
  constructor(meta, draw) {
    this.meta = meta
    this.draw = draw
    this.x = meta.width / 2
    this.y = meta.height / 2
    this.angle = 0
    this.scale = 1
    this.mx = 0
    this.my = 0
    this.reduced = matchMedia('(prefers-reduced-motion: reduce)')
  }
  resize(w, h, top, bottom) {
    this.w = w
    this.h = h
    this.top = top
    this.bottom = bottom
    this.mobile = w <= 700
    this.portrait = w * 1.18 < h && h > 550
    this.normal = this.portrait ? turn : 0
    const frame = this.frame(this.normal)
    this.base = frame.scale
    this.detail = Math.min(w / 20000, h / 17400)
  }
  frame(angle) {
    const { w, h, top, bottom } = this
    const a = Math.cos(angle),
      b = Math.sin(angle)
    const points = this.meta.hull.map(([x, y]) => [a * x - b * y, b * x + a * y])
    const [l, r, t, f] = [
      Math.min(...points.map((p) => p[0])),
      Math.max(...points.map((p) => p[0])),
      Math.min(...points.map((p) => p[1])),
      Math.max(...points.map((p) => p[1])),
    ]
    const ux = (l + r) / 2,
      uy = (t + f) / 2
    const width = w * (this.mobile ? 0.925 : 0.915)
    const height = (bottom - top) * (h < 550 ? 0.91 : this.portrait ? 0.91 : 0.88)
    return {
      x: a * ux + b * uy,
      y: -b * ux + a * uy,
      angle,
      scale: Math.min(width / (r - l), height / (f - t)),
      mx: w / 2,
      my: (top + bottom) / 2,
    }
  }
  snap(to) {
    this.glide = null
    Object.assign(this, to)
    this.draw()
  }
  move(to, ease = true) {
    if (!ease || this.reduced.matches) {
      this.snap(to)
      return
    }
    const { x, y, angle, scale, mx, my } = this
    this.prefetch(to)
    const hop = Math.hypot(x - to.x, y - to.y) * Math.min(scale, to.scale)
    const through = Math.min(
      scale,
      to.scale,
      Math.max(this.base, this.w / (1.55 * Math.max(1, Math.hypot(x - to.x, y - to.y)))),
    )
    this.glide = {
      from: { x, y, angle, scale, mx, my },
      to,
      through,
      start: performance.now(),
      ms: clamp(340 + hop * 0.35 + Math.abs(to.angle - angle) * 140, 320, 750),
    }
    this.draw()
  }
  advance(time) {
    const g = this.glide
    if (!g) return
    const p = clamp((time - g.start) / g.ms, 0, 1)
    const u = p * p * (3 - 2 * p),
      v = 1 - u
    for (const k of ['x', 'y', 'mx', 'my', 'angle']) this[k] = mix(g.from[k], g.to[k], u)
    this.scale = Math.exp(
      v * v * Math.log(g.from.scale) + 2 * u * v * Math.log(g.through) + u * u * Math.log(g.to.scale),
    )
    if (p < 1) this.draw()
    else this.glide = null
  }
  get zoom() {
    return this.scale / this.base
  }
  project(x, y) {
    const a = Math.cos(this.angle) * this.scale,
      b = Math.sin(this.angle) * this.scale
    return { x: this.mx + a * (x - this.x) - b * (y - this.y), y: this.my + b * (x - this.x) + a * (y - this.y) }
  }
  pos(x, y) {
    const a = Math.cos(this.angle) / this.scale,
      b = Math.sin(this.angle) / this.scale
    return { x: this.x + a * (x - this.mx) + b * (y - this.my), y: this.y - b * (x - this.mx) + a * (y - this.my) }
  }
  bounds() {
    const p = [this.pos(0, 0), this.pos(this.w, 0), this.pos(this.w, this.h), this.pos(0, this.h)]
    return {
      left: Math.min(...p.map((v) => v.x)),
      top: Math.min(...p.map((v) => v.y)),
      right: Math.max(...p.map((v) => v.x)),
      bottom: Math.max(...p.map((v) => v.y)),
    }
  }
  adjust(from, to, factor = 1) {
    this.glide = null
    const before = this.pos(from.x, from.y)
    const home = this.frame(this.angle)
    this.scale = clamp(this.scale * factor, home.scale, 2.8)
    const after = this.pos(to.x, to.y)
    this.x += before.x - after.x
    this.y += before.y - after.y
    const [x, y, w, h] = this.meta.bounds
    const p = clamp((this.scale / home.scale - 1) * 1.8, 0, 1)
    this.x = mix(home.x, clamp(this.x, x, x + w), p)
    this.y = mix(home.y, clamp(this.y, y, y + h), p)
    this.draw()
  }
}
