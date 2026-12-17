import {unfold} from '../unfold.js'
import {study} from './stream/columns.mjs'
import {inflateSync} from 'node:zlib'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import path from 'node:path'

const read=k=>fs.readFile(path.join('build/skyway/Atlas/stream',k+'.bin'))
const {studies}=JSON.parse(inflateSync(await read('radiance')))
let checked=0,total=0,cost=0,before=0,after=0
for(const [key,{grid:[x,y,z],n,sources,countBytes=1}] of Object.entries(studies)){
  if(!sources)continue
  const cols=x*y+y*z+z*x
  const size=[cols,n,4096,sources,countBytes],planes=Math.ceil((18+2*sources)/8),base=planes*n
  const bytes=await read('exhibit-detail-'+key)
  const ref=unfold({bytes,skip:0,kind:'study',size})
  const compact=study(inflateSync(bytes),size)
  assert(Buffer.from(ref.buffer,cols*8,base*8).equals(Buffer.from(compact.buffer,0,base*8)))
  for(let i=0;i<cols;i++){
    const header=4*(base+(i>>5))
    const mask=compact[header+2]|compact[header+3]<<16,bit=1<<(i&31)
    if((mask&bit)===0){
      if(ref[4*i+2]||ref[4*i+3])throw Error(key+' missing '+i)
      continue
    }
    let a=mask&(bit-1)
    a=a-((a>>>1)&0x55555555)
    a=(a&0x33333333)+((a>>>2)&0x33333333)
    a=(a+(a>>>4))&0x0f0f0f0f
    const row=(compact[header]+(compact[header+1]<<16)+(Math.imul(a,0x01010101)>>>24))*4
    if(compact[row+2]!==ref[4*i+2]||compact[row+3]!==ref[4*i+3]||
      compact[row]+(compact[row+1]<<16)!==ref[4*i]+(ref[4*i+1]<<16)-cols)throw Error(key+' index '+i)
  }
  total+=cols
  cost+=n
  before+=ref.byteLength
  after+=compact.byteLength
  checked++
  console.log(key,cols,n,Math.round((ref.byteLength-compact.byteLength)/1e5)/10)
}
console.log({checked,columns:total,samples:cost,before,after})
