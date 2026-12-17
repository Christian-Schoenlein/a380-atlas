import fs from 'node:fs/promises'
import path from 'node:path'
import {inflateSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {unfold} from '../unfold.js'
import {carriage} from './stream/carriage.mjs'

const read=k=>fs.readFile(path.join('build/skyway',k+'.bin'))
const {travelLight:{grid:[x,y,z],countBytes,n,frames}}=JSON.parse(inflateSync(await read('Atlas/stream/radiance')))
const columns=x*y+x*z+y*z,start=columns+n
const bytes=await read('Atlas/stream/travel-light')
const packed=await read('dawn/carriage')
const size=[columns,n,4096,frames.length,countBytes]
const old=unfold({bytes,skip:0,kind:'travel',size})
const raw=inflateSync(packed.subarray(4))
assert.equal(raw.length,packed.readUInt32LE(0))
const next=carriage(raw,size)
assert.equal(next.length%(4096*4),0)
for(let i=0;i<columns*4;i++)if(old[i]!==next[i])throw Error('Missing column '+i)
for(let j=columns;j<start;j++){
  const at=j*4
  if(old[at]!==next[at]||old[at+1]!==next[at+1]||old[at+2]!== (next[at+2]&255))throw Error('Surface '+j)
  const track=next[at+3]|((next[at+2]>>>8)<<16)
  for(let k=0;k<frames.length;k++){
    const id=next[4*track+k]
    const colour=start*4+id*2,ref=(j+(1+(k>>1))*n)*4+(k&1)*2
    if(next[colour]!==old[ref]||next[colour+1]!==old[ref+1])throw Error('Light '+j+' '+k)
  }
}
console.log({columns,points:n,checks:n*frames.length,old:old.byteLength,current:next.byteLength})
