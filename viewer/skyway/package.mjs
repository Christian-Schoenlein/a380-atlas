// Assemble a self-contained HTML edition. No dependency on symlinks, local
// files, APIs, URL rewrites or source assets outside of the published root.
import {cleanJPEG,publishPrints,compressedFiles} from './press.mjs'
import {omittedPaths} from './transfer/plugin.mjs'
import {parts,generated,terrain,work} from './assets.mjs'
import {floorIndex,cellMasks} from './stream/floor-index.mjs'
import {takes} from './flight/choices.js'
import {flightDeckAudio} from './cockpit/sounds.js'
import {fileURLToPath} from 'node:url'
import {inflateSync} from 'node:zlib'
import {createHash} from 'node:crypto'
import {createReadStream,constants} from 'node:fs'
import fs from 'node:fs/promises'
import path from 'node:path'

const repo=fileURLToPath(new URL('../..',import.meta.url))
process.chdir(repo)
const build=path.resolve('build')
const destination=path.resolve(process.argv[2]||'build/flight-site')
if(!destination.startsWith(build+path.sep)||destination.startsWith(work))throw Error('Use a new folder under build, outside the asset cache')
await fs.mkdir(destination)
// The release cache may also contain media used by earlier builds.
const ignored=new Set(['story/launch.mp4','story/vertical.mp4',
  'story/launch-climb.mp4','story/vertical-climb.mp4','story/positive-climb.m4a',
  ...omittedPaths(),'.DS_Store','air/orbit.jet','air/machinery.jet','air/air-worker.js','air/print-worker.js','Atlas/Cutaway/map.js','Atlas/transfer/index.json','Atlas/stream/samples.bin','Atlas/transfer/travel-light.bin'])
const smallFile=await compressedFiles(path.join(work,'press/dense'))
// Stack the upper stair correction over the earlier M1 correction. Only
// substitute files that already exist in the book. Never ship work files.
const revised=new Map()
for(const [folder,photos,prints] of [['landing',16,4],['landing-6',26,7]]){
  const overlay=path.join(work,folder,'site')
  const names=(await fs.readdir(overlay,{recursive:true,withFileTypes:true}))
    .filter(e=>e.isFile()&&!e.name.startsWith('.'))
    .map(e=>path.relative(overlay,path.join(e.parentPath,e.name)))
  for(const [prefix,count] of [['Gallery/',photos],['cinema/thumb/',photos],['Atlas/stream/',photos],['4K/',prints],
    ['Panoramas/',3],['line/',photos+1],['decks/',3],['A380 - Cabin walk.mp4',1]]){
    if(names.filter(name=>name.startsWith(prefix)).length!==count)throw Error('Incomplete '+folder+': '+prefix)
  }
  for(const name of names)revised.set(name,path.join(overlay,name))
}
const copy=async(src,name)=>{
  if(ignored.has(name)||path.basename(name).startsWith('.'))return
  // The destination build derives these from its own verified Atlas
  // stream. Never copy a previous revision from the working cache.
  if(/^details\/(?:shots\.json|[a-z]+-[0-9a-f]{12}\.(?:mesh|bin))$/.test(name))return
  const to=path.join(destination,name)
  if(revised.has(name)){src=revised.get(name);revised.delete(name)}
  const stat=await fs.lstat(src)
  if(stat.isDirectory()){
    await fs.mkdir(to,{recursive:true})
    for(const entry of await fs.readdir(src))await copy(path.join(src,entry),name+'/'+entry)
  }else if(stat.isFile()){
    if(!stat.size)throw Error('Empty asset: '+name)
    if(name.endsWith('.jpg'))await fs.writeFile(to,cleanJPEG(await fs.readFile(src)),{flag:'wx'})
    else await fs.copyFile(await smallFile(name,src),to,constants.COPYFILE_FICLONE|constants.COPYFILE_EXCL)
    await fs.utimes(to,stat.atime,stat.mtime)
  }else throw Error('Unexpected non-file '+src)
}
for(const [dir,src] of Object.entries(parts))await copy(dir==='4K'?path.join(work,'press/4K'):src,dir)
for(const name of generated)await copy(path.join(work,name),name)
if(revised.size)throw Error('Unmatched lobby material: '+[...revised.keys()])
await publishPrints(destination)
process.env.FOLDER=destination
for(const key of ['PROOF','RUSHES','DEBUG','TEST'])delete process.env[key]
await import('./build.mjs')
const required=new Set(['index.html','app.js','ui.css','model.html','model.js','model.css','air/air-worker.js','air/print-worker.js',
  flightDeckAudio,'air/world.webp','air/horizon.webp','air/sky-1.webp','air/sky-2.webp','air/sky-3.webp','air/tail.bin',
  'air/sky.webp','air/clouds.webp','air/midnight.webp','air/storm.webp',...terrain.map(name=>'air/'+name),
  ...['clouds','polar','storm','alpenglow','sunshower','eclipse'].map(name=>'air/'+name+'-card.webp'),
  'air/panes.bin','air/panels.bin','air/wash.bin','air/cruise.jet','air/bank.jet','air/far.jet','air/ribs.jet','decks/decks-worker.js','details/decoder.js','find.bin','share.jpg',
  'line/through/walk-0.webp','line/through/sit-71A.webp','line/through/bed-1A.webp','sections/silhouettes.bin',
  'details/aisle.mesh','details/aisle-0.webp','details/aisle-1.webp','details/aisle-2.webp',
  'details/galley.mesh','details/galley-0.webp','details/washroom.mesh','details/washroom-0.webp',
  'details/cargo.mesh','details/crew.mesh','details/cargo-0.webp','details/crew-0.webp',
  'dawn/rooms.bin','dawn/route.bin','dawn/corridor/plan.bin','dawn/aisle.bin','dawn/freewalk.bin','dawn/carriage.bin','dawn/wing-pose.bin','dawn/wing-finish.bin','touch.png','Notices.txt','References.txt','Atlas/stream/catalogue.bin','pdf/A380 Atlas.pdf'])
const shots=JSON.parse(await fs.readFile(path.join(destination,'details/shots.json')))
required.add('details/shots.json')
for(const name of Object.values(shots))required.add('details/'+name)
const meshCount=8+Object.values(shots).filter(name=>name.endsWith('.mesh')).length
for(const name of ['takes.html','takes.js','takes.css'])required.add(name)
for(const name of ['behind-the-build.html','story.js','story.css','trailer-rotation-en.vtt','trailer-rotation-de.vtt',
  'story/launch-rotation.mp4','story/vertical-rotation.mp4','story/rotation-opening.m4a','story/rotation.m4a','story/wire.bin','story/hero.webp','story/station.webp'])required.add(name)
for(const i of takes.keys())required.add('takes/'+i+'.mp4')
for(const name of ['track-1.m4a','track-2.m4a','track-3.m4a','cover-1.webp','cover-2.webp','cover-3.webp',
  'alps.webp','globe.webp','tail.webp','down.webp','forward.webp',
  'flight.mp4','assembly.mp4','departure.mp4','motion.mp4','walk.mp4'])required.add('entertainment/'+name)
for(const name of ['afternoon','afternoon-airfield','afternoon-carbon','afternoon-mist','cruise','twilight','night',
  'response-agx','response-high'])required.add('dawn/lighting/'+name+'.bin')
for(const scene of ['01','19','22','24','25','27'])required.add('dawn/bounce-'+scene+'.bin')
for(const layer of ['sun','light']){
  for(const suffix of ['','-19','-22','-48'])required.add('dawn/apron-'+layer+suffix+'.jpg')
}
for(const layer of ['stand','noise'])required.add('dawn/apron-'+layer+'.jpg')
const {gallery}=JSON.parse(await fs.readFile(path.join(destination,'cinema/index.json'),'utf8'))
if(new Set(gallery.map(row=>row.id)).size!==485)throw Error('Missing cameras')
for(const shot of gallery)required.add('line/'+shot.id+'.webp')
const guide=await fs.readFile(path.join(destination,'dawn/corridor/plan.bin'))
const plan=inflateSync(guide.subarray(4))
const [version,last,stride,packets,steps,sizes,,,batch]=JSON.parse(plan)
if(guide.readUInt32LE()!==plan.length||version!==1||last!==2300||!stride||!packets.length||batch!==32||
   packets.length!==sizes.length||steps.some(step=>step.some(i=>!packets[i])))
  throw Error('Invalid guided walk')
const walk=await fs.readFile(path.join(destination,'dawn/freewalk.bin'))
const grid=floorIndex(inflateSync(walk.subarray(4)))
if(!grid||grid.p.byteLength!==walk.readUInt32LE()||grid.cells!==368||grid.stride!==batch*3)
  throw Error('Incomplete cabin visibility survey')
for(let i=8;i<8+2*grid.width*grid.rows;i++){
  if(grid.p[i]!==grid.p[i+1]&&!cellMasks(grid,i))throw Error('Invalid walk cell '+(i-8))
}
for(const [i,key] of packets.entries()){
  const file='dawn/corridor/'+key+'.bin'
  if((await fs.stat(path.join(destination,file))).size!==sizes[i])throw Error('Incomplete file: '+file)
  required.add(file)
}
const [moving]=JSON.parse(inflateSync(await fs.readFile(path.join(destination,'dawn/horizon/view.bin'))))
if(!moving.length)throw Error('Missing distance geometry')
for(const key of moving)required.add('dawn/horizon/'+key+'.bin')
const all=await fs.readdir(destination,{recursive:true,withFileTypes:true})
const digest=[]
const counts={}
let total=0
for(const entry of all){
  if(entry.isDirectory())continue
  if(!entry.isFile())throw Error('Nonstatic file: '+entry.name)
  const file=path.join(entry.parentPath,entry.name)
  const rel=path.relative(destination,file)
  const ext=path.extname(file)
  const {size,mode,nlink}=await fs.stat(file)
  if(nlink!==1)throw Error('Shared inode in export: '+rel)
  if((mode&0o777)!==0o644)await fs.chmod(file,0o644)
  total+=size
  counts[ext]=(counts[ext]||0)+1
  if(['.txt','.json','.html','.css','.js','.svg','.vtt'].includes(ext)){
    const text=await fs.readFile(file,'utf8')
    if(/(?:\/Users\/|\/home\/[a-z0-9._-]+\/|\.ts\.net\b|flightQA|modelQA|a380\.test)/i.test(text))
      throw Error('Development reference: '+rel)
  }
  if(/\.(?:html|css|js|js\.LEGAL\.txt|txt|svg|json|bin|jet|dem|mesh|png|jpg|webp|mp4|m4a|flac|pdf|wasm|vtt)$/.test(rel)===false)
    throw Error('Unexpected file in static build: '+rel)
  required.delete(rel)
  const hash=createHash('sha256')
  let tail=Buffer.alloc(0)
  const local=['/Users/','/home/','.ts.net','/private/var/folders/']
  for await(const buf of createReadStream(file,{highWaterMark:1<<20})){
    hash.update(buf)
    const prefix=Buffer.concat([tail,buf.subarray(0,64)])
    if(local.some(ref=>buf.includes(ref)||prefix.includes(ref)))throw Error('Local path in '+rel)
    tail=buf.subarray(-64)
  }
  digest.push(hash.digest('hex')+'  '+rel)
}
if(required.size)throw Error('Incomplete output: '+[...required])
if(counts['.mp4']!==11+takes.length||counts['.vtt']!==2||counts['.m4a']!==5||counts['.flac']!==1||counts['.pdf']!==2||counts['.mesh']!==meshCount||counts['.jet']!==4||counts['.dem']!==1)throw Error('Missing media')
const manifest=digest.sort().join('\n')+'\n'
await fs.writeFile(destination+'.sha256',manifest)
console.log(JSON.stringify({total,counts,files:digest.length,hash:createHash('sha256').update(manifest).digest('hex')},null,2))
