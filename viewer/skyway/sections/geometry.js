import { unzlibSync } from 'fflate'

// The photograph looks into a 2.30 m slab. In the main deck, a section
// plane often cuts the cushion while the seat back is entirely behind it.
// Only decode visible seat outlines for this one station. Keep them out of
// the list of cut lines, measurements and CAD export.
function seatShapes([ppm, stations], mm) {
  const seats = new Map()
  for (const [id, ...loops] of stations[mm] || []) {
    const shape = { path: new Path2D(), x0: Infinity, y0: Infinity, x1: -Infinity, y1: -Infinity }
    for (const points of loops) {
      let u = 0, v = 0
      for (let k = 0; k < points.length; k += 2) {
        u += points[k]
        v += points[k + 1]
        const x = (u + 0.5) / ppm - 3.5, y = 10.5 - (v + 0.5) / ppm
        shape.x0 = Math.min(shape.x0, x)
        shape.x1 = Math.max(shape.x1, x)
        shape.y0 = Math.min(shape.y0, y)
        shape.y1 = Math.max(shape.y1, y)
        if (k) shape.path.lineTo(x, y)
        else shape.path.moveTo(x, y)
      }
      shape.path.closePath()
    }
    seats.set(id, shape)
  }
  return seats
}

export function decodeSection(s, packed, { parts, groups, units_per_m, silhouettes }, palettes) {
  const metres = 1 / units_per_m
  const dense = unzlibSync(packed)
  const bytes = new Uint8Array(dense.length),
    n = s.segments
  if (bytes.length !== 20 * n) throw new Error('Invalid section length')
  for (let j = 0; j < 20; j++) {
    const offset = j * n
    for (let i = 0; i < n; ++i) bytes[i * 20 + j] = dense[offset + i]
  }
  const raw = new Int32Array(bytes.buffer)
  for (let i = 5; i < raw.length; i++) raw[i] += raw[i - 5]
  const sections = new Map(),
    byGroup = new Map(),
    total = [Infinity, Infinity, -Infinity, -Infinity]
  let last = null
  for (let k = 0; k < raw.length; k += 5) {
    const id = raw[k],
      a = raw[k + 1] * metres,
      b = raw[k + 2] * metres,
      c = raw[k + 3] * metres,
      d = raw[k + 4] * metres
    if (!last || last.id !== id) {
      const group = parts[id][1]
      last = {
        id,
        path: new Path2D(),
        x0: 1e4,
        y0: 1e4,
        x1: -1e4,
        y1: -1e4,
        first: k,
        end: k,
        color: palettes[groups[group][1]],
      }
      sections.set(id, last)
      if (!byGroup.has(group)) byGroup.set(group, [])
      byGroup.get(group).push(id)
    }
    last.path.moveTo(a, b)
    last.path.lineTo(c, d)
    last.x0 = Math.min(last.x0, a, c)
    last.y0 = Math.min(last.y0, b, d)
    last.x1 = Math.max(last.x1, a, c)
    last.y1 = Math.max(last.y1, b, d)
    last.end = k + 5
  }
  for (const q of sections.values()) {
    total[0] = Math.min(total[0], q.x0)
    total[1] = Math.min(total[1], q.y0)
    total[2] = Math.max(total[2], q.x1)
    total[3] = Math.max(total[3], q.y1)
  }
  if (s.objects !== sections.size) throw new Error('Wrong part count')
  const seats = silhouettes ? seatShapes(silhouettes, s.mm) : new Map()
  const record = { mm: s.mm, sections, byGroup, total, raw, seats, tiles: s.tiles.map((t) => ({ t, im: null })) }
  return record
}
