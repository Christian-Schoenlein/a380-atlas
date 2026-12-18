const art={
 sun:'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0ZM12 1.6v2.05M22.4 12h-2.05M12 20.35v2.05M1.6 12h2.05M4.6 4.6l1.5 1.5m11.8 11.8 1.5 1.5M4.6 19.4l1.5-1.5m11.8-11.8 1.5-1.5',
 sunrise:'M2 17h20M5.5 20.7h13M6.9 17a5.1 5.1 0 1 1 10.2 0M12 8.5V1.9M9 5l3-3.1L15 5M3.3 9.3l1.5 1.5m14.4 0 1.5-1.5',
 sunset:'M2 17h20M5.5 20.7h13M6.9 17a5.1 5.1 0 1 1 10.2 0M12 8.5V1.9M9 5.4l3 3.1 3-3.1M3.3 9.3l1.5 1.5m14.4 0 1.5-1.5',
 moon:'M21.2 14A9.3 9.3 0 0 1 10 2.8 9.25 9.25 0 1 0 21.2 14Z',
 storm:'M5.9 16.9A4.5 4.5 0 0 1 5.4 8a6.8 6.8 0 0 1 13-.9 5 5 0 0 1-.3 9.8M13.2 10.9 9 16.3h5.3L10.6 22',
 ticket:'<path d="M3.5 4.8h17A1.5 1.5 0 0 1 22 6.3v3.2a2.5 2.5 0 1 0 0 5v3.2a1.5 1.5 0 0 1-1.5 1.5h-17A1.5 1.5 0 0 1 2 17.7v-3.2a2.5 2.5 0 1 0 0-5V6.3a1.5 1.5 0 0 1 1.5-1.5Z"/><path d="M15.5 5.2v2.3m0 3.2v2.6m0 3.2v2.3"/>',
 copy:'<rect x="8" y="8" width="13" height="13" rx="3"/><path d="M16 5.5V5c0-1.7-1.3-2.5-3-2.5H6a3.5 3.5 0 0 0-3.5 3.5v7c0 1.7.8 3 2.5 3h.5"/>',
 play:'<path d="M5.25 4.93c0-1.94 1.49-2.67 3.11-1.69l12 7.08c1.49.88 1.49 2.48 0 3.36l-12 7.08c-1.62.98-3.11.25-3.11-1.69Z" fill="currentColor" stroke="none"/>',
 pause:'<path d="M8.2 5.3v13.4m7.6-13.4v13.4" stroke-width="3"/>',
 sound:'M3 9h4l5-4v14l-5-4H3zM16 8a6 6 0 0 1 0 8M19 5a10 10 0 0 1 0 14',
 muted:'M3 9h4l5-4v14l-5-4H3zM16 9l6 6m0-6-6 6',
 menu:'M3.3 8.3h17.4M3.3 15.7h17.4',
 close:'M5 5l14 14m0-14L5 19',
 home:'M3.3 10.1 11 3.55c.65-.55 1.35-.55 2 0l7.7 6.55m-15.67-1v9.47c0 1.25.65 1.9 1.9 1.9h2.42c.79 0 1.16-.37 1.16-1.15v-4.47c0-.7.4-1.08 1.08-1.08h.82c.68 0 1.08.38 1.08 1.08v4.47c0 .78.37 1.15 1.16 1.15h2.42c1.25 0 1.9-.65 1.9-1.9V9.1',
 back:'M20 12H4m7.5-7.5L4 12l7.5 7.5',
 down:'M5.5 9 12 15.5 18.5 9',
 right:'M9 5.5 15.5 12 9 18.5',
 next:'M4 12h16m-7.5-7.5L20 12l-7.5 7.5',
 open:'M5 19 18.45 5.55M6.5 5.55h11.95V17.5',
 skip:'<path d="M4.6 6.6c0-1.6 1.15-2.34 2.46-1.47l9.1 5.64c1.18.74 1.18 1.78 0 2.49l-9.1 5.61c-1.31.86-2.46.13-2.46-1.47Z" fill="currentColor" stroke="none"/><path d="M19.5 5.5v13" stroke-width="2.55"/>',
 reset:'M4.15 10a8.17 8.17 0 1 1 1.6 7.57M4.18 4.4v5.66h5.65',
 replay:'<path d="M3.8 9.2a8.68 8.68 0 1 1 .45 7.07m-.45-12.5V9.2h5.43"/><path d="m10.5 9.78 4.1 2.58-4.1 2.58Z" stroke-width="1" fill="currentColor"/>',
 search:'<circle cx="10.35" cy="10.35" r="6.95"/><path d="m15.4 15.4 5.28 5.28"/>',
 full:'M4 9.7V4h5.7M20 14.3V20h-5.7m0-16H20v5.7M4 14.3V20h5.7',
 contract:'M9.7 4v5.7H4m16 4.6h-5.7V20M4 14.3h5.7V20m4.6-16v5.7H20',
 info:'<circle cx="12" cy="12" r="9"/><path d="M12 16.4V11M12 7.75h.01" stroke-width="2.2"/>',
 share:'M12 16V3m-4.5 4.7L12 3l4.5 4.7M7.5 10H6a2 2 0 0 0-2 2v6.2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V12a2 2 0 0 0-2-2h-1.5',
 success:'M4 12.5 9.6 18 20 6',
 cube:'M12 2.6 20.5 7.4v9.2L12 21.4 3.5 16.6V7.4L12 2.6Zm0 18.8V12l8.4-4.6M12 12 3.6 7.4',
 plane:'M3 12.94 10.2 8l.34-4.5a1.47 1.47 0 0 1 2.92 0L13.8 8l7.2 4.94v2.19l-7.12-2.47.05 5.06 2.75 2.2v1.26L12 20l-4.68 1.18v-1.26l2.75-2.2.05-5.06L3 15.13Z',
 library:'<rect x="3.5" y="3.5" width="6.6" height="6.6" rx="1.75"/><rect x="13.9" y="3.5" width="6.6" height="6.6" rx="1.75"/><rect x="3.5" y="13.9" width="6.6" height="6.6" rx="1.75"/><rect x="13.9" y="13.9" width="6.6" height="6.6" rx="1.75"/>'
}
export function icon(name){
  const body=art[name]
  if(!body)throw Error('Missing symbol '+name)
  return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.72" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'+(body[0]==='<'?body:'<path d="'+body+'"/>')+'</svg>'
}
export function setIcon(el,name,label){
  el.innerHTML=icon(name)
  el.title=label
  el.setAttribute('aria-label',label)
}
