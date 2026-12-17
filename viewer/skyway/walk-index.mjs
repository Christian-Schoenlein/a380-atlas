// An optional download schedule, derived from the exact selected packets at
// samples along the automatic route. No new or lower-detail seat geometry.
import {deflateSync} from 'node:zlib'
import {readFile,stat,writeFile} from 'node:fs/promises'
import path from 'node:path'
const {FOLDER='build/skyway',DEST=path.join(FOLDER,'dawn/route.bin')}=process.env
const paths=process.argv.slice(2)
if(!paths.length)throw Error('Provide one or more walk-roster.mjs reports')
const stride=24,packets=[],files=new Map(),sequence=[]
let last=0
for(const name of paths){
  const {stops,files:source,sizes}=JSON.parse(await readFile(name))
  for(const {i,all} of stops){
    const t=Math.floor(i/stride)
    last=Math.max(i,last)
    const group=sequence[t]??=new Set()
    for(const [key] of all){
      const file=source[key]
      if(!file)continue
      if(!files.has(file)){
        if(!/^mesh-[0-9a-f]{14}$/.test(file))throw Error(file)
        const {size}=await stat(path.join(FOLDER,'Atlas/stream',file+'.bin'))
        if(sizes[file]!==size)throw Error('Mismatched geometry '+file)
        files.set(file,packets.length)
        packets.push(file)
      }
      group.add(files.get(file))
    }
  }
}
const index=JSON.stringify([1,last,stride,packets,sequence.map(s=>[...s])])
const data=deflateSync(index,{level:9})
const out=Buffer.alloc(4+data.length)
out.writeUInt32LE(Buffer.byteLength(index))
out.set(data,4)
await writeFile(DEST,out)
console.log(DEST,out.length,'bytes',last,'frames',packets.length,'unique files')
