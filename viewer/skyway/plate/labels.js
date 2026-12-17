import { clamp } from './camera.js'
const svg = 'http://www.w3.org/2000/svg'
const wide = [
  [3, 0.13, 0.3],
  [8, 0.285, 0.255],
  [11, 0.512, 0.225],
  [15, 0.645, 0.19],
  [37, 0.897, 0.24],
  [17, 0.245, 0.88],
  [33, 0.52, 0.954],
  [27, 0.758, 0.911],
]
const portrait = [
  [3, 0.69, 0.07],
  [8, 0.78, 0.197],
  [11, 0.79, 0.466],
  [28, 0.231, 0.932],
  [37, 0.77, 0.914],
]
const compact = [
  [3, 0.17, 0.13],
  [11, 0.51, 0.08],
  [37, 0.845, 0.154],
  [17, 0.265, 0.862],
  [32, 0.69, 0.923],
]
const rect = (x, y, w, h) => [x - w * 0.5, y - h * 0.5, x + w * 0.5, y + h * 0.5]
export const number = (n) => String(n).padStart(2, '0')
const intersects = ([a, b, c, d], [x, y, r, s]) => a < r + 6 && b < s + 11 && c > x - 6 && d > y - 11

export class Labels {
  constructor($, meta, go) {
    this.$ = $
    this.nodes = meta.markers.map((m, i) => {
      const tag = document.createElement('button')
      tag.setAttribute('aria-label', m.label)
      tag.dataset.landmark = String(i + 1)
      const num = document.createElement('span')
      num.textContent = number(i + 1)
      tag.append(num, document.createTextNode(m.label))
      tag.onclick = () => go(i)
      const line = document.createElementNS(svg, 'path')
      const dot = document.createElementNS(svg, 'circle')
      const group = document.createElementNS(svg, 'g')
      dot.setAttribute('r', 3.65)
      group.append(line, dot)
      $('leaders').append(group)
      $('tags').append(tag)
      return { m, i, tag, line, dot, group }
    })
  }
  measure() {
    this.$('tags').hidden = false
    for (const { tag } of this.nodes) {
      tag.hidden = false
      tag.classList.remove('compact')
    }
    for (const n of this.nodes) n.width = n.tag.offsetWidth
  }
  layout(cam, shown, selection, isOverview, moving) {
    const $ = this.$
    $('tags').hidden = !shown || moving
    $('leaders').style.display = shown && !moving ? '' : 'none'
    $('target').hidden = !selection || moving
    if (selection && !moving) {
      const p = cam.project(selection.x, selection.y)
      $('target').style.left = p.x + 'px'
      $('target').style.top = p.y + 'px'
    }
    if (!shown || moving) return
    const { w, h, top, bottom, mobile } = cam
    const blockers = [],
      seen = new Set(),
      dots = []
    const origin = $('stage').getBoundingClientRect()
    for (const id of ['step', 'controls', 'visibility', 'info']) {
      const element = $(id)
      if (element.hidden) continue
      const r = element.getBoundingClientRect()
      blockers.push([r.left - origin.x - 7, r.top - origin.y - 6, r.right - origin.x + 7, r.bottom - origin.y + 6])
    }
    if (selection) {
      const p = cam.project(selection.x, selection.y)
      dots.push(p)
      blockers.push(rect(p.x, p.y, 132, 104))
    }
    const show = (item, p, slots, tiny = false) => {
      const { i, tag, group, line, dot } = item
      const width = tiny ? 34 : item.width,
        height = tiny || mobile ? 34 : 36
      if (p.x < 0 || p.y < 0 || p.x > w || p.y > h || width > w - 24) return false
      for (const [u, v] of slots) {
        const x = clamp(u, width / 2 + 12, w - width / 2 - 12)
        const y = clamp(v, top + height / 2, bottom - height / 2)
        const box = rect(x, y, width, height)
        if (blockers.some((r) => intersects(box, r)) || Math.hypot(x - p.x, y - p.y) < 44) continue
        if (x - width / 2 - 12 < p.x && p.x < x + width / 2 + 12 && Math.abs(y - p.y) < 36) continue
        seen.add(i)
        blockers.push(box)
        dots.push(p)
        tag.hidden = false
        tag.classList.toggle('compact', tiny)
        tag.style.left = x + 'px'
        tag.style.top = y + 'px'
        group.style.display = ''
        const ex = clamp(p.x, box[0] + 17, box[2] - 17)
        const dx = ex - p.x,
          dy = y - p.y,
          delta = Math.min(Math.abs(dx), Math.abs(dy))
        const ax = p.x + Math.sign(dx) * delta,
          ay = p.y + Math.sign(dy) * delta
        line.setAttribute('d', 'M' + p.x + ' ' + p.y + 'L' + ax + ' ' + ay + 'L' + ex + ' ' + y)
        dot.setAttribute('cx', p.x)
        dot.setAttribute('cy', p.y)
        return true
      }
      return false
    }
    if (isOverview) {
      const places = cam.angle > 1 ? portrait : w < 890 || h < 580 ? compact : wide
      for (const [id, x, y] of places) {
        const n = this.nodes[id - 1],
          p = cam.project(n.m.x, n.m.y)
        const extent = cam.angle > 1 ? bottom - top : Math.min(bottom - top, w * 0.92)
        const slot = [x * w, cam.my + extent * (y - 0.5)]
        if (!show(n, p, [slot]) && w < 440) show(n, p, [slot], true)
      }
    } else {
      const nearby = this.nodes
        .filter((n) => n.i !== selection?.index)
        .map((n) => {
          const p = cam.project(n.m.x, n.m.y)
          return { n, p, r: Math.hypot(p.x - cam.mx, p.y - cam.my) }
        })
        .sort((a, b) => a.r - b.r)
      for (const { n, p } of nearby) {
        if (
          p.x < 10 ||
          p.x > w - 9 ||
          p.y < top ||
          p.y > bottom ||
          dots.some((q) => Math.hypot(q.x - p.x, q.y - p.y) < (mobile ? 62 : 88))
        )
          continue
        if (blockers.some((r) => intersects(rect(p.x, p.y, 8, 8), r))) continue
        const dx = p.x < cam.mx ? -1 : 1,
          dy = p.y < cam.my ? -1 : 1
        const slots = [
          [68 * dx, 85 * dy],
          [70 * dx, -93 * dy],
          [-72 * dx, 96 * dy],
          [-61 * dx, -88 * dy],
          [126 * dx, 24 * dy],
        ].map(([x, y]) => [p.x + x, p.y + y])
        if (!show(n, p, slots)) show(n, p, slots, true)
        if (seen.size >= (mobile ? 4 : 7)) break
      }
    }
    for (const { tag, group, i } of this.nodes)
      if (!seen.has(i)) {
        tag.hidden = true
        group.style.display = 'none'
      }
  }
}
