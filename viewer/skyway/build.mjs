import {legal} from './legal.mjs'
import {story} from './story/build.mjs'
import {seatRows} from './passes/roster.mjs'
import {assembleDetails} from './details/assemble.mjs'
import {createHash} from 'node:crypto'
import * as esbuild from 'esbuild'
import {fileURLToPath} from 'node:url'
import fs from 'node:fs/promises'
import path from 'node:path'

const repo=fileURLToPath(new URL('../..',import.meta.url))
const target=path.resolve(repo,process.env.FOLDER||'build/skyway')
const here=fileURLToPath(new URL('.',import.meta.url))
process.chdir(repo)
const options={bundle:true,target:['safari17','chrome116','firefox121'],
  loader:{'.glsl':'text','.css':'text','.html':'text'}, legalComments:'external',
  minify:!process.env.DEBUG}
const js=(source,name,format='esm',define={})=>esbuild.build({...options,define,
  entryPoints:[path.resolve(here,source)],outfile:path.resolve(target,name),format})
await js('flight/alps-worker.js','air/alps-worker.js','iife')
await js('flight/print-worker.js','air/print-worker.js','iife')
await js('flight/air-worker.js','air/air-worker.js','iife')

if(process.env.PROOF){
  await js('flight/proof.js','proof.js')
  await fs.writeFile(path.resolve(target,'proof.html'),`<!doctype html>
  <html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
  <style>body{margin:0}canvas{display:block}</style></head>
  <body><canvas id="flight"></canvas><script type="module" src="./proof.js"></script></body></html>`)
}

if(process.env.RUSHES){
  await js('flight/rushes.js','rushes.js')
  await fs.writeFile(path.resolve(target,'rushes.html'),`<!doctype html>
  <html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
  <style>body{margin:0}canvas{display:block;width:100vw;height:100dvh}</style></head>
  <body><canvas id="flight"></canvas><script type="module" src="./rushes.js"></script></body></html>`)
}

if(!(process.env.RUSHES||process.env.PROOF)){
  const {connect,licenses,terrain,work}=await import('./assets.mjs')
  const {makeFinder}=await import('./search-build.mjs')
  const {icon}=await import('./symbols.js')
  if(target===work)await connect()
  const shots=await assembleDetails(target)
  await js('details/decoder.js','details/decoder.js','iife',{'globalThis.__A380_SHOTS__':JSON.stringify(shots)})
  const decoder=createHash('sha256').update(await fs.readFile(path.join(target,'details/decoder.js'))).digest('hex').slice(0,12)
  const notices=await legal(target)
  const start = await esbuild.transform(await fs.readFile(path.join(here,'lang/start.js'),'utf8'),{format:'iife',minify:options.minify})
  const head = '<meta charset="utf-8"><script>'+start.code+'</script>'
  let html=await fs.readFile(path.join(here,'index.html'),'utf8')
  html=html.replace('<meta charset="utf-8">', head).replace('<!-- legal -->',notices).replace(/\{\{([a-z]+)\}\}/g,(_,name)=>icon(name))
  const css=await esbuild.transform(await fs.readFile(path.join(here,'ui.css'),'utf8'),{loader:'css',minify:options.minify})
  const chooser=(await fs.readFile(path.join(here,'takes/index.html'),'utf8')).replace('<meta charset="utf-8">', head).replace('<!-- legal -->',notices).replace(/\{\{([a-z]+)\}\}/g,(_,name)=>icon(name))
  const takesCSS=await esbuild.transform(await fs.readFile(path.join(here,'takes/style.css'),'utf8'),{loader:'css',minify:options.minify})
  const [bundle]=await Promise.all([
    esbuild.build({...options,entryPoints:{app:path.join(here,'app.js'),takes:path.join(here,'takes/app.js'),story:path.join(here,'story/app.js')},format:'esm',splitting:true,
      outdir:target,chunkNames:'code/[name]-[hash]',metafile:true,
      define:{'globalThis.__FLIGHT_DEBUG__':process.env.TEST?'true':'false',
        'globalThis.__A380_DECODER__':JSON.stringify(decoder),
        'globalThis.__A380_ROWS__':JSON.stringify(await seatRows(target))}}),
    fs.writeFile(path.join(target,'ui.css'),css.code),
    fs.writeFile(path.join(target,'takes.css'),takesCSS.code),
    fs.writeFile(path.join(target,'takes.html'),chooser),
    story(target,head,notices,esbuild,options),
    fs.copyFile(path.join(here,'icon.svg'),path.join(target,'icon.svg')),
    fs.copyFile(path.join(here,'inflight/feeds/tail.bin'),path.join(target,'air/tail.bin')),
    ...terrain.map(file=>fs.copyFile(
      path.join(here,'flight/terrain',file),path.join(target,'air',file))),
    ...['clouds','polar','storm','alpenglow','sunshower','eclipse'].map(name=>fs.copyFile(
      path.join(here,'flight/cards',name+'.webp'),path.join(target,'air',name+'-card.webp'))),
    licenses(target),
    process.env.FLIGHT7_ASSETS==='1' ? fs.access(path.join(target,'find.bin')) : makeFinder(repo,target),
    esbuild.build({entryPoints:[path.join(here,'decks/decks-worker.js')],bundle:true,
      minify:options.minify,outfile:path.join(target,'decks/decks-worker.js')})
  ])
  const files=bundle.metafile.outputs
  const preload=new Set()
  function imports(entry){
    for(const item of files[entry].imports){
      if(item.kind!=='import-statement'||item.external||preload.has(item.path))continue
      preload.add(item.path)
      imports(item.path)
    }
  }
  imports(path.relative(repo,path.join(target,'app.js')))
  const links=Array.from(preload,key=>'<link rel="modulepreload" href="'+path.relative(target,key)+'">')
  html=html.replace('<!-- initial modules -->',links.join('\n  '))
  await fs.writeFile(path.join(target,'index.html'),html)
  if(await fs.stat(path.join(here,'inspector/build.mjs')).catch(()=>false)){
    const {inspector}=await import('./inspector/build.mjs')
    await inspector(target)
  }
}
