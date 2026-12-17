import { de, t } from '../lang/core.js'
import { decimalLabel, panelText } from '../lang/panels.js'

const locale = de ? 'de-DE' : 'en-GB'

// Export the same unrounded integer coordinates used by the section renderer.
// Port is to the right in the front elevation. On the drawing U = -Y and V = Z.
export function saveSection({ current, row, index, active, book, $, setButton, options }) {
  const dlg = $('saveCut')
  const { parts, groups, cad, units_per_m } = book.scan
  const number = String(index).padStart(3, '0')
  const section = decimalLabel((row.mm / 1000).toFixed(3)) + ' m'
  const whole = [...current.sections.values()]
  const chosen = current.sections.get(active)
  const unit = units_per_m / 1000
  const { raw } = current
  let cut = null
  const esc = (s) =>
    s.replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&apos;' })[c])
  const short = (s) =>
    s
      .normalize('NFKD')
      .replace(/[\u0300-\u036f]/g, '')
      .replace(/[^a-zA-Z0-9._+()/-]+/g, ' ')
      .trim()
      .slice(0, 182)
  const decimal = (x) => String(Number(x.toFixed(7)))
  const colors = ['#123751', '#316283', '#a15e21', '#137671', '#22598d', '#99432f', '#5b5485', '#346351']
  function chooseScope(scope) {
    const isolate = scope === 'part' && chosen
    const items = isolate ? [chosen] : whole
    const name = isolate ? t(parts[chosen.id][0]).trim() : panelText('Complete cross section')
    const lox = Math.round(1000 * Math.min(...items.map((q) => q.x0)) * unit) / unit
    const hix = Math.round(1000 * Math.max(...items.map((q) => q.x1)) * unit) / unit
    const loy = Math.round(1000 * Math.min(...items.map((q) => q.y0)) * unit) / unit
    const hiy = Math.round(1000 * Math.max(...items.map((q) => q.y1)) * unit) / unit
    const cx = (lox + hix) / 2,
      cy = (loy + hiy) / 2
    const w = Math.max(0.1, hix - lox),
      h = Math.max(0.1, hiy - loy)
    const scale = [0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 25, 40, 50, 75, 100, 125, 150, 200, 250, 300, 400, 500].find(
      (s) => w <= 374 * s && h <= 211 * s,
    )
    const ratio = scale < 1 ? decimal(1 / scale) + ':1' : '1:' + scale
    const n = items.reduce((sum, q) => sum + (q.end - q.first) / 5, 0)
    const key = 'A380-station-' + String(row.mm).padStart(5, '0') + 'mm' + (isolate ? '-part-' + active : '')
    const zoom = Math.max(h * 1.14, w * 1.08)
    cut = { items, isolate, name, n, scale, ratio, lox, hix, loy, hiy, cx, cy, w, h, zoom, key }
    setButton('scope', scope)
    $('paper').textContent = (de ? 'A3-Druck in ' : 'A3 print at ') + ratio
    $('saveMeta').textContent = name + ' · ' + n.toLocaleString(locale) +
      (de ? (n === 1 ? ' Linie' : ' Linien') : (n === 1 ? ' line' : ' lines'))
  }
  function dxf() {
    const data = cut
    let seed = 0x1000
    let result = [
      cad.prefix.replace(/__([a-z]+)__/g, (_, k) =>
        k === 'seed' ? (seed + data.n + 8).toString(16).toUpperCase() : decimal(data[k]),
      ),
    ]
    for (const q of data.items) {
      const [label, g] = parts[q.id]
      const decl = '\n330\n' + cad.owner + '\n100\nAcDbEntity\n  8\n' + cad.layers[g] + '\n100\nAcDbLine\n 10\n'
      const meta =
        '\n 31\n0\n1001\nA380_ATLAS\n1071\n' + q.id + '\n1071\n' + row.mm + '\n1000\n' + short(label) + '\n'
      let lines = ''
      for (let i = q.first; i < q.end; i += 5) {
        lines +=
          '  0\nLINE\n  5\n' +
          (seed++).toString(16).toUpperCase() +
          decl +
          raw[i + 1] / unit +
          '\n 20\n' +
          raw[i + 2] / unit +
          '\n 30\n0\n 11\n' +
          raw[i + 3] / unit +
          '\n 21\n' +
          raw[i + 4] / unit +
          meta
      }
      result.push(lines)
    }
    result.push(cad.suffix)
    return result.join('').replace(/\n/g, '\r\n')
  }
  function lattice(cx, cy, scale) {
    // Axis values are in aircraft coordinates. Keep the point spacing legible
    // across the range from a single hinge to the whole frame.
    const unit = 10 ** Math.floor(Math.log10(scale * 23))
    const step = unit * [1, 2, 2.5, 5, 10].find((a) => a * unit >= 23 * scale)
    const metric = (q) => decimalLabel(decimal(q / 1000)).replace('-', '−')
    const grid = ['<g font-size="2.66" font-family="Helvetica,Arial,sans-serif" fill="#62798f">']
    for (let i = Math.ceil((cx - 179 * scale) / step); i * step <= cx + 179 * scale; i++) {
      const x = decimal(210 + (i * step - cx) / scale)
      grid.push(
        '<path d="M' +
          x +
          ' 39V249" stroke="' +
          (i ? '#d8e1e9' : '#7593ac') +
          '" stroke-dasharray="' +
          (i ? '.42 1.15' : '3 1 .5 1') +
          '" stroke-width=".15"/>',
        '<text x="' + x + '" y="256" text-anchor="middle">' + metric(i * step) + '</text>',
      )
    }
    for (let i = Math.ceil((cy - 100 * scale) / step); i * step <= cy + 100 * scale; i++) {
      const y = decimal(148 - (i * step - cy) / scale)
      grid.push(
        '<path d="M29 ' +
          y +
          'H400" stroke="' +
          (i ? '#d8e1e9' : '#7593ac') +
          '" stroke-dasharray="' +
          (i ? '.42 1.15' : '3 1 .5 1') +
          '" stroke-width=".15"/>',
        '<text x="26" y="' + decimal(Number(y) + 1) + '" text-anchor="end">' + metric(i * step) + '</text>',
      )
    }
    grid.push('<text x="404" y="256" text-anchor="end">m</text><text x="26" y="40" text-anchor="end">m</text></g>')
    return grid.join('\n')
  }
  function drawing() {
    const { items, name, n, scale, ratio, cx, cy } = cut
    const k = scale * unit
    const article = (name.length > 80 ? name.slice(0, 78) + '…' : name).replace(/\s+/g, ' ')
    const code = row.frame ? (de ? '   /   Spant ' : '   /   Frame ') + row.frame : ''
    const page = [
      '<?xml version="1.0" encoding="UTF-8"?>',
      '<svg xmlns="http://www.w3.org/2000/svg" width="420mm" height="297mm" viewBox="0 0 420 297">',
      '<title>A380-841 / ' + (de ? 'Schnitt ' : 'Section ') + number + ' / ' + esc(name) + '</title>',
      de
        ? '<desc>Maßstab ' + ratio + ' auf A3. Jeder beschriftete Pfad ist ein Schnitt durch das ursprüngliche 3D-Netz. Der Ursprung liegt auf der Mittellinie der Startbahn. Die horizontale Achse ist nach Backbord positiv.</desc>'
        : '<desc>Scale ' + ratio + ' on A3. Each labelled path is a cut through an original mesh. Origin on runway at the centreline. Port is positive horizontal.</desc>',
      '<rect width="420" height="297" fill="#ffffff"/>',
      '<g font-family="Helvetica,Arial,sans-serif" fill="#163751">',
      '<g font-size="3.1" letter-spacing=".45" font-weight="bold"><text x="16" y="16">A380 Atlas</text><text x="404" y="16" text-anchor="end">D-AIMK   /   ' +
        number +
        (de ? '   VON   ' : '   OF   ') + book.scan.stations.length + '</text></g>',
      '<text x="16" y="27.5" font-weight="bold" font-size="6.1">' + esc(article) + '</text>',
      '<text x="404" y="27.5" text-anchor="end" font-size="4.3">' + section + (de ? ' ab Flugzeugnase' : ' from nose') + code + '</text>',
      '<path d="M16 33H404M16 263H404" fill="none" stroke="#90a5b7" stroke-width=".25"/>',
      lattice(cx, cy, scale),
      '<g id="aircraft" fill="none" stroke-width="' +
        decimal((n < 1500 ? 0.285 : n < 6000 ? 0.21 : 0.172) * k) +
        '" stroke-linecap="round" transform="translate(' +
        decimal(210 - cx / scale) +
        ' ' +
        decimal(148 + cy / scale) +
        ') scale(' +
        1 / k +
        ' ' +
        -1 / k +
        ')">',
    ]
    let group = -1
    for (const q of items) {
      const [label, g] = parts[q.id]
      if (group !== g) {
        if (group !== -1) page.push('</g>')
        group = g
        page.push(
          '<g id="group-' +
            cad.layers[g] +
            '" stroke="' +
            colors[groups[g][1]] +
            '"><title>' +
            esc(t(groups[g][0])) +
            '</title>',
        )
      }
      let path = ''
      for (let i = q.first; i < q.end; i += 5)
        path += 'M' + raw[i + 1] + ' ' + raw[i + 2] + 'L' + raw[i + 3] + ' ' + raw[i + 4]
      page.push('<path id="part-' + q.id + '" d="' + path + '"><title>' + esc(t(label)) + '</title></path>')
    }
    const chosen =
      [1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 2500, 5000, 10000, 20000]
        .filter((s) => s <= 45 * scale)
        .at(-1) || 1
    const bar = chosen / scale
    const value = chosen >= 1000 ? decimalLabel(decimal(chosen / 1000)) + ' m' : chosen + ' mm'
    page.push(
      '</g></g><g font-size="3.35">',
      '<text x="16" y="272" font-weight="bold">A380-841   /   ' + (de ? 'Blick zum Heck' : 'Looking aft') + '</text>',
      '<text x="16" y="280" fill="#53708a">' + (de ? 'Backbord positiv   ·   Höhe über der Startbahn' : 'Port positive   ·   Heights above the runway') + '</text>',
      '<text x="145" y="272" font-weight="bold">' +
        n.toLocaleString(locale) +
        ' ' +
        (de ? (n > 1 ? 'Segmente' : 'Segment') : (n > 1 ? 'segments' : 'segment')) +
        '   /   ' +
        items.length +
        ' ' +
        (de ? (items.length > 1 ? 'Teile' : 'Teil') : (items.length > 1 ? 'parts' : 'part')) +
        '</text>',
      '<text x="145" y="280" fill="#53708a">' + (de ? 'Rekonstruktion   ·   Nur zur Veranschaulichung' : 'Visual reconstruction   ·   For illustration only') + '</text>',
      '<text x="320" y="272" text-anchor="end" font-weight="bold">' + (de ? 'MASSSTAB  ' : 'SCALE  ') + ratio + '</text>',
      '<text x="320" y="280" text-anchor="end" fill="#53708a">' + (de ? 'A3 in Originalgröße' : 'A3 at actual size') + '</text>',
      '<g transform="translate(' +
        decimal(404 - bar) +
        ' 0)"><text y="272">0</text><text x="' +
        decimal(bar) +
        '" y="272" text-anchor="end">' +
        value +
        '</text>',
      '<rect y="275" width="' + decimal(bar) + '" height="3" stroke="#173951" stroke-width=".22" fill="none"/>',
      '<path d="M0 275h' + bar * 0.25 + 'v3H0zM' + bar * 0.5 + ' 275h' + bar * 0.25 + 'v3H' + bar * 0.5 + 'z"/>',
      '</g></g></g></svg>',
    )
    return page.join('\n')
  }
  const save = (ext, mime, contents) => {
    const a = document.createElement('a')
    a.download = cut.key + '.' + ext
    const uri = (a.href = URL.createObjectURL(new Blob([contents], { type: mime })))
    dlg.append(a)
    a.click()
    a.remove()
    setTimeout(() => URL.revokeObjectURL(uri), 60000)
  }
  $('saveTitle').textContent = de ? 'Schnitt ' + number + ' exportieren' : 'Export section ' + number
  $('saveSubject').textContent = section + (de ? ' ab Flugzeugnase' : ' from the nose')
  $('scope').hidden = !chosen
  options('scope').forEach((button) => (button.onclick = () => chooseScope(button.dataset.scope)))
  chooseScope(chosen ? 'part' : 'all')
  $('saveDxf').onclick = () => save('dxf', 'application/dxf', dxf())
  $('saveSvg').onclick = () => save('svg', 'image/svg+xml;charset=utf-8', drawing())
  dlg.showModal()
}
