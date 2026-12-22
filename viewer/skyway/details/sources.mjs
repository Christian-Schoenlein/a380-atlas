// The light bake merges objects into draw calls. Preserve the association
// with Atlas items in a small build-only map, outside the browser payload.
import {createHash} from 'node:crypto'
import {readFile,writeFile} from 'node:fs/promises'
import path from 'node:path'
import {inflateSync} from 'node:zlib'
import {ready,unpack} from '../../decode.js'

const mapURL=new URL('./sources.json',import.meta.url)
const digest=bytes=>createHash('sha256').update(bytes).digest('hex')
const shots=['engine','cockpit','aisle','galley','cargo','crew','washroom','cabin']

export function sourceRuns(rows,remap,count){
  const ids=new Int32Array(count).fill(-2)
  for(const {m,base} of rows){
    if(m.id===undefined&&m.v!==8)throw Error('Missing item ID on a camera mesh')
    for(let i=0;i<m.v;i++){
      const to=remap[base+i]
      if(to<count)ids[to]=m.id??-1 // unlit backing behind wall seams
    }
  }
  const spans=[]
  for(let i=0;i<ids.length;i++){
    if(ids[i]===-2)throw Error('Camera vertex has no source')
    if(ids[i]!==ids[i-1])spans.push([ids[i],1])
    else spans.at(-1)[1]++
  }
  return spans
}

export function recordSources(folder,name,parts,mesh){
  return writeFile(path.join(folder,name+'.sources.json'),JSON.stringify({bake:digest(mesh),parts}))
}

// Hash both levels of the actual geometry used by Walk. Ignore packet
// boundaries, unrelated objects and their independently streamed lighting.
function aircraftSource(stream,{items,meshes},archive=false){
  const packets=new Map(),hashes=new Map()
  async function packet(name){
    const bytes=await readFile(path.join(stream,name+'.bin'))
    return inflateSync(archive?bytes:bytes.subarray(12,12+bytes.readUInt32LE(0)))
  }
  async function geometry(mesh){
    const hash=createHash('sha256')
    for(const level of ['l','h']){
      const primitives=mesh[level]
      if(!primitives)continue
      const [file,start]=mesh[level+'f']
      if(!packets.has(file))packets.set(file,await packet(file))
      const bytes=packets.get(file)
      let end=start
      for(const [,,,,,vs,is,,shapes] of primitives){
        end+=vs+is
        for(const [size] of shapes||[])end+=size
      }
      if(end>bytes.length)throw Error('Truncated Atlas mesh '+file)
      hash.update(level+JSON.stringify(primitives)).update(bytes.subarray(start,end))
    }
    return hash.digest()
  }
  async function fingerprint(parts){
    const ids=new Set(parts.flat().map(([id])=>id))
    const hash=createHash('sha256')
    for(const id of ids){
      if(id<0)continue
      const item=items[id]
      if(!hashes.has(item.mesh))hashes.set(item.mesh,await geometry(meshes[item.mesh]))
      hash.update(JSON.stringify([id,item.name,item.matrix])).update(hashes.get(item.mesh))
    }
    return hash.digest('hex')
  }
  // Keep the exact same triangle order and local coordinates as Walk.
  // Replaying a replacement may reveal surfaces removed by the old crop.
  function geometryFor(id,level){
    const mesh=meshes[items[id].mesh],[file,start]=mesh[level+'f']
    return unpack(packets.get(file),start,mesh[level])
  }
  return {fingerprint,geometryFor}
}

export async function surveys(target,record=false){
  await ready
  const stream=path.join(target,'Atlas/stream')
  const {data}=JSON.parse(inflateSync(await readFile(path.join(stream,'catalogue.bin'))))
  const {fingerprint,geometryFor}=aircraftSource(stream,data)
  // When recording, hash the original export that fed the lighting pass,
  // then independently verify the repacketised browser stream against it.
  const original=record&&aircraftSource('build/web',JSON.parse(await readFile('build/web/manifest.json')),true)
  const map=record?{}:JSON.parse(await readFile(mapURL))
  const views=[]
  for(const name of shots){
    if(record){
      const folder=name==='aisle'?'v4-aisle':['galley','washroom'].includes(name)?'v4-service':'details'
      map[name]=JSON.parse(await readFile(path.join('qa/skyway',folder,name+'.sources.json')))
      map[name].aircraft=await original.fingerprint(map[name].parts)
    }
    const {parts,bake,aircraft}=map[name]
    const bytes=await readFile(path.join(target,'details',name+'.mesh'))
    if(digest(bytes)!==bake||await fingerprint(parts)!==aircraft)
      throw Error('Stale '+name+' camera bake. Repack this view and refresh details/sources.json (see details/README.md).')
    views.push({name,parts,bytes})
  }
  if(record){
    const rows=shots.map(name=>{
      const {bake,aircraft,parts}=map[name]
      const ranges=parts.map(list=>'      '+JSON.stringify(list)).join(',\n')
      return '  "'+name+'": {\n    "bake": "'+bake+'",\n    "aircraft": "'+aircraft+'",\n    "parts": [\n'+ranges+'\n    ]\n  }'
    })
    await writeFile(mapURL,'{\n'+rows.join(',\n')+'\n}\n')
  }
  return {views,data,geometryFor}
}

if(import.meta.main)await surveys(process.env.FOLDER||'build/skyway',process.argv.includes('--record'))
