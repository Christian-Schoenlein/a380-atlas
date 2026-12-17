import {inflateSync,deflateSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {profile} from '../../viewer/skyway/stream/profile.mjs'

// Preserve the original meshopt streams byte-for-byte; only the outer
// packet boundaries and their zlib compression change. Repeated meshes
// remain shared across all views including uncatalogued free movement.
export async function repack(data,photos,panos,meta,load,save){
  const cameras=await profile(data,photos,panos,meta)
  const refs=new Map(data.blocks.map(k=>[k,[]]))
  const records=new Map()
  for(const [id,m] of data.meshes.entries())for(const lod of ['h','l']){
    const source=m[lod+'f']
    if(!source)continue
    let bytes=0,ambient=0
    for(const primitive of m[lod]){
      bytes+=primitive[5]+primitive[6]
      ambient+=2*primitive[2]
      for(const row of primitive[8]||[])bytes+=row[0]
    }
    const key=id+lod
    const record={key,source,bytes,ambient,hits:new Set()}
    refs.get(source[0]).push(record)
    records.set(key,record)
  }

  for(const [key,items] of refs){
    const geometry=inflateSync(await load(key)),ao=inflateSync(await load('ao-'+key))
    let i=0,j=0
    for(const part of items.sort((a,b)=>a.source[1]-b.source[1])){
      assert.equal(i,part.source[1],key)
      part.content=geometry.subarray(i,i+=part.bytes)
      part.ao=ao.subarray(j,j+=part.ambient)
    }
    assert.equal(i,geometry.length,key)
    assert.equal(j,ao.length,key)
  }

  const order=new Set(['02-01','25-21','24-01','27-01','43-01','50-01','48-01','45-01','71A','10A',...cameras.keys()])
  let rank=0
  for(const id of order){
    for(const part of cameras.get(id)||[])records.get(part).hits.add(rank)
    rank++
  }
  // Sorting by view membership gives contiguous runs for frequently shared
  // parts. Avoid joining two substantial but disjoint runs just to fill a bin.
  const sorted=[...records.values()]
  for(const part of sorted)part.order=Array.from(part.hits)
  sorted.sort((a,b)=>{
    const n=Math.min(a.order.length,b.order.length)
    for(let i=0;i<n;i++)if(a.order[i]!==b.order[i])return a.order[i]-b.order[i]
    return b.order.length-a.order.length
  })
  const blocks=[],lengths=new Map()
  let group=[],size=0
  async function flush(){
    if(!group.length)return
    const key='mesh-'+blocks.length
    let offset=0
    for(const record of group){
      record.source[0]=key
      record.source[1]=offset
      offset+=record.content.byteLength
    }
    const raw=Buffer.concat(group.map(r=>r.content)),ao=Buffer.concat(group.map(r=>r.ao))
    const packed=deflateSync(raw,{level:6})
    const meta=Buffer.alloc(12)
    meta.writeUInt32LE(packed.length,0)
    meta.writeUInt32LE(raw.length,4)
    meta.writeUInt32LE(ao.length,8)
    const result=Buffer.concat([meta,packed,deflateSync(ao,{level:8})])
    lengths.set(key,result.length)
    await save(key+'.bin',result)
    blocks.push(key)
    size=0;group=[]
  }
  for(const part of sorted){
    const n=part.bytes+part.ambient
    if(group.length){
      const first=group[0]
      let overlap=0
      for(const id of part.hits)if(first.hits.has(id))overlap++
      const similarity=overlap/Math.max(part.hits.size,first.hits.size)
      if(size+n>2050000||size>90000&&similarity<.28||size>550000&&similarity<.68)await flush()
    }
    group.push(part)
    size+=n
  }
  await flush()
  data.blocks=blocks
  for(const id of ['02-01','25-21','71A','10A','45-01','48-01','37-01','06-02','43-01','10-01']){
    const use=cameras.get(id)
    const files=new Set([...use].map(key=>records.get(key).source[0]))
    console.log(id,files.size,'packets',[...files].reduce((n,k)=>n+lengths.get(k),0),'bytes')
  }
  console.log('Repacked',records.size,'mesh levels into',blocks.length,'blocks')
}
