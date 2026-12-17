// Extend either size of the still gallery with the embedded, rotatable model.
import fs from 'node:fs/promises'
import path from 'node:path'
import {fileURLToPath} from 'node:url'
import {deflateSync} from 'node:zlib'
import {build} from 'esbuild'
const dir=path.dirname(fileURLToPath(import.meta.url))
const root=path.dirname(dir)
process.chdir(root)
const online=process.argv.includes('--release')
const output=process.env.POCKET_OUT
if(output)await fs.mkdir(output,{recursive:true})
const bundle=await build({entryPoints:['viewer/pocket.js'],platform:'browser',format:'iife',bundle:true,target:'es2022',write:false,minify:true,legalComments:'none'})
const read=name=>fs.readFile(name,'utf-8')
const licenses=await Promise.all(['three/LICENSE','meshoptimizer/LICENSE.md','fflate/LICENSE'].map(q=>read('viewer/node_modules/'+q)))
const css=await read('viewer/pocket.css'), controls=await read('viewer/pocket.html')
// Generate the two inputs with scripts/pocket_light.py and scripts/display_agx.py.
const lighting=JSON.parse(await read('build/pocket-light/light.json'))
const lut=await fs.readFile('build/photometry/agx-32.bin')
if(lut.length!==32**3*3)throw Error('Expected the 32³ RGB AgX lookup')
lighting.agx=deflateSync(lut).toString('base64')
const lightBlock='<script type="application/json" id="lightData">'+JSON.stringify(lighting)+'</script>\n'
for(const compact of [false,true]){
 const source=compact?'qa/reveal/Inline.html':'output/Inside A380.html'
 const target=output?path.join(output,compact?'Orbit.html':'A380 Pocket.html'):compact?'qa/reveal/Orbit.html':online?'output/A380 Pocket.html':'build/pocket/Pocket.html'
 const geometry=await read(compact&&process.env.POCKET_COMPACT||'build/pocket/Aircraft.json')
 const fine=await read('build/pocket/Details.json')
 const block='<script type="application/json" id="detailData">'+fine.replaceAll('</','<\\/')+'</script>\n'+'<script type="application/json" id="modelData">'+geometry.replaceAll('</','<\\/')+'</script>\n'
 const js='<script>'+bundle.outputFiles[0].text.replaceAll('</script','<\\/script')+'</script>'
 let base=await read(source)
 if(compact&&output){
  // Inline the reveal gallery too. This copy can travel outside the build tree.
  for(const [,url] of base.matchAll(/<img [^>]*src="([^"]+\.jpg)"/g)){
   const image=await fs.readFile(path.join('qa/reveal',path.basename(url)))
   base=base.replaceAll(url,'data:image/jpeg;base64,'+image.toString('base64'))
  }
 }
 const text=base.replace('</style>',()=>css+'\n</style>')
  .replace('<figure>',()=>'<figure>\n'+controls)
  .replace('function picture(i,initial=false){','function picture(i,initial=false){document.dispatchEvent(new Event("atlasclose"));')
  .replace('</body>',()=>lightBlock+block+js+'\n<!--\n'+licenses.join('\n\n').replaceAll('-->','-- >')+'\n-->\n</body>')
  .replace('<title>Inside the A380-841','<title>A380 Pocket')
 if(!text.includes('dispatchEvent(new Event("atlasclose"))')||!text.includes('id="orbitFrame"'))throw new Error('Unrecognised gallery structure')
 await fs.writeFile(target,text)
 console.log(target,Buffer.byteLength(text),'bytes')
}
