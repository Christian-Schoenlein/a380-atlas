// Run from the repository root after scripts/skyway_stream has generated
// the direct packets. Each group can be built independently on the bake host.
import {readFileSync as read, writeFileSync as write, mkdirSync, readdirSync} from 'node:fs'
import {deflateSync,inflateSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {Worker,isMainThread,workerData,parentPort} from 'node:worker_threads'
import {transform} from '../../viewer/skyway/transfer/codec.mjs'
import {restore} from '../../viewer/skyway/transfer/restore.mjs'

const dir='build/skyway/stream/Atlas/stream/',out='build/skyway/transfer/Atlas/transfer/'
const meta=JSON.parse(inflateSync(read(dir+'radiance.bin')))
const get=key=>read(dir+key+'.bin')
const compressed=data=>deflateSync(data,{level:7})

function study(raw,m){
  // Sample several tiles across each plane before choosing the predictor.
  const n=m.n,planes=18+2*m.sources,tile=65536
  assert.ok(planes<=31)
  let plain=14,diffs=0
  const head=raw.length-planes*n
  const ordered=transform(Buffer.from(raw),['study',n,m.countBytes||1,planes,0,plain],false)
  const cost=x=>deflateSync(x,{level:3}).length
  for(let p=0;p<planes;p++){
    if(plain&(1<<p))continue
    let direct=0,sorted=0,predicted=0
    for(const fraction of [.1,.35,.6,.85]){
      const at=head+p*n+Math.floor(n*fraction/tile)*tile
      const end=Math.min(head+(p+1)*n,at+tile)
      const part=ordered.subarray(at,end)
      direct+=cost(raw.subarray(at,end))
      sorted+=cost(part)
      const d=Buffer.from(part)
      for(let j=1;j<d.length;j++)d[j]-=part[j-1]
      predicted+=cost(d)
    }
    if(direct<=1.015*Math.min(sorted,predicted))plain|=1<<p
    else if(predicted<.98*sorted)diffs|=1<<p
  }
  return ['study',n,m.countBytes||1,planes,diffs,plain]
}

async function group(keys){
  const first=keys[0],source=inflateSync(get(first))
  let recipe
  if(first==='travel-light')recipe=['travel',meta.travelLight.n]
  else if(first.startsWith('exhibit-detail-'))recipe=study(source,meta.studies[first.slice(15)])
  else if(first.startsWith('cabin-detail-'))recipe=['rgb',source.length/7]
  else recipe=['rgb',source.length/12,meta.volumes[first.slice(6)].size[0]]
  assert.ok(Number.isInteger(recipe[1]))
  const baseBytes=compressed(transform(Buffer.from(source),recipe,false))
  const rows=[]
  for(const key of keys){
    const original=get(key)
    const raw=key===first?source:inflateSync(original)
    assert.equal(raw.length,source.length)
    let bytes=baseBytes,patch=null
    if(key!==first){
      const diff=Buffer.from(raw)
      for(let i=0;i<diff.length;i++)diff[i]-=source[i]
      patch=compressed(diff)
      // Do not pay a cold transfer penalty to create a warm cache hit.
      if(bytes.length+patch.length>original.length||!rows[0].entry){
        bytes=compressed(transform(Buffer.from(raw),recipe,false))
        patch=null
      }
    }
    const cold=bytes.length+(patch?.length||0)
    const row={key,direct:original.length,cold,stored:(patch||bytes).length}
    if(patch||cold<.92*original.length){
      const restored=await restore({bytes,length:raw.length,transport:{recipe,patch}})
      assert.ok(raw.equals(restored),'Reconstruction failed for '+key)
      row.entry=patch?{base:first,size:patch.length}:{recipe,size:bytes.length}
      write(out+key+'.bin',patch||bytes)
    }
    rows.push(row)
  }
  return rows
}

if(!isMainThread){
  for(const keys of workerData)parentPort.postMessage(await group(keys))
}else{
  assert.equal(process.argv.length,2,'Always build the complete index')
  const keys=readdirSync(dir).map(f=>f.replace(/\.bin$/,'')).filter(k=>
    /^(travel-light|exhibit-detail-.+|cabin-(detail-)?(01|27|46|47|19)(-\d+)?)$/.test(k))
  const groups=keys.map(k=>{
    if(!k.startsWith('cabin-'))return [k]
    const variants={'01':['24','25'],'46':['bed24','bed25']}[k.match(/^cabin-(?:detail-)?(\d+)/)[1]]
    return [k,...(variants||[]).map(v=>k.replace(/^(cabin-(?:detail-)?)\d+/,(_,prefix)=>prefix+v))]
  })
  assert.ok(groups.length)
  mkdirSync(out,{recursive:true})
  const jobs=Math.min(Number(process.env.JOBS||1),groups.length)
  assert.ok(Number.isInteger(jobs)&&jobs>=1,'Invalid JOBS')
  const rows=[]
  await Promise.all(Array.from({length:jobs},(_,i)=>new Promise((resolve,reject)=>{
    const worker=new Worker(new URL(import.meta.url),{workerData:groups.filter((_,j)=>j%jobs===i)})
    worker.on('message',list=>{
      for(const row of list){
        console.log(JSON.stringify(row))
        rows.push(row)
      }
    })
    worker.on('error',reject)
    worker.on('exit',code=>code?reject(Error('Job failed '+code)):resolve())
  })))
  assert.equal(rows.length,groups.flat().length)
  rows.sort((a,b)=>a.key.localeCompare(b.key))
  const index=Object.fromEntries(rows.filter(r=>r.entry).map(r=>[r.key,r.entry]))
  write(out+'index.json',JSON.stringify(index))
}
