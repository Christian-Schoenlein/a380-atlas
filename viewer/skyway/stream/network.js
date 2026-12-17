export async function fetchPacket(key,signal){
  const version=key==='catalogue'||key==='radiance'?'?pack=3':''
  const url='Atlas/stream/'+key+'.bin'+version
  const priority=key.startsWith('mesh-')?'high':key.startsWith('cabin-detail-')?'low':'auto'
  return fetchBin(url,signal,priority)
}

export async function fetchBin(url,signal,priority){
  for(let attempt=0;;attempt++){
    try{
      const response=await fetch(url,{signal,priority,cache:attempt?'reload':'default'})
      if(!response.ok)throw Error('HTTP '+response.status+' for '+url)
      return new Uint8Array(await response.arrayBuffer())
    }catch(error){
      if(attempt!==0||signal?.aborted)throw error
      await new Promise(resolve=>setTimeout(resolve,240))
    }
  }
}

export function status(phase,view,error){
  window.dispatchEvent(new CustomEvent('skyway:stream',{detail:{phase,view,error}}))
}
