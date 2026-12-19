import {stepFrom} from './first-step.js'

// During a quiet visit reserve a few nearby *mesh* packets, never the light
// fields or the whole cabin. Use the same selection as manual walking, from
// a copied camera so its range calculation cannot alter the live lens.
export function prepareApproach(stage,A,startWalk){
  const eye=stage?.eyeline
  if(eye?.queued&&stage.canvas.dataset.stream==='complete'){
    const {key,held}=eye.queued
    eye.queued=null
    queueMicrotask(()=>{if(stage.enabled&&stage.eyeline===eye&&!document.hidden)startWalk(undefined,0,key,held)})
    return
  }
  if(!eye?.active||eye.bay||eye.approach||!eye.compact||!globalThis.__A380_LIGHT_MIP__||
      window.LIGHT_TUNE?.approach===false||navigator.connection?.saveData||
      /(^|-)2g|3g/.test(navigator.connection?.effectiveType)||
      matchMedia('(prefers-reduced-data: reduce)').matches)return
  const shot=stage.activeShot.id
  const controller=new AbortController(),{signal}=controller
  const valid=()=>!signal.aborted&&!document.hidden&&stage.eyeline===eye&&
    stage.enabled&&eye.active&&!eye.pending&&!stage.clip&&!stage.walk&&stage.activeShot.id===shot
  const files=new Map()
  const cancel=()=>{
    clearTimeout(timer)
    controller.abort()
    files.clear()
    prep.model=null
  }
  const prep=eye.approach={files,cancel}
  document.addEventListener('visibilitychange',()=>{if(document.hidden)cancel()},{signal})
  window.addEventListener('pagehide',cancel,{signal})
  let timer=setTimeout(offer,820)
  function offer(){
    if(!valid())return cancel()
    if(stage.queue||stage.canvas.dataset.stream!=='complete'){
      timer=setTimeout(offer,380)
      return
    }
    const walk=stepFrom(stage,shot,A.walk)
    if(!walk)return cancel()
    prep.model=walk
    const probe=Object.assign(Object.create(stage),{live:stage.live.clone(),
      activeShot:{...stage.activeShot,id:'walk'},walk,eyeline:null,seated:true})
    const rank=new Map()
    for(const b of probe.selection().selections.values()){
      const file=A.meshes[b.id][b.level+'f']?.[0]
      if(!file?.startsWith('mesh-')||stage.source.parts.has(b.key)||
         stage.source.data.has(file)||stage.source.inFlight.has(file))continue
      for(const id of b.items){
        const p=A.items[id]
        if(!p.cabinLevel&&!p.passageWall&&p.group!==13&&p.group!==14)continue
        const dist=p.box.distanceToPoint(probe.live.position)
        if(dist>3.6)continue
        const score=dist+(eye.reserve?.has(id)?0:.86)
        rank.set(file,Math.min(rank.get(file)??Infinity,score))
      }
    }
    const queue=[...rank.keys()].sort((a,b)=>rank.get(a)-rank.get(b))
    // Both requests already on the wire may finish beyond this threshold.
    const limit=matchMedia('(pointer:coarse)').matches?1_900_000:3_500_000
    let bytes=0
    async function pull(){
      while(valid()&&queue.length&&bytes<limit){
        const name=queue.shift()
        const job=fetch('Atlas/stream/'+name+'.bin',{signal,priority:'low'})
          .then(r=>r.ok?r.arrayBuffer():null).then(data=>{
            if(!data||data.byteLength<14)return null
            const split=12+new DataView(data).getUint32(0,true)
            return split>=14&&split<data.byteLength?new Uint8Array(data):null
          }).catch(()=>null)
        files.set(name,job)
        const data=await job
        if(!data)break
        bytes+=data.length
      }
    }
    pull()
    pull()
  }
}

// A speculative request may have been cancelled. Its failure must not
// affect the normal retry path, or a later visit to the same viewpoint.
export function approachPacket(stage,key,read){
  const files=stage.walk?.approach?.files
  const job=files?.get(key)
  if(!job)return read()
  files.delete(key)
  return job.then(bytes=>bytes||read())
}
