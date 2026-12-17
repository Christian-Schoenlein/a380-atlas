import {readFileSync as read} from 'node:fs'
import {createHash} from 'node:crypto'
import {restore} from '../../viewer/skyway/transfer/restore.mjs'
import {inflateSync} from 'node:zlib'
const stream='build/skyway/stream/Atlas/stream/',transfer='build/skyway/transfer/Atlas/transfer/'
const [key,mode]=process.argv.slice(2)
const {lengths}=JSON.parse(inflateSync(read(stream+'catalogue.bin')))
const index=JSON.parse(read(transfer+'index.json'))
const {base=key}=index[key],{recipe}=index[base]
const length=lengths[key],compressed=mode==='packed',bytes=read((compressed?transfer+base:stream+key)+'.bin')
const patch=compressed&&base!==key?read(transfer+key+'.bin'):null
global.gc()
const rss=process.memoryUsage().rss,t=performance.now()
let out
if(compressed)out=await restore({bytes,length,transport:{recipe,patch}})
else{
  out=new Uint8Array(length)
  let offset=0
  for await(const part of new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate'))){
    out.set(part,offset)
    offset+=part.length
  }
}
console.log(JSON.stringify({key,mode,length,bytes:bytes.length+(patch?.length||0),ms:Math.round(performance.now()-t),rss,max:process.resourceUsage().maxRSS*1024,sha:createHash('sha256').update(out).digest('hex')}))
