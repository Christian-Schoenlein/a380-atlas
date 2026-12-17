import {workerLayout} from '../stream/plugin.mjs'
import {build} from 'esbuild'
import {readFileSync,statSync} from 'node:fs'
import {fileURLToPath} from 'node:url'
import path from 'node:path'

const here=fileURLToPath(new URL('.',import.meta.url))
const stream=path.resolve(here,'../stream')
const assets=path.resolve(here,'../../../build/skyway/transfer/Atlas/transfer')
function manifest(target){
  if(process.env.FLIGHT7_ASSETS==='1'){
    // Flight 7 already has the final on-wire sizes, after the second compression pass.
    return JSON.parse(readFileSync(path.join(here,'flight7.json')))
  }
  const index=JSON.parse(readFileSync(path.join(assets,'index.json')))
  for(const [key,entry] of Object.entries(index)){
    if(!/^(?:exhibit-detail-|cabin-|travel-light)/.test(key)||
      !index[entry.base||key]?.recipe||statSync(path.join(assets,key+'.bin')).size!==entry.size)
      throw Error('Invalid lighting transfer asset '+key)
    // The deployable tree can contain a more densely encoded copy. Keep
    // the decompressed byte count and validate the actual on-wire length.
    if(target&&key!=='travel-light')entry.size=statSync(path.join(target,'Atlas/transfer',key+'.bin')).size
  }
  return index
}

// Only valid with transferPlugin({exclusive:true}) in the same deployment.
export function omittedPaths(){
  return new Set(Object.keys(manifest()).map(key=>'Atlas/stream/'+key+'.bin'))
}
function patch(src,from,to){
  if(typeof from==='string'?!src.includes(from):!from.test(src))
    throw Error('Unexpected stream source, missing '+from)
  return src.replace(from,to)
}
function packet(builder){
  builder.onLoad({filter:/\/stream\/packet\.js$/},({path:p})=>({
    contents:"import {restore} from '../transfer/restore.mjs'\n"+
      patch(readFileSync(p,'utf8'),'const raw=await expand(', 'const raw=job.transport?await restore(job):await expand(')
  }))
}

export function transferPlugin({exclusive=false,target}={}){
  return {
    name:'a380-lossless-lighting',
    async setup(builder){
      const opts=builder.initialOptions
      if(!opts.define?.ATLAS_DECODER)throw Error('Place transferPlugin after streamPlugin')
      const worker=await build({
        entryPoints:[path.join(stream,'worker.js')],target:opts.target||'es2022',
        platform:'browser',format:'iife',bundle:true,write:false,minify:opts.minify??true,
        legalComments:'none',plugins:[{name:'a380-transfer-layout',setup(b){
          packet(b)
          workerLayout(b)
        }}]
      })
      opts.define={...opts.define,ATLAS_DECODER:JSON.stringify(worker.outputFiles[0].text),
        LIGHT_PACKETS:JSON.stringify(manifest(target)),LIGHT_EXCLUSIVE:JSON.stringify(exclusive)}
      packet(builder)
      builder.onLoad({filter:/\/stream\/network\.js$/},({path:p})=>({
        contents:patch(readFileSync(p,'utf8'),'export async function fetchPacket','export async function direct')+
          "\nimport {load} from '../transfer/fetch.mjs'\nexport const fetchPacket=(key,signal)=>load(key,signal,direct)"
      }))
      builder.onLoad({filter:/\/stream\/transfer\.js$/},({path:p})=>{
        let src=patch(readFileSync(p,'utf8'),'length:bytes.rawLength','length:bytes.rawLength,transport:bytes.transport')
        src=patch(src,'[data.bytes.buffer]','data.transport?.patch?[data.bytes.buffer,data.transport.patch.buffer]:[data.bytes.buffer]')
        if(!exclusive){
          src=patch(src,'export function unpackAsync','function unpack')
          src+=`
import {direct} from './network.js'
export function unpackAsync(bytes,...args){
  const task=unpack(bytes,...args)
  if(!bytes.transport)return task
  return task.catch(async()=>{
    const fallback=await direct(bytes.transport.key)
    fallback.rawLength=bytes.rawLength
    return unpack(fallback,...args)
  })
}`
        }
        return {contents:src}
      })
    }
  }
}
