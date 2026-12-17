// The same ground shader must be present in both frames, even during a
// walk in the cabin. Switching it on later stalls the Metal driver. Use
// the coarser matching texture level for the preview and refine in place.
let windows
async function seen(eye){
  if(!eye||window.LIGHT_TUNE?.pavement===false||!globalThis.__A380_LIGHT_MIP__)return
  windows??=fetch('dawn/ground/index.json').then(r=>r.ok?r.json():{}).catch(()=>({}))
  return (await windows)?.[eye]
}

async function crop(packet,meta,suffix,paving){
  const [id,size]=packet
  if(!/^[a-f0-9]{16}$/.test(id))throw Error('Incorrect apron packet')
  const reply=await fetch('dawn/ground/'+id+'.bin')
  if(!reply.ok)throw Error('Missing ground reflection')
  const bytes=new Uint8Array(await reply.arrayBuffer())
  if(bytes.length!==size)throw Error('Incomplete ground reflection')
  return paving(meta,suffix,bytes)
}

export function apronLayers(maps,small,texture,paving){
  const captures=new Map(),patches=new Map()
  let surface,quick
  const ground=early=>Promise.all(['stand','noise'].map(id=>texture(id,small,'',early)))
  const remove=pair=>{
    pair.then(layers=>layers.forEach(t=>t?.dispose()),()=>{})
    pair.finish?.then(t=>t?.dispose(),()=>{})
  }
  const layers=async (id,available,charts,preview=false,eye=null)=>{
    const pose=available?.includes(id)?id:'01'
    const suffix=pose==='01'?'':'-'+pose
    const patch=!preview&&await seen(eye)
    const early=(preview||patch==='closed')&&globalThis.__A380_LIGHT_MIP__
    const key=early&&!captures.has(pose)?pose+'-first':pose
    if(!captures.has(key)){
      const sample=Promise.all(['light','sun'].map(name=>texture(name,small,suffix,early)))
      captures.set(key,sample)
    }
    const pair=captures.get(key)
    // The cockpit may look out on just a few square metres of concrete.
    // Keep the entire field as soon as the eye is free to translate.
    let fragment
    const full=()=>pair.finish??=paving(charts?.[pose],suffix)
    if(!early&&!pair.finish&&patch!=='sky'){
      if(Array.isArray(patch)){
        const key=patch[0]
        if(!patches.has(key))patches.set(key,crop(patch,charts?.[pose],suffix,paving).catch(()=>null))
        fragment=patches.get(key)
      }else full()
    }
    const finish=fragment?.then(t=>t||full())??pair.finish
    const wear=early&&!surface?(quick??=ground(true)):(surface??=ground(false))
    const [[rubber,stone],[sky,sun],signal]=await Promise.all([wear,pair,finish])
    return angle=>{
      maps.sunRadius.value=Math.tan(angle/2)
      maps.rubber.value=rubber
      maps.stone.value=stone
      maps.skyLight.value=sky
      maps.sunshine.value=sun
      maps.slabFit.value.x=0
      maps.slabFinish.value=maps.slabBasis.value=maps.slabSite.value=null
      signal?.apply(maps)
      if(wear===surface&&quick){remove(quick);quick=null}
      for(const [k,asset] of patches)if(asset!==fragment){
        patches.delete(k)
        asset.then(t=>t?.dispose())
      }
      for(const [k,asset] of captures)if(k!==key){
        captures.delete(k)
        remove(asset)
      }
    }
  }
  // Release the apron only once a different environment has won. Do not
  // free the old textures while a replacement shot can still be cancelled.
  layers.release=()=>{
    for(const pair of captures.values())remove(pair)
    for(const asset of patches.values())asset.then(t=>t?.dispose())
    captures.clear()
    patches.clear()
    if(quick)remove(quick)
    if(surface)remove(surface)
    quick=surface=null
    for(const name of ['rubber','stone','skyLight','sunshine','slabFinish','slabBasis','slabSite']){
      if(maps[name])maps[name].value=null
    }
    maps.slabFit.value.x=0
  }
  return layers
}
