// The renderer is a same-origin frame. Use its host's language and catalogue
// so it doesn't download a second copy, or depend on access to storage.
const host = typeof window !== 'undefined' ? window : null
let owner = host
try {
  if (host && host.frameElement?.tagName === 'IFRAME' && host.parent.document.querySelector('#experience')) owner = host.parent
} catch { /* embedded by another site */ }
export const lang = owner?.document.documentElement.lang === 'de' ? 'de' : 'en'
export const de = lang === 'de'
const catalogueKey = Symbol.for('a380.germanLabel')
export function setCatalogue(fn) {
  owner[catalogueKey] = fn
}
export function t(text) {
  return de && typeof text === 'string' ? owner[catalogueKey]?.(text) ?? text : text
}

// Renderers create controls on demand and share a few labels with the offline
// edition. Only localize the presentation, leaving dataset keys and input values intact.
export function localize(root, translate = t) {
  if (!de || !root) return () => {}
  const attrs = ['title', 'label', 'alt', 'placeholder', 'aria-label', 'aria-description', 'aria-valuetext']
  const ignore = 'script,style,noscript,code,textarea,[translate="no"],[data-no-translate]'
  const rendered = new WeakMap()
  function update(node, attr) {
    const raw = attr ? node.getAttribute(attr) : node.data
    if (!raw || rendered.get(node)?.[attr] === raw) return
    const text = raw.trim()
    if (!text || !/[a-zA-Z″]/.test(text)) return
    let result = translate(text)
    if (!result || result === text) result = t(text)
    if (result === text || typeof result !== 'string') return
    const output = raw.replace(text, () => result)
    if (!rendered.has(node)) rendered.set(node, {})
    rendered.get(node)[attr] = output
    if (attr) node.setAttribute(attr, output)
    else node.data = output
  }
  function visit(node) {
    if (node.nodeType === 3) return update(node)
    if (node.nodeType === 1) {
      if (node.matches(ignore)) return
      for (const attr of attrs) if (node.hasAttribute(attr)) update(node, attr)
      if (node.localName === 'svg' && node.getAttribute('aria-hidden') === 'true') return
    }
    for (let child = node.firstChild; child; child = child.nextSibling) visit(child)
  }
  visit(root)
  const observer = new MutationObserver(changes => {
    for (const change of changes) {
      const node = change.target
      if ((node.nodeType === 1 ? node : node.parentElement)?.closest(ignore)) continue
      if (change.type === 'childList') {
        for (const child of change.addedNodes) visit(child)
      } else update(node, change.attributeName || undefined)
    }
  })
  observer.observe(root, {subtree:true, childList:true, characterData:true, attributeFilter:attrs})
  return () => observer.disconnect()
}
