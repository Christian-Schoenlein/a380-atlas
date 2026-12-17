import {restore} from './phases.mjs'
import {fetchBin,fetchPacket,status} from './network.js'
import {unpackAsync} from './transfer.js'

export const {data,photos,panos,lengths,images}=window.__skywayCatalogue
delete window.__skywayCatalogue
export const imageURL=key=>images[key]
const fields=new Map()
export async function block(key,signal){
  const canCancel=/^(?:exhibit-|gloss-|panels-|bounce-|travel-light$)/.test(key)
  const control=canCancel?new AbortController():null
  if(control)fields.set(key,control)
  try{
    if(globalThis.__A380_LIGHT_MIP__&&key==='travel-light'){
      const bytes=await fetchBin('dawn/carriage.bin',control.signal)
      const length=new DataView(bytes.buffer,bytes.byteOffset,4).getUint32(0,true)
      if(length<16||length>128_000_000)throw Error('Invalid motion field length')
      bytes.rawLength=length
      return bytes
    }
    const first=key==='radiance'&&window.__a380Light
    if(first)delete window.__a380Light
    const bytes=(first&&await first)||await fetchPacket(key,control?.signal??signal)
    bytes.rawLength=lengths[key]
    return bytes
  }finally{
    if(control&&fields.get(key)===control)fields.delete(key)
  }
}

// Call only after all light controllers have replaced their task tokens.
// These controllers ignore rejected stale tasks. Keep the new controller's
// shared assets, e.g. identical wing lighting between two flight views.
export function retainLighting(rig){
  const exhibit=rig.exhibit.key,work=rig.service.work.key
  const keep=new Set(['gloss-'+rig.outer.key,'panels-'+rig.outer.key,'bounce-'+rig.bounce.key])
  for(const key of [exhibit,work])if(key){
    for(const prefix of ['','detail-','scatter-','sky-'])keep.add('exhibit-'+prefix+key)
  }
  if(exhibit==='44')keep.add('exhibit-44-up')
  if(exhibit==='37'){keep.add('exhibit-foil-37');keep.add('exhibit-drum-37')}
  if(rig.landing.task)keep.add('travel-light')
  for(const [key,control] of fields)if(!keep.has(key))control.abort()
}

// Expand only the tracks needed by the selected controller. Controllers
// are constructed synchronously so input during a network load still works.
const assets=new Map()
function track(id){
  if(assets.has(id))return assets.get(id)
  const fetch=async()=>{
    const records=await unpackAsync(await block('track-'+id),0,'track')
    if(id==='workshop'){
      const nodes=data.workshop.nodes.filter(n=>n.animated)
      if(nodes.length!==records.length)throw Error('Invalid panel data')
      nodes.forEach((node,i)=>node.track=records[i])
    }else if(id==='departure')data.departure.rails=records
    else data[id].tracks=records
  }
  const task=fetch().catch(error=>{assets.delete(id);throw error})
  assets.set(id,task)
  return task
}
function wing(detail){
  const key=detail?'finish':'pose'
  if(!assets.has(key)){
    const {width,frames}=data.departure
    const load=fetchBin('dawn/wing-'+key+'.bin').then(bytes=>{
      bytes.rawLength=width*frames*(detail?4:2)
      return unpackAsync(bytes,0,'pose',[width,frames,detail])
    }).then(rows=>{
      if(detail)restore(data.departure.samples,rows)
      else data.departure.samples=rows
    }).catch(error=>{assets.delete(key);throw error})
    assets.set(key,load)
  }
  return assets.get(key)
}

// Initial geometry waits for the coarse pose. Sharpen runs in parallel
// with the final geometry, so the active controller never has to pause.
export function sharpen(stage,state){
  if(globalThis.__A380_LIGHT_MIP__&&stage.departure&&!state.preview)return wing(true)
}
async function samples(){
  if(globalThis.__A380_LIGHT_MIP__)return wing(false)
  if(!assets.has('samples')){
    const load=block('samples').then(b=>unpackAsync(b)).then(bytes=>{
      data.departure.samples=new Float32Array(bytes.buffer,bytes.byteOffset,bytes.byteLength/4)
    }).catch(error=>{assets.delete('samples');throw error})
    assets.set('samples',load)
  }
  return assets.get('samples')
}
export function tracks(stage){
  const tasks=[]
  if(stage.motion)tasks.push(track('motion'))
  if(stage.workshop||stage.motion?.airframe)tasks.push(track('workshop'))
  if(stage.travel||stage.departure)tasks.push(track('travel'))
  if(stage.departure)tasks.push(track('departure'),samples())
  return Promise.all(tasks)
}
export function painted(stage,preview){
  const phase=preview?'preview':'complete'
  stage.canvas.dataset.stream=phase
  status(phase,stage.activeShot.id)
}

// Skip a draft when returning to an already resident light field. A new
// camera in the same rig should never flash back to the base lighting.
export function shouldPreview(stage,state){
  if(!stage.initial||stage.clip||stage.motion||window.LIGHT_TUNE?.progressive===false)return false
  const scene=stage.activeShot.scene
  const cabin=stage.radiance.cabin
  const volume=cabin.key(state,scene,stage.radiance.meta.volumes)
  if(volume)return volume!==cabin.current
  if(stage.pickInfo||stage.seated)return false
  if(stage.radiance.current?.id===scene)return false
  const meta=stage.radiance.meta
  return !!(meta.studies[scene]||state.outside&&state.full||scene==='48'||scene==='19')
}

// The shadow map is re-created by Three on the next cast. Motion history
// belongs to a single camera epoch and is never sampled by the next shot.
export function releaseTargets(stage,cast){
  const shadow=stage.sun.shadow
  if(!cast&&shadow.map){
    shadow.map.dispose()
    shadow.map=null
  }
  const motion=stage.finish?.tracking
  if(!motion?.current||motion.epoch===stage.epoch)return
  motion.old?.dispose()
  motion.current.dispose()
  motion.old=motion.current=null
  motion.u.lastDepth.value=motion.u.lastColour.value=null
  motion.active=false
}
