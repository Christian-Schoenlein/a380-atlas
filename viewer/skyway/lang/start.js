// Inlined before first paint in both entry points. Opening a shared link
// must never overwrite a visitor's saved language.
const requested = new URLSearchParams(location.search).get('lang')
let saved
try { saved = localStorage.getItem('a380.language') } catch {}
const explicit = [requested, saved].find(value => value === 'de' || value === 'en')
document.documentElement.lang = explicit || (/^de(-|$)/i.test(navigator.language) ? 'de' : 'en')
