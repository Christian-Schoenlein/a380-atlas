const paths = {
  close: 'M6 6l12 12M6 18 18 6',
  select: 'M6 9l6 6 6-6',
  back: 'M15 5l-7 7 7 7',
  next: 'M9 5l7 7-7 7',
  go: 'M4 12h16M14 6l6 6-6 6',
  zoomIn: 'M5 12h14M12 5v14',
  zoomOut: 'M5 12h14',
  fit: 'M4 9V5a1 1 0 0 1 1-1h4m6 0h4a1 1 0 0 1 1 1v4m0 6v4a1 1 0 0 1-1 1h-4m-6 0H5a1 1 0 0 1-1-1v-4',
  info: 'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M12 11v5m0-9v.4',
  ruler: 'M2 16.5l14.5-14.4 5.4 5.4L7.5 22zM6 13l2.4 2.4M9 10l1.5 1.5M12 7l2.4 2.4M15 4l1.5 1.5',
  export: 'M12 3v12M7.5 10.5 12 15l4.5-4.5M4 15v4a1.5 1.5 0 0 0 1.5 1.5h13A1.5 1.5 0 0 0 20 19v-4',
  layers: 'M12 3l10 5-10 5L2 8zM2 12l10 5 10-5M2 16l10 5 10-5',
  parts: 'M3 5.5h4v4H3zm0 9h4v4H3zm8-7h10m-10 9h10',
  find: 'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0m-2 5 6 6',
  divider: 'M9 7l-5 5 5 5M15 7l5 5-5 5',
  cube: 'M12 2l9 5v10l-9 5-9-5V7zM3 7l9 5 9-5m-9 5v10',
  scan: 'M12 2C7 2 4 6.5 4 12s3 10 8 10 8-4.5 8-10-3-10-8-10ZM4.5 10h15m-15 5h15',
  deck: 'M4 4h16v6H4zM4 14h16v6H4z',
  check: 'M4 12l5 5L20 6',
  rotate: 'M4 8a9 9 0 1 1-.2 7M4 3v5h5',
}
export const svg = (name) => '<svg aria-hidden="true" viewBox="0 0 24 24"><path d="' + paths[name] + '"/></svg>'
const icon = (id, name, label, attrs = '') =>
  '<button class="icon" id="' +
  id +
  '" aria-label="' +
  label +
  '" title="' +
  label +
  '" ' +
  attrs +
  '>' +
  svg(name) +
  '</button>'
const group = (key, choices) =>
  Object.entries(choices)
    .map(([v, t]) => '<button data-' + key + '="' + v + '">' + t + '</button>')
    .join('')
const dialog = (id, title, body, place = '') => `<dialog id="${id}" aria-labelledby="${id}Heading" class="${place}">
 <header><h2 id="${id}Heading">${title}</h2><form method="dialog">${icon(id + 'Close', 'close', 'Close')}</form></header>${body}</dialog>`
export const sheets = {
  Scan: 'Scan',
  Profile: 'Side',
  Front: 'Front',
  Plan: 'Top',
  Decks: 'Decks',
  Stations: 'Sections',
}
const tabs = group('sheet', sheets)
export const markup = `
<main id="surface">
 <div class="stage">
  <div id="drawing"><canvas id="sheet" tabindex="0"></canvas>
  <div id="divider" hidden role="slider" tabindex="0" aria-label="Show more of the model" aria-valuemin="0" aria-valuemax="100">
   <div>${svg('divider')}</div>
  </div>
  </div><div id="sourceKey" hidden><span id="modelChip">Model</span><span id="cadChip">Airbus CAD</span></div>
  <div id="partCard" class="glass" hidden>
   <div><small id="partParent"></small><strong id="partName"></strong></div>
   ${icon('partSeat', 'cube', 'Open this seat in 3D', 'hidden')}
   ${icon('unpick', 'close', 'Clear selected part')}
  </div>
  <div id="seatCard" class="glass" hidden>
   <strong id="seatName"></strong><button id="sliceSeat">${svg('scan')}Scan</button><button id="openSeat">${svg('cube')}Sit here</button>
  </div>
  <div id="wait" role="status" hidden><i></i><span>Loading drawing…</span></div>
  <div id="hint" class="glass" role="status" hidden></div>
  <div id="readout"><span id="readX"></span><span id="readY"></span></div>
  <button id="metric" title="Switch between metres and feet" aria-label="Change units">
   <span id="length"></span><span id="tick"></span>
  </button>
 </div>
 <nav id="tabs" class="glass segmented" aria-label="Drawing">${tabs}</nav>
 <button id="sheetPicker" class="glass" aria-haspopup="dialog"><span></span>${svg('select')}</button>
 <div id="dock">
  <section id="navigator" hidden aria-label="Scan position">
   ${icon('prior', 'back', 'Previous cut')}
   <div id="mini">
    <img alt="" id="profileThumb" draggable="false">
    <i id="planeNeedle"></i>
    <input type="range" min="0" max="72730" value="24064" id="stationRange" step="1" aria-label="Position of the section">
   </div>
   ${icon('following', 'next', 'Next cut')}
   <button id="where" title="Find a seat, frame or distance" aria-haspopup="dialog">
    ${svg('find')}<span id="location"></span><span id="position"></span>
   </button>
  </section>
  <div id="primary">
   <div id="modes" class="segmented glass" hidden>${group('mode', { model: 'Model', overlay: 'Overlay', split: 'Split', lines: 'CAD' })}</div>
   <div id="rowPick" class="segmented glass" hidden>${group('zoom', { all: 'All decks', Upper: 'Upper', Main: 'Main', Lower: 'Cargo' })}</div>
   <div id="frames" class="segmented glass" hidden>${group('focus', { all: 'All', A: 'Forward', B: 'Middle', C: 'Aft' })}</div>
  </div>
  <div id="controls">
   <div id="left" class="glass">
    <button id="layers" aria-haspopup="dialog">${svg('layers')}<span></span>${svg('select')}</button>
    <button id="parts" aria-haspopup="dialog" aria-controls="partsPane" hidden>${svg('parts')}<span>Parts</span></button>
    <button id="findSeat" aria-label="Find a seat" aria-haspopup="dialog" hidden>${svg('find')}<span>Find seat</span></button>
    <button id="cross" hidden>${svg('scan')}Scan</button>
    ${icon('rotate', 'rotate', 'Rotate drawing', 'hidden')}
   </div>
   <div id="right" class="glass">
    ${icon('out', 'zoomOut', 'Zoom out')}
    ${icon('in', 'zoomIn', 'Zoom in')}
    ${icon('fit', 'fit', 'Fit drawing')}
    ${icon('rule', 'ruler', 'Measure distance', 'aria-pressed="false"')}
    ${icon('export', 'export', 'Export this section', 'aria-haspopup="dialog" hidden')}
    ${icon('help', 'info', 'Drawing information', 'aria-haspopup="dialog"')}
   </div>
  </div>
 </div>
</main>
${dialog('picker', 'Drawings', '<nav>' + tabs + '</nav>', 'top')}
${dialog(
  'layerPane',
  'Scan layers',
  `
 <div id="scanLayers" hidden>${group('layer', { photo: 'Model', edges: 'Overlay', paths: 'Cut lines' })}</div>
 <div id="framing" hidden><h3>Fit to</h3>${group('bounds', { body: 'Fuselage', span: 'Full width' })}</div>
 <div id="cuts" hidden>${group('view', { Profile: 'Exterior', Section: 'Cabins', Systems: 'Systems' })}</div>
`,
  'left',
)}
${dialog(
  'partsPane',
  '<span id="partTotal">Parts</span>',
  `
 <input id="filter" type="search" placeholder="Filter parts" aria-label="Filter parts" autocomplete="off" spellcheck="false">
 <div id="partList"></div>
 <p id="noParts" hidden>No matching parts.</p>`,
  'left',
)}
${dialog(
  'finder',
  'Find a section',
  `
 <form id="locator" role="search">
  <input type="text" id="goto" placeholder="71A, FR 42 or 24.064 m" maxlength="24" autocomplete="off" spellcheck="false" aria-label="Seat, frame or distance in metres">
  ${icon('go', 'go', 'Go to section')}
 </form>
 <form id="seat" role="search" hidden>
  <input id="number" placeholder="Seat number, e.g. 71A" type="text" spellcheck="false" maxlength="6" autocomplete="off" autocapitalize="characters" aria-label="Seat number">
  ${icon('goSeat', 'go', 'Find seat')}
 </form>
 <p id="error" role="status"></p>
 <div id="examples"></div>`,
  'search',
)}
${dialog(
  'saveCut',
  '<span id="saveTitle">Save section</span>',
  `
 <p id="saveSubject"></p>
 <div id="scope" class="segmented glass" hidden>${group('scope', { all: 'Whole section', part: 'Selected part' })}</div>
 <p id="saveMeta"></p>
 <div class="formats">
  <button id="saveDxf"><strong>DXF</strong><span>CAD layers, full size in mm</span>${svg('export')}</button>
  <button id="saveSvg"><strong>SVG</strong><span id="paper">A3 vector drawing</span>${svg('export')}</button>
 </div>`,
  'right',
)}
${dialog(
  'about',
  'Drawing tools',
  `
 <div id="lens" class="segmented glass"><button id="zoomLess">Zoom out</button><button id="zoomMore">Zoom in</button></div>
 <p>Pinch or scroll to zoom. Drag to pan. Double-tap a detail to enlarge it.</p>
 <p>Use the ruler to pick two points in one view. Tap the scale to switch between metres and feet. Measurements are projected onto the drawing.</p>
 <details><summary>Reading the scan</summary>
  <p>Drag the aircraft marker or tap its position to find a seat, frame or distance from the nose. The view looks aft, with port on the right.</p>
  <p>Select a seat or a cut edge. The shaded view shows the next 2.30 m. Cut lines and exports show exactly where the plane intersects the aircraft.</p>
  <p>Save a whole section or the selected part as layered DXF or an A3 vector drawing.</p>
 </details>
 <details><summary>Keyboard shortcuts</summary>
  <p>Use [ and ] to step through the scan, E to export, M to measure, Shift to snap to an axis, + and − to zoom, arrows to pan and 0 to fit.</p>
 </details>
 <details><summary>Sources and accuracy</summary>
  <p>Side, Front and Top compare the model with <a href="https://www.aircraft.airbus.com/en/customer-care/fleet-wide-care/airport-operations-and-aircraft-characteristics/autocad-3-view-aircraft-drawings" rel="noopener" target="_blank">Airbus’s 2012 three-view drawing</a> on the same metre grid. Drag the divider to compare.</p>
  <p>The orthographic images are from a reconstruction of the Lufthansa A380-841. Equipment, fairings and seat locations are approximate. For visual study only.</p>
 </details>`,
  'right',
)}
`
