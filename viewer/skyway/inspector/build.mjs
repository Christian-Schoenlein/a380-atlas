import {threshold} from './threshold.mjs'
import {packedMorphs} from './morphs.mjs'
import {entryControls} from './first-step.mjs'
import {build,transform} from 'esbuild'
import {fileURLToPath} from 'node:url'
import path from 'node:path'
import fs from 'node:fs/promises'
import {adaptHTML,adaptMain,streamPlugin} from '../stream/plugin.mjs'
import {transferPlugin} from '../transfer/plugin.mjs'

const root=fileURLToPath(new URL('../..',import.meta.url))
const read=file=>fs.readFile(path.join(root,file),'utf8')
function replace(js,a,b){
  if(typeof a==='string'?!js.includes(a):!a.test(js))throw Error('Missing inspector hook: '+a)
  return js.replace(a,()=>b)
}

// The offline renderer keeps its data-URL mode. This adapter only changes
// the web entry, so the two editions use identical physical shading code.
export async function inspector(target){
  const flags={target:'es2022',platform:'browser',format:'iife',write:false,bundle:true,
    legalComments:'none',minify:!process.env.DEBUG,loader:{'.css':'text'}}
  let source="import {installCaptions} from './skyway/inspector/captions.js'\nimport {startGuide,endGuide,holdGuide} from './skyway/inspector/arrival.js'\n"+adaptMain(await read('main.js'))
  source=entryControls(source,replace)
  source=replace(source,'const set=(key,x)=>$(key).textContent=x',`const showTitle=installCaptions($('shot'))
const set=(key,x)=>key==='shot'?showTitle(x):$(key).textContent=x`)
  source=replace(source,"      plane.setShot(id,focus)", "      plane.setShot(id,focus)\n      startGuide(plane,fromSeat(focus))")
  source=replace(source,"    document.title='Cabin walk • A380'","    startGuide(plane)\n    document.title='Cabin walk • A380'")
  source=replace(source,"  if(mode!=='model')plane?.stop()", "  if(mode!=='model'){endGuide();plane?.stop()}")
  // WebKit can reject pending image decodes just before detaching a
  // document. Only change the active view if it survives that frame.
  source=replace(source,'function handleError(err){',`function handleError(err){
  if(err?.name==='EncodingError'||err?.name==='AbortError'){
    const view=location.hash
    requestAnimationFrame(()=>{if(location.hash===view)showFailure(err)})
  }else showFailure(err)
}
function showFailure(err){`)
  source=replace(source,`import { Plate } from './plate.js'`,'')
  source=replace(source,/atlasMode.hidden=!window\.a380Plate[\s\S]*?(?=function changeMode)/,
    `function openPlate(ref=''){send('go','plate'+(ref?'/'+ref:''))}\n`)
  source=replace(source,/async function full\(\)\{[\s\S]*?(?=function fromURL)/,`function full(){send('full')}\n`)
  source=replace(source,/  if\(a==='atlas'&&window\.a380Plate\)\{[\s\S]*?(?=  const aircraft=A.flight)/,
    `  if(a==='cockpit')return go('25-15','model',null,false)
  if(a==='part'&&partIDs.includes(+b)){
    const id=+b
    return go(A.scenes['41']?.items.includes(id)?'41-01':locationFor(id),'model',{id,context:base==='context',seated:false},false)
  }
  if(a==='isolated'&&seats.has(b))return isolate(seats.get(b),false,false)
`)
  source=replace(source,'  const hash=chair?kind+',`  const hash=item&&!chair?'part/'+item.id+(item.context?'/context':''):chair?kind+`)
  source=replace(source,'  if(!clean)film()',`  if(!clean)film()
  send('clean',clean)`)
  source=replace(source,"  body.dataset.mode=mode\n  const shot",`  body.dataset.mode=mode
  queueMicrotask(updateControls)
  const shot`)
  source=replace(source,'function progress(state,n=0){',`function progress(state,n=0){
  if(state==='ready'&&mode==='model'&&holdGuide(plane,progress))return`)
  source=replace(source,'    status.hidden=true',`    status.hidden=true
    body.classList.remove('waiting','refocusing')
    if(state==='ready')syncCockpit()
    endGuide()
    send('painted',state)`)
  source=replace(source,'    if(!detail)detail=setTimeout(()=>{if(busy)status.hidden=false},480)',`    if(!detail)detail=setTimeout(()=>{
      if(busy&&(mode!=='model'||$('aircraft').dataset.stream!=='preview'||plane?.course?.hold))status.hidden=false
    },400)`)
  source=replace(source,"Image unavailable. Keep the Gallery and Atlas folders beside this file.","Image unavailable. Try another view.")
  source=replace(source,"    if(model){modelMode.disabled=true",`    if(model){body.classList.remove('walking','moving');modelMode.disabled=true`)
  source=replace(source,"  if(clip)return endSection()",`  if(clip)return endSection()
  if(plane?.eyeline?.release(toggleSection))return`)
  source=replace(source,"['Orbit the model','Drag'],['Pan','Right-drag or two fingers']", `...(mode==='model'&&plane?.eyeline?.active
      ?[['Look around','Drag'],['Orbit freely','Tools → Orbit']]
      :[['Orbit the model','Drag'],['Pan','Right-drag or two fingers']])`)
  source=replace(source,"  if(target==='atlas')return openPlate()",`  if(target==='atlas')return openPlate()`)
  source=replace(source,"    else reset()\n    }",`    else if(!$('film').hidden)toggleStrip(false)
      else send('back')
    }`)
  source=replace(source,"  if(e.metaKey||e.ctrlKey||e.altKey||layer.open","  if(operating||$('palette').open||e.metaKey||e.ctrlKey||e.altKey||layer.open")
  source=replace(source,"  if(layer.open)layer.close()\n  photo.stop();",`  if(layer.open)layer.close()
  toggleStrip(false)
  photo.stop();`)
  source=replace(source,"  if(reload)go(current,'model',focus)",`  if(reload){
    if(walkEntry)send('back')
    else go(current,'model',focus)
  }`)
  source=replace(source,"  motion.move(initial)",`  motion.move(initial)
  toggleStrip(true)
  updateControls()`)
  source=replace(source,"  previousStrip=''\n  if(reload)",`  previousStrip=''
  toggleStrip(false)
  if(reload)`)
  source=replace(source,'function results(){',`function results(){
  indexInspector(shots,A.items,partIDs,normalize)`)
  source=replace(source,'q.replace(/^seat\\s*/,','q.replace(/^(?:seat|sitz(?:platz)?)\\s*/,')
  source=replace(source,'normalize(A.items[seats.get(id)].subtitle).includes(q)',
    'normalize(A.items[seats.get(id)].subtitle+" "+inspectorText(A.items[seats.get(id)].subtitle)).includes(q)')
  source=replace(source,'  const list=pano?[{label:',`  const list=pano?[{label:`)
  source=replace(source,"if(!panos.length)sphereMode.hidden=true\nfromURL()",`if(!panos.length)sphereMode.hidden=true\n`+await read('skyway/inspector/bridge.js'))
  const bundle=await build({...flags,define:{'globalThis.__A380_LIGHT_MIP__':'true','globalThis.__FLIGHT_DEBUG__':process.env.TEST?'true':'false'},plugins:[streamPlugin(),transferPlugin({exclusive:true,target}),packedMorphs()],
    stdin:{contents:source,sourcefile:'main.js',resolveDir:root}})
  let html=adaptHTML(await read('index.html'))
  html=replace(html,/  <button id="home".*?<\/button>/,'  <button id="home" hidden></button>')
  html=replace(html,/<dialog id="atlasPlate"[\s\S]*?<\/dialog>/,'')
  html=replace(html,'<script src="Atlas/Cutaway/map.js"></script>','')
  html=replace(html,'<body data-mode="model">','<body data-mode="model" class="sky waiting">')
  html=replace(html,'<title>A380 • D-AIMK</title>','<title>A380 · Aircraft</title><link rel="icon" href="icon.svg">')
  html=replace(html,'<meta name="color-scheme"',`<link rel="preload" href="model.js" as="script">
    <script>
      // Safari can fetch a link-preloaded catalogue twice. Share the
      // request itself with the boot module, including its response body.
      async function packet(key){
        let sent
        try{sent=parent!==window&&parent.flightPackets?.[key]}catch{}
        if(sent){
          const bytes=await sent
          // The worker can take ownership of its input buffer.
          if(bytes)return new Uint8Array(bytes).slice()
        }
        return fetch('Atlas/stream/'+key+'.bin?pack=3')
          .then(r=>r.ok?r.arrayBuffer():null).then(b=>b&&new Uint8Array(b)).catch(()=>null)
      }
      window.__a380Index=packet('catalogue')
      if(/^#(?:cockpit|sit|walk|bed|model\\/(?:01|19|24|25|27|46|47)-)/.test(location.hash))
        window.__a380Rooms=fetch('dawn/rooms.bin').catch(()=>null)
      if(!/^#(?:pano|photo|rest|view|compare)\\//.test(location.hash))
        window.__a380Light=packet('radiance')
    </script>
    <meta name="color-scheme"`)
  html=replace(html,'<div id="status" role="status">','<div id="status" role="status" aria-label="Loading">')
  html=replace(html,'<div id="film">','<div id="film" hidden>')
  html=replace(html,'<script>/*SCRIPT*/</script>',`<dialog id="palette" aria-label="Tools"><div id="optionGrid"></div></dialog>
    ${await threshold(target)}
    <script src="model.js"></script>`)
  const css=(await read('style.css')).replaceAll(/#ff(?:cf54|d070|d470|d686|da8b|dc88|cb45|cc58|d[0-9a-f]{3})/gi,'#a8d7ff')
    .replaceAll(/rgba\(255,\s*20[0-9],\s*[78][0-9],/g,'rgba(168,215,255,')+'\n'+await read('skyway/inspector/model.css')
  const min=await transform(css,{loader:'css',minify:!process.env.DEBUG})
  html=replace(html,'<style>/*STYLE*/</style>','<link rel="stylesheet" href="model.css">')
  await Promise.all(['js','html','css'].map((ext,i)=>fs.writeFile(path.join(target,'model.'+ext),[bundle.outputFiles[0].contents,html,min.code][i])))
}
