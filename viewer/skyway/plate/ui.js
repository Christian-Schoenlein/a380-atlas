const icons = {
  prev: 'M15 5l-7 7 7 7',
  next: 'M9 5l7 7-7 7',
  list: 'M4 6h.25M4 12h.25M4 18h.25M9 6h11M9 12h11M9 18h11',
  less: 'M5 12h14',
  more: 'M5 12h14M12 5v14',
  fit: 'M4 9V5a1 1 0 0 1 1-1h4m6 0h4a1 1 0 0 1 1 1v4m0 6v4a1 1 0 0 1-1 1h-4m-6 0H5a1 1 0 0 1-1-1v-4',
  close: 'M6 6l12 12M6 18 18 6',
  cube: 'M12 2l9 5v10l-9 5-9-5V7zM3 7l9 5 9-5m-9 5v10',
  isolate: 'M5 5h14v14H5zM9 9h6v6H9z',
  scan: 'M12 2C7 2 4 6.5 4 12s3 10 8 10 8-4.5 8-10-3-10-8-10ZM4.5 10h15m-15 5h15',
  search: 'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0m-2 5 6 6',
  labels: 'M2 12s3.8-7 10-7 10 7 10 7-3.8 7-10 7S2 12 2 12ZM15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0',
  hidden:
    'M3 3l18 18M6.5 6.9C3.6 8.9 2 12 2 12s3.8 7 10 7c1.8 0 3.4-.6 4.8-1.3M10 5.2A10 10 0 0 1 12 5c6.2 0 10 7 10 7s-.9 1.65-2.5 3.31M9 10a3 3 0 0 0 4 5',
  turn: 'M9 4.5a8.5 8.5 0 0 1 11 8.1M17 10l3 3 2-3M4 9h8a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V10a1 1 0 0 1 1-1Z',
}
export const icon = (key) => '<svg aria-hidden="true" viewBox="0 0 24 24"><path d="' + icons[key] + '"/></svg>'
const button = (id, key, title, text = '') =>
  `<button id="${id}" title="${title}" aria-label="${title}">${icon(key)}${text}</button>`
export const html = `
<main id="stage">
 <canvas id="picture" tabindex="0" aria-label="Aircraft cutaway. Pinch or scroll to zoom, drag to move and select any visible part."></canvas>
 <svg id="leaders" aria-hidden="true"></svg>
 <div id="tags" role="group" aria-label="Visible landmarks"></div>
 <div id="target" hidden></div>
 <div id="tip" hidden></div>
 <div id="wait" role="status" aria-label="Loading cutaway"></div>
 <div id="problem" role="alert" hidden>Some detail is unavailable.</div>
 <nav id="step" class="glass" aria-label="Landmarks">
  ${button('prev', 'prev', 'Previous landmark')}
  <button id="index" aria-haspopup="dialog" aria-label="Find landmarks and parts">${icon('list')}<span id="counter">Landmarks</span></button>
  ${button('next', 'next', 'Next landmark')}
 </nav>
 <div id="tools">
  <div id="visibility" class="glass">
   ${button('labels', 'labels', 'Toggle labels', '<span>Labels</span>')}
   ${button('turn', 'turn', 'Turn drawing')}
  </div>
  <div id="controls" class="glass">
   ${button('less', 'less', 'Zoom out')}
   <output id="zoom" aria-label="Magnification">1×</output>
   ${button('more', 'more', 'Zoom in')}
   ${button('fit', 'fit', 'Fit whole aircraft')}
  </div>
 </div>
 <section id="info" class="glass" hidden aria-live="polite">
  <header>
   <div><small id="group"></small><h2 id="name"></h2></div>
   ${button('close', 'close', 'Clear selection')}
  </header>
  <p id="note"></p>
  <div id="actions">
   ${button('visit', 'cube', 'Open in 3D', '<span>View in 3D</span>')}
   ${button('isolate', 'isolate', 'Isolate this part in 3D', '<span>Isolate</span>')}
   ${button('scan', 'scan', 'Open nearby scan', '<span>Scan</span>')}
  </div>
 </section>
</main>
<dialog id="library" class="glass" aria-label="Landmarks and parts">
 <header>
  <div class="switch" role="group" aria-label="Search in">
   <button id="landmarks">Landmarks</button>
   <button id="parts">Parts <span id="count"></span></button>
  </div>
  ${button('exit', 'close', 'Close index')}
 </header>
 <label>${icon('search')}<input id="query" type="search" autocomplete="off" spellcheck="false" aria-label="Search"></label>
 <div id="results"></div>
</dialog>`
