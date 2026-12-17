// node scripts/skyway_stream/build.mjs [Light edition directory] [destination Atlas directory]
// Regenerate on a clean target when the edition changes. Never edit the offline viewer.
import {readFile,mkdir,readdir,writeFile,stat} from 'node:fs/promises'
import path from 'node:path'
import {fileURLToPath} from 'node:url'
import {deflateSync,inflateSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {repack} from './geometry.mjs'
import {readTracks} from '../../viewer/skyway/stream/tracks.mjs'

const root=fileURLToPath(new URL('../..',import.meta.url))
const edition=path.resolve(process.argv[2]||path.join(root,'output/A380 Light'))
const src=path.join(edition,'Atlas')
const out=path.join(path.resolve(process.argv[3]||path.join(root,'build/skyway/stream/Atlas')),'stream')
await mkdir(out,{recursive:true})
const input=new Set((await readdir(src)).filter(k=>k.endsWith('.js')).map(k=>k.slice(0,-3)))
const n=input.size
let before=0,after=0
const lengths={},images={}
async function read(key){
  assert(input.delete(key),'missing or duplicated '+key)
  const data=await readFile(path.join(src,key+'.js'))
  before+=data.length
  return data
}
async function load(key){
  const b=await read(key)
  const head='window.aircraftBlock("'+key+'","'
  assert.equal(b.subarray(0,head.length).toString(),head)
  const end=b.indexOf(34,head.length)
  assert(end>head.length&&b.length-end<8,key)
  return Buffer.from(b.toString('latin1',head.length,end),'base64')
}
async function save(name,bytes){
  after+=bytes.length
  const p=path.join(out,name)
  if((await stat(p).catch(()=>null))?.size===bytes.length&&(await readFile(p)).equals(bytes))return
  await writeFile(p,bytes)
}
async function json(key){
  const raw=(await read(key)).toString()
  return JSON.parse(raw.slice(raw.indexOf('=')+1).replace(/;?\s*$/,''))
}
const pack=raw=>deflateSync(raw,{level:9})
const data=JSON.parse(inflateSync(Buffer.from(await json('catalogue'),'base64')))
const photos=await json('photos'),panos=await json('panoramas')
async function tile(k,v){
  if(!v.thumb)return
  const prefix='data:image/webp;base64,'
  assert(v.thumb.startsWith(prefix),k)
  await save(k+'.webp',Buffer.from(v.thumb.slice(prefix.length),'base64'))
  v.thumb='Atlas/stream/'+k+'.webp'
}
for(const [k,v] of Object.entries(photos))await tile(k,v)
for(const [k,v] of data.motion.shots.entries())await tile('motion-'+k,v)

// Source decimal precision is fixed by the Blender exporter. Predict the
// next component using its two preceding samples, then encode the exact
// integer error. Check every reconstructed number against the original.
async function tracks(name,list,scale){
  const bytes=Buffer.alloc(10*list.reduce((n,[v])=>n+v.length+2,1))
  let end=0
  function put(n){
    while(n>=128){bytes[end++]=128|(n%128);n=Math.floor(n/128)}
    bytes[end++]=n
  }
  put(list.length)
  put(scale)
  for(const [values,width] of list){
    assert.equal(values.length%width,0)
    put(values.length)
    put(width)
    for(let i=0;i<width;i++){
      let last=0,slope=0
      for(let j=i;j<values.length;j+=width){
        const x=Math.round(values[j]*scale)
        const d=x-last-slope
        put(d<0?-2*d-1:2*d)
        slope=x-last
        last=x
      }
    }
  }
  const bytesUsed=bytes.subarray(0,end)
  const check=readTracks(bytesUsed)
  for(let i=0;i<list.length;i++){
    const [values]=list[i]
    for(let j=0;j<values.length;j++)if(check[i][j]!==values[j])throw Error('Precision loss in '+name+' '+i+'/'+j)
  }
  const file='track-'+name
  const encoded=pack(bytesUsed)
  lengths[file]=end
  console.log(file,list.length,encoded.length)
  await save(file+'.bin',encoded)
}
await tracks('motion',data.motion.tracks.map(t=>[t.flat(),t[0].length]),1e7)
delete data.motion.tracks
const nodes=data.workshop.nodes.filter(n=>n.track)
await tracks('workshop',nodes.map(n=>[n.track,11]),1e9)
for(const n of nodes){delete n.track;n.animated=true}
await tracks('travel',data.travel.tracks.map(t=>[t,10]),1e8)
delete data.travel.tracks
await tracks('departure',data.departure.rails.map(t=>[t,10]),1e9)
delete data.departure.rails
const samples=Buffer.from(data.departure.values,'base64')
delete data.departure.values
lengths.samples=samples.length
await save('samples.bin',pack(samples))

const meta=JSON.parse(inflateSync(await load('radiance')))
await repack(data,photos,panos,meta,load,save)
meta.ambient=data.blocks
const light=Buffer.from(JSON.stringify(meta))
lengths.radiance=light.length
await save('radiance.bin',pack(light))
for(const key of input){
  const b=await load(key)
  if(b.toString('ascii',0,4)==='RIFF'||b.readUInt16BE()===0xffd8){
    const type=b[0]===255?'jpg':'webp'
    if(key.startsWith('pano-')){
      const file='Panoramas/'+data.scenes['01'].cameras.find(c=>c.frame===+key.slice(-2)).name+'.jpg'
      assert(b.equals(await readFile(path.join(edition,file))),key)
      images[key]=file
      continue
    }
    images[key]='Atlas/stream/'+key+'.'+type
    await save(key+'.'+type,b)
  }else{
    // Four custom formats have a fixed-size uncompressed header.
    const head=key.startsWith('gloss-')?48:key.startsWith('panels-')?32:/^cabin-(reflect|fittings)-/.test(key)?4:0
    const raw=inflateSync(b.subarray(head))
    lengths[key]=raw.length
    await save(key+'.bin',b)
  }
}
const catalogue=pack(Buffer.from(JSON.stringify({data,photos,panos,lengths,images})))
await save('catalogue.bin',catalogue)
console.log({files:n,catalogue:catalogue.length,before,after})
