import {fetchPacket,status} from './network.js'
import {unzlibSync} from 'fflate'

export async function run(start){
  document.body.dataset.bootstrap='loading'
  status('catalogue')
  try{
    if(!/^#(?:pano|photo|rest|view|compare)\//.test(location.hash))
      window.__a380Light??=fetchPacket('radiance').catch(()=>null)
    const initial=window.__a380Index
    delete window.__a380Index
    const packet=(initial&&await initial)||await fetchPacket('catalogue')
    const bytes=typeof DecompressionStream==='function'
      ?await new Response(new Blob([packet]).stream().pipeThrough(new DecompressionStream('deflate'))).arrayBuffer()
      :unzlibSync(packet)
    window.__skywayCatalogue=JSON.parse(new TextDecoder().decode(bytes))
    start()
    status('ready')
  }catch(e){
    status('error',null,e.message)
    if(parent===window)throw e
    parent.postMessage({app:'A380',action:'error',value:e.message},location.origin)
  }
}
