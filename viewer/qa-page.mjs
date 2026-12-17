// Instrumentation for local QA only. The production HTML never exposes
// model internals or creates files.
import {build} from 'esbuild'
import {fileURLToPath} from 'node:url'
import fs from 'node:fs/promises'
import path from 'node:path'
const dir=path.dirname(fileURLToPath(import.meta.url))
export async function inspectPage(root,prefix){
  const pageFile=path.resolve(root,'.'+prefix+'-'+process.pid+'.html')
  const entry=(await fs.readFile(path.join(dir,'main.js'),'utf8')).replaceAll('plane=new Aircraft(','plane=window.airframe=new Aircraft(')
  const js=await build({stdin:{contents:"import * as T from 'three';import {A as catalog} from './library.js';import {pickedPart} from './placards.js';window.pickedPart=pickedPart;window.catalogue=catalog;window.Three=T;import {deflateSync} from 'fflate';window.packPass=deflateSync;\n"+entry,resolveDir:dir},
    target:'es2022',platform:'browser',format:'iife',bundle:true,write:false,legalComments:'none'})
  const html=(await fs.readFile(path.join(dir,'index.html'),'utf8'))
    .replace('/*STYLE*/',(await Promise.all(['style.css','plate.css'].map(f=>fs.readFile(path.join(dir,f),'utf8')))).join('\n'))
    .replace('/*SCRIPT*/',()=>js.outputFiles[0].text.replaceAll('</script','<\\/script'))
  return {pageFile,html}
}
