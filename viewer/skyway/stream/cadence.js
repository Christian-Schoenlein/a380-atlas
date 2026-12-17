// Hand the WASM decoder the source ranges of the visible meshes in the
// packet. Later callers may ask for different ranges in the same packet,
// so still cache the original compressed vertex stream (not decoded copies).
export function plans(list,A){
  const layouts=[]
  if(list&&window.LIGHT_TUNE?.meshWorkers!==false){
    for(const [key,b] of list){
      const m=A.meshes[b.id],pieces=m[b.level]
      // Leave small fittings on the fast synchronous path. Transferring
      // hundreds of tiny ArrayBuffers individually costs more than decoding.
      if(pieces.some(row=>row[2]*(1+(row[8]?.length||0))>2100))
        layouts.push([key,m[b.level+'f'][1],pieces])
    }
  }
  return layouts
}

// All network tasks use the same frame clock. A wave of responses should
// not consume one independent frame budget per pending file.
export function budget(stage){
  let start=performance.now(),pending=null
  return function yieldIfNeeded(){
    if(pending)return pending
    const ms=stage.initial?18:stage.assembly?.running||stage.workshop?.running||
      stage.departure?.running||stage.walk||stage.queue?3:6
    if(performance.now()-start<ms)return null
    pending=new Promise(resolve=>{
      requestAnimationFrame(()=>{
        start=performance.now()
        pending=null
        resolve()
      })
    })
    return pending
  }
}
