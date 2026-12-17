import {readFileSync as read} from 'node:fs'
import {createHash} from 'node:crypto'
import {inflateSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {restore} from '../../viewer/skyway/transfer/restore.mjs'

const stream='build/skyway/stream/Atlas/stream/',transfer='build/skyway/transfer/Atlas/transfer/'
const index=JSON.parse(read(transfer+'index.json'))
const {lengths}=JSON.parse(inflateSync(read(stream+'catalogue.bin')))
const files=process.argv.slice(2)
if(!files.length)files.push(...Object.keys(index))
if(process.env.LOCAL)globalThis.DecompressionStream=undefined
const hash=data=>createHash('sha256').update(data).digest('hex')
const totals={}
for(const key of files){
  const original=read(stream+key+'.bin')
  const {base=key,size}=index[key]
  const bytes=read(transfer+base+'.bin')
  const patch=key===base?null:read(transfer+key+'.bin')
  const length=lengths[key],recipe=index[base].recipe
  assert.equal(bytes.length,index[base].size)
  assert.equal((patch||bytes).length,size)
  const raw=await restore({bytes,length,transport:{recipe,patch}})
  const source=inflateSync(original)
  assert.ok(source.equals(raw),key)
  const cold=bytes.length+(patch?.length||0)
  assert.ok(cold<=original.length)
  const group=key.startsWith('cabin-detail')?'tile':key.startsWith('cabin')?'cabin':recipe[0]
  const data=totals[group]??={count:0,patches:0,direct:0,stored:0,cold:0,raw:0}
  data.count++
  if(patch)data.patches++
  data.direct+=original.length;data.stored+=size;data.cold+=cold;data.raw+=length
  console.log(JSON.stringify({key,sha256:hash(raw),size,wire:hash(patch||bytes)}))
}
console.error(JSON.stringify(totals))
