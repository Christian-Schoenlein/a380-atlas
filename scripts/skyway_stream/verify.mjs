// Exhaustive byte checks for a packed edition. Independent of rendering.
import fs from 'node:fs/promises'
import path from 'node:path'
import {fileURLToPath} from 'node:url'
import {inflateSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {readTracks} from '../../viewer/skyway/stream/tracks.mjs'

const root=fileURLToPath(new URL('../..',import.meta.url))
const edition=path.resolve(process.argv[2]||path.join(root,'output/A380 Light'))
const src=path.join(edition,'Atlas')
const web=path.join(path.resolve(process.argv[3]||path.join(root,'build/skyway/stream/Atlas')),'stream')
const remaining=new Set(await fs.readdir(web))
const input=new Set((await fs.readdir(src)).filter(k=>k.endsWith('.js')).map(v=>v.slice(0,-3)))
const n=input.size,m=remaining.size
const sum=b=>createHash('sha256').update(b).digest('hex')
const paths=[]
async function file(name){
  assert(remaining.delete(name),name)
  const data=await fs.readFile(path.join(web,name))
  paths.push([name,sum(data)])
  return data
}
async function source(key){
  assert(input.delete(key),key)
  const raw=await fs.readFile(path.join(src,key+'.js'))
  paths.push([key+'.js',sum(raw)])
  if(['catalogue','photos','panoramas'].includes(key))return JSON.parse(raw.toString().split(/=(.*)/s)[1])
  const start=raw.indexOf('","')+3
  return Buffer.from(raw.toString('latin1',start,raw.indexOf(34,start)),'base64')
}
const {data,images,photos,panos}=JSON.parse(inflateSync(await file('catalogue.bin')))
const raw=JSON.parse(inflateSync(Buffer.from(await source('catalogue'),'base64')))
const stills=await source('photos')
assert.deepEqual(panos,await source('panoramas'))
for(const [a,b] of [...Object.keys(photos).map(k=>[stills[k],photos[k]]),...data.motion.shots.map((v,i)=>[raw.motion.shots[i],v])]){
  assert((await file(path.basename(b.thumb))).equals(Buffer.from(a.thumb.split(',')[1],'base64')))
  a.thumb=b.thumb
}
assert.deepEqual(stills,photos)
let values=0
for(const [name,tracks] of Object.entries({
  motion:raw.motion.tracks.map(t=>t.flat()),travel:raw.travel.tracks,departure:raw.departure.rails,
  workshop:raw.workshop.nodes.filter(n=>n.track).map(n=>n.track)
})){
  const decoded=readTracks(inflateSync(await file('track-'+name+'.bin')))
  assert.equal(decoded.length,tracks.length)
  for(const [i,t] of tracks.entries()){
    assert.equal(decoded[i].length,t.length)
    for(let j=0;j<t.length;j++)if(decoded[i][j]!==t[j])throw Error(name+' sample '+i+'/'+j)
    values+=t.length
  }
}
delete raw.motion.tracks;delete raw.travel.tracks;delete raw.departure.rails
for(const node of raw.workshop.nodes)if(node.track){delete node.track;node.animated=true}
assert(inflateSync(await file('samples.bin')).equals(Buffer.from(raw.departure.values,'base64')))
delete raw.departure.values

async function fingerprints(catalogue,packed){
  const files=new Map(catalogue.blocks.map(k=>[k,[]]))
  for(const [i,mesh] of catalogue.meshes.entries())for(const level of ['h','l']){
    const ref=mesh[level+'f']
    if(!ref)continue
    files.get(ref[0]).push({id:i+level,start:ref[1],ao:mesh[level].reduce((n,p)=>n+2*p[2],0)})
    delete mesh[level+'f']
  }
  const hashes=new Map()
  for(const [key,list] of files){
    let vertex,shade
    if(packed){
      const packet=await file(key+'.bin')
      const at=12+packet.readUInt32LE(0)
      vertex=inflateSync(packet.subarray(12,at))
      shade=inflateSync(packet.subarray(at))
      assert.equal(vertex.length,packet.readUInt32LE(4))
      assert.equal(shade.length,packet.readUInt32LE(8))
    }else{
      vertex=inflateSync(await source(key))
      shade=inflateSync(await source('ao-'+key))
    }
    let off=0
    list.sort((a,b)=>a.start-b.start)
    for(const [j,item] of list.entries()){
      hashes.set(item.id,[sum(vertex.subarray(item.start,list[j+1]?.start)),sum(shade.subarray(off,off+=item.ao))])
    }
    assert.equal(off,shade.length)
  }
  return hashes
}
const original=await fingerprints(raw,false),compressed=await fingerprints(data,true)
assert.deepEqual(compressed,original)
const rig=JSON.parse(inflateSync(await source('radiance')))
const lighting=JSON.parse(inflateSync(await file('radiance.bin')))
assert.deepEqual(lighting.ambient,data.blocks)
rig.ambient=data.blocks
// JSON.stringify normalizes negative zero. Compare numeric JSON values.
assert.deepEqual(lighting,JSON.parse(JSON.stringify(rig)))
raw.blocks=data.blocks
assert.deepEqual(data,JSON.parse(JSON.stringify(raw)))
for(const key of input){
  const bytes=images[key]?.startsWith('Panoramas/')?await fs.readFile(path.join(edition,images[key])):
    await file(images[key]?path.basename(images[key]):key+'.bin')
  assert(bytes.equals(await source(key)),key)
}
assert(!remaining.size,[...remaining].join(','))
console.log({n,m,meshes:compressed.size,values,sha256:sum(JSON.stringify(paths.sort()))})
