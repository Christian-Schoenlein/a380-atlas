import fs from 'node:fs/promises'
import path from 'node:path'
import {inflateSync,deflateSync} from 'node:zlib'
import {createHash} from 'node:crypto'

// Blender adds a comment for every render stamp, including the path of
// the editable scene. Keep JFIF, ICC and the entropy-coded data untouched.
export function cleanJPEG(bytes){
  if(bytes.readUInt16BE()!==0xffd8)throw Error('Missing JPEG header')
  const parts=[bytes.subarray(0,2)]
  let i=2
  while(i<bytes.length){
    if(bytes[i]!==255)throw Error('Invalid JPEG marker')
    let j=i+1
    while(bytes[j]===255)j++
    const code=bytes[j]
    if(code===0xda)return Buffer.concat([...parts,bytes.subarray(i)])
    const size=bytes.readUInt16BE(j+1),end=j+1+size
    if(size<2||end>bytes.length)throw Error('Truncated JPEG segment')
    if(![0xe1,0xec,0xed,0xfe].includes(code))parts.push(bytes.subarray(i,end))
    i=end
  }
  throw Error('Missing JPEG scan')
}

export async function publishPrints(folder){
  const filename=path.join(folder,'cinema/index.json')
  const index=JSON.parse(await fs.readFile(filename,'utf8'))
  const prints=new Set()
  const catalogue=path.join(folder,'Atlas/stream/catalogue.bin')
  const book=JSON.parse(inflateSync(await fs.readFile(catalogue)))
  // Cabin displays with different wrap rules can use identical encoded
  // pixels. Point their separate materials at the same HTTP resource.
  const art=new Map()
  for(const [key,file] of Object.entries(book.images)){
    if(!/^art-\d+(-s)?$/.test(key))continue
    const sha=createHash('sha256').update(await fs.readFile(path.join(folder,file))).digest('hex')
    if(!art.has(sha))art.set(sha,file)
    else book.images[key]=art.get(sha)
  }
  for(const entry of index.gallery){
    if(!entry.print)continue
    if(!/^4K\/[^/]+\.png$/.test(entry.print))throw Error('Invalid gallery path')
    const photo=book.photos[entry.id]
    if(photo?.print!==entry.print)throw Error('Different 4K targets at '+entry.id)
    photo.print=entry.print=entry.print.replace(/\.png$/,'.webp')
    await fs.access(path.join(folder,entry.print))
    prints.add(entry.print)
  }
  if(prints.size!==(await fs.readdir(path.join(folder,'4K'))).length)throw Error('Unlinked print')
  await fs.writeFile(filename,JSON.stringify(index))
  await fs.writeFile(catalogue,deflateSync(JSON.stringify(book),{level:9}))
}

// The optional dense/ tree contains only smaller zlib streams. Check the
// source and replacement so a bake can never outlive a change of aircraft.
export async function compressedFiles(base){
  const manifest=path.join(base,'verified.json')
  const rows=JSON.parse(await fs.readFile(manifest,'utf8').catch(error=>{
    if(error.code!=='ENOENT')throw error
    return '{}'
  }))
  const sha=async file=>createHash('sha256').update(await fs.readFile(file)).digest('hex')
  return async (name,src)=>{
    const row=rows[name]
    if(!row)return src
    if(!/^Atlas\/(stream|transfer)\/[a-zA-Z0-9._-]+\.bin$/.test(name))throw Error('Unexpected compression target '+name)
    const packed=path.join(base,name)
    const [original,compact]=await Promise.all([sha(src),sha(packed)])
    if(row[0]!==original||row[1]!==compact)throw Error('Stale compressed data for '+name)
    return packed
  }
}
