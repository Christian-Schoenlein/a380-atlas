import { unzlibSync } from 'fflate'

export async function readPlate(base) {
  const response = await fetch(new URL('plate.bin', base))
  if (!response.ok) throw Error('Cutaway index unavailable (' + response.status + ')')
  const packed = new Uint8Array(await response.arrayBuffer())
  return JSON.parse(new TextDecoder().decode(unzlibSync(packed)))
}

const clamp = (v, lo, hi) => Math.max(lo, Math.min(v, hi))

// An independent image pyramid and a lossless, full-resolution object pass.
// Every coordinate outside the camera transform is in original master pixels.
export class Tiles {
  constructor(base, meta, draw, fail) {
    this.base = new URL('../Atlas/Cutaway/', base)
    this.meta = meta
    this.draw = draw
    this.fail = fail
    this.abort = new AbortController()
    this.visible = new Set(meta.image)
    this.index = new Set(meta.pick)
    this.outline = new Path2D(meta.outline)
    this.images = new Map()
    this.maps = new Map()
    this.pending = new Map()
    this.shapes = new Map()
    this.tick = 0
    this.code = null
  }
  dispose() {
    this.abort.abort()
    for (const { im } of this.images.values()) {
      im.onload = im.onerror = null
      im.removeAttribute('src')
    }
    for (const im of this.shapes.values()) if (im) im.width = 1
    this.images.clear()
    this.maps.clear()
    this.pending.clear()
    this.shapes.clear()
  }
  async codes(key) {
    if (!this.index.has(key)) return null
    if (this.maps.has(key)) {
      const map = this.maps.get(key)
      this.maps.delete(key)
      this.maps.set(key, map)
      return map
    }
    if (this.pending.has(key)) return this.pending.get(key)
    const { signal } = this.abort
    const job = (async () => {
      try {
        const r = await fetch(new URL('H' + key + '.js', this.base), { signal })
        if (!r.ok) throw Error('Cutaway picking tile ' + key + ' unavailable')
        // The original files wrap base64 in a JS callback for file://.
        // Read only the payload. No script tags or window callbacks.
        const text = await r.text()
        const match = /^window\.a380Pick\("(\d+_\d+)","([A-Za-z0-9+/=]+)"\)\s*$/.exec(text)
        if (!match || match[1] !== key) throw Error('Incorrect picking tile ' + key)
        const raw = atob(match[2])
        const bytes = new Uint8Array(raw.length)
        for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i)
        const pixels = unzlibSync(bytes)
        const ids = new Uint16Array(pixels.buffer, pixels.byteOffset, pixels.byteLength / 2)
        if (ids.length !== this.meta.unit ** 2) throw Error('Incorrect picking dimensions')
        this.maps.set(key, ids)
        while (this.maps.size > 10) this.maps.delete(this.maps.keys().next().value)
        return ids
      } catch (e) {
        if (!signal.aborted) this.fail(e)
        return null
      } finally {
        this.pending.delete(key)
      }
    })()
    this.pending.set(key, job)
    return job
  }
  async hit(x, y) {
    const { unit, width, height } = this.meta
    if (!(x >= 0 && y >= 0 && x < width && y < height)) return 0
    const key = Math.floor(x / unit) + '_' + Math.floor(y / unit)
    const map = await this.codes(key)
    return map?.[(Math.floor(y) % unit) * unit + (Math.floor(x) % unit)] || 0
  }
  getImage(key, allow) {
    let entry = this.images.get(key)
    if (!entry && allow) {
      const im = new Image()
      im.decoding = 'async'
      entry = { im, ready: false, failed: false }
      im.onload = () => {
        entry.ready = true
        this.draw()
      }
      im.onerror = () => {
        entry.failed = true
        this.fail(Error('Cutaway image ' + key + ' unavailable'))
        this.draw()
      }
      this.images.set(key, entry)
      im.src = new URL(key + '.jpg', this.base)
    }
    if (entry) entry.seen = this.tick
    return entry
  }
  level(scale) {
    return clamp(Math.floor(Math.log2(1 / scale) + 0.24), this.meta.finest, 4)
  }
  prefetch(camera, ratio) {
    const level = this.level(camera.scale * ratio)
    const { left, right, top, bottom } = camera.bounds()
    const size = this.meta.unit * 2 ** level
    for (let i = Math.floor(left / size); i <= right / size; i++) {
      for (let j = Math.floor(top / size); j <= bottom / size; j++) {
        const key = level + '_' + i + '_' + j
        if (this.visible.has(key)) this.getImage(key, true).until = performance.now() + 900
      }
    }
  }
  paint(ctx, camera, ratio, moving, selected) {
    const { unit, pad, width, height } = this.meta
    const { x, y, angle, scale, mx, my } = camera
    const s = ratio * scale
    const a = s * Math.cos(angle),
      b = s * Math.sin(angle)
    const max = this.level(s)
    const { left, right, top, bottom } = camera.bounds()
    this.tick++
    ctx.save()
    ctx.setTransform(a, b, -b, a, mx * ratio - a * x + b * y, my * ratio - b * x - a * y)
    ctx.clip(this.outline, 'evenodd')
    ctx.imageSmoothingEnabled = true
    ctx.imageSmoothingQuality = moving ? 'medium' : 'high'
    let ready = true
    // Cover the viewport with the coarse poster while moving. Never request
    // the fine tiles crossed during an animated flight to a new landmark.
    for (let level = 4; level >= max; level--) {
      const step = 2 ** level,
        size = step * unit
      const target = level === max
      for (
        let i = Math.max(0, Math.floor(left / size));
        i <= Math.min(right / size, Math.ceil(width / size) - 1);
        i++
      ) {
        for (
          let j = Math.max(0, Math.floor(top / size));
          j <= Math.min(bottom / size, Math.ceil(height / size) - 1);
          j++
        ) {
          const key = level + '_' + i + '_' + j
          if (!this.visible.has(key)) continue
          const tile = this.getImage(key, level === 4 || (target && !moving))
          if (!tile?.ready) {
            if (target) ready = false
            continue
          }
          const { im } = tile
          // Render the baked four-pixel overlap. This also covers subpixel
          // gaps on a rotated camera without changing picking coordinates.
          ctx.drawImage(
            im,
            (i * unit - (i ? pad : 0)) * step,
            (j * unit - (j ? pad : 0)) * step,
            im.width * step,
            im.height * step,
          )
        }
      }
    }
    const sampling = s < 0.25 ? 4 : s < 0.5 ? 2 : 1
    if (this.code !== selected || this.sampling !== sampling) {
      this.sampling = sampling
      for (const c of this.shapes.values()) if (c) c.width = 1
      this.shapes.clear()
      this.code = selected
    }
    if (selected && !moving) {
      // Keep only visible tint patches, sampled at the current display resolution.
      const patches = this.meta.parts[selected][6]
        .map((key) => {
          const [x, y] = key.split('_').map((k) => Number(k) * unit)
          return { key, x, y }
        })
        .filter((p) => p.x + unit >= left && p.x <= right && p.y + unit >= top && p.y <= bottom)
      for (const [key, c] of this.shapes)
        if (!patches.some((p) => p.key === key)) {
          if (c) c.width = 1
          this.shapes.delete(key)
        }
      for (const { key, x, y } of patches) {
        if (!this.shapes.has(key)) this.tint(key, selected)
        const patch = this.shapes.get(key)
        if (patch) ctx.drawImage(patch, x, y, unit, unit)
        else ready = false
      }
    }
    ctx.restore()
    if (this.images.size > 32) {
      for (const [key, entry] of this.images) {
        if (entry.seen < this.tick - 1 && !(entry.until > performance.now()) && !key.startsWith('4_')) {
          entry.im.onload = entry.im.onerror = null
          entry.im.removeAttribute('src')
          this.images.delete(key)
        }
      }
    }
    return { level: max, ready: ready && !moving }
  }
  async tint(key, code) {
    this.shapes.set(key, null)
    const ids = await this.codes(key)
    if (!ids || this.abort.signal.aborted || code !== this.code || !this.shapes.has(key)) return
    const c = document.createElement('canvas')
    const step = this.sampling,
      unit = this.meta.unit
    c.width = c.height = unit / step
    const ctx = c.getContext('2d')
    const patch = ctx.createImageData(c.width, c.height)
    const pixels = new Uint32Array(patch.data.buffer)
    for (let i = 0; i < ids.length; i++) {
      if (ids[i] !== code) continue
      const dest = step === 1 ? i : Math.floor(i / (unit * step)) * c.width + Math.floor((i % unit) / step)
      pixels[dest] = 0x70ffbd60
    }
    ctx.putImageData(patch, 0, 0)
    this.shapes.set(key, c)
    this.draw()
  }
}
