// The base is static and cacheable like any other atlas asset. Its bytes
// transfer into the worker, so no additional RAM cache survives a view.
const packets=LIGHT_PACKETS
export async function load(key,signal,direct){
  if(!Object.hasOwn(packets,key)||(!LIGHT_EXCLUSIVE&&window.LIGHT_TUNE?.transfer===false))
    return direct(key,signal)
  const base=packets[key].base||key
  async function get(name){
    const url='Atlas/transfer/'+name+'.bin'
    for(let attempt=0;;attempt++){
      try{
        const res=await fetch(url,{signal,cache:attempt?'reload':'default'})
        if(!res.ok)throw Error('HTTP '+res.status+' for '+url)
        const bytes=new Uint8Array(await res.arrayBuffer())
        if(bytes.length!==packets[name].size)throw Error('Incomplete '+url)
        return bytes
      }catch(error){
        if(!LIGHT_EXCLUSIVE||attempt||signal?.aborted)throw error
        await new Promise(resolve=>setTimeout(resolve,240))
      }
    }
  }
  try{
    const [bytes,patch]=await Promise.all([get(base),key===base?null:get(key)])
    bytes.transport={key,recipe:packets[base].recipe,patch}
    return bytes
  }catch(error){
    if(LIGHT_EXCLUSIVE||signal?.aborted)throw error
    return direct(key,signal)
  }
}
