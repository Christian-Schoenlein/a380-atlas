import fs from 'node:fs/promises'
import path from 'node:path'
import {fileURLToPath} from 'node:url'
import {build} from 'esbuild'
const dir=path.dirname(fileURLToPath(import.meta.url))
const draft=process.argv.includes('--draft')
const out=draft?path.resolve(dir,'../build/preview'):path.resolve(process.env.ATLAS_DIR||path.join(dir,'../output'))
const licenses=await Promise.all(['three/LICENSE','meshoptimizer/LICENSE.md','fflate/LICENSE'].map(q=>fs.readFile(path.join(dir,'node_modules',q),'utf-8')))
const worker=await build({entryPoints:[path.join(dir,'unfold-worker.js')],target:'es2022',platform:'browser',format:'iife',bundle:true,write:false,minify:!draft,legalComments:'none'})
const bundle=await build({define:{ATLAS_DECODER:JSON.stringify(worker.outputFiles[0].text)},entryPoints:[path.join(dir,'main.js')],target:'es2022',platform:'browser',format:'iife',bundle:true,write:false,minify:!draft,legalComments:'none'})
const css=(await Promise.all(['style.css','plate.css'].map(f=>fs.readFile(path.join(dir,f),'utf-8')))).join('\n')
const text=(await fs.readFile(path.join(dir,'index.html'),'utf-8'))
    .replace('/*STYLE*/',()=>css)
    .replace('/*LICENSES*/',()=>licenses.join('\n\n').replaceAll('-->','-- >'))
    .replace('/*SCRIPT*/',()=>bundle.outputFiles[0].text.replaceAll('</script','<\\/script'))
const stat=await fs.stat(path.join(out,'Atlas/catalogue.js'))
if(!stat.size)throw new Error('Build viewer/media.py before packaging the interface')
if(!draft&&!await fs.stat(path.join(out,'Atlas/radiance.js')).then(v=>v.size,()=>0)){
  throw new Error('Select a copy of the Light edition with ATLAS_DIR, or bundle the traced light fields first.')
}
await fs.writeFile(path.join(out,'Explore A380.html'),text)
console.log(path.join(out,'Explore A380.html'),text.length)
