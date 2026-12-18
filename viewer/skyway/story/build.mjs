import fs from 'node:fs/promises'
import path from 'node:path'
import {icon} from '../symbols.js'

// Both languages share one document and the same early language selection as
// the viewer. Keep the text, stills, source links and film usable without JS.
export async function story(target, head, notices, esbuild, options) {
  const local = file => new URL('./' + file, import.meta.url)
  const raw = await fs.readFile(local('index.html'), 'utf8')
  const glyph = name => {
    if (name === 'drag') return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m8 7-5 5 5 5m8-10 5 5-5 5"/></svg>'
    if (name === 'up' || name === 'down') return icon('next').replace('<svg ', '<svg class="' + name + '" ')
    return icon(name === 'forward' ? 'next' : name)
  }
  const html = raw.replace('<meta charset="utf-8">', head)
    .replace('<!-- legal -->', notices)
    .replace(/\{\{([a-z]+)\}\}/g, (_, name) => glyph(name))
    .replace(/\[\[([^|]+)\|([^\]]+)\]\]/g, (_, en, de) =>
      en === de ? en : `<span class="en" lang="en">${en}</span><span class="de" lang="de">${de}</span>`)
  const css = await esbuild.transform(await fs.readFile(local('style.css'), 'utf8'), {loader:'css', minify:options.minify})
  await Promise.all([
    fs.writeFile(path.join(target, 'behind-the-build.html'), html),
    fs.writeFile(path.join(target, 'story.css'), css.code),
    ...['en','de'].map(lang => fs.copyFile(local(lang + '.vtt'), path.join(target, 'trailer-rotation-' + lang + '.vtt')))
  ])
}
