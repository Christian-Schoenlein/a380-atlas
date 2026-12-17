// Launch only self-contained blob workers, including on file://. Safari may
// forbid them in a restricted embed. Fall back to the same decoder locally.
import {unfold} from './unfold.js'

const pending=[]
const pool=[]
let disabled=typeof Worker==='undefined'||typeof ATLAS_DECODER==='undefined'||window.LIGHT_TUNE?.workers===false
const count=Math.max(2,Math.min(5,(navigator.hardwareConcurrency||6)-2))
let url
function local(job){
  try{job.resolve(unfold(job.data))}catch(e){job.reject(e)}
}
function close(item){
  clearTimeout(item.timer)
  item.worker.terminate()
  pool.splice(pool.indexOf(item),1)
  if(!pool.length&&url){URL.revokeObjectURL(url);url=null}
}
function start(){
  if(!url)url=URL.createObjectURL(new Blob([ATLAS_DECODER],{type:'text/javascript'}))
  const item={worker:new Worker(url),job:null}
  const finish=({data})=>{
    const job=item.job
    item.job=null
    if(data.error)job.reject(new Error(data.error))
    else job.resolve(data.pixels)
    item.timer=setTimeout(()=>close(item),30000)
    dispatch()
  }
  const fail=event=>{
    event?.preventDefault()
    if(item.job)local(item.job)
    close(item)
    disabled=true
    dispatch()
  }
  item.worker.onmessage=finish
  item.worker.onerror=fail
  item.worker.onmessageerror=fail
  item.fail=fail
  pool.push(item)
  return item
}
function dispatch(){
  while(pending.length){
    if(disabled){local(pending.shift());continue}
    let item=pool.find(w=>!w.job)
    if(!item){
      if(pool.length>=count)return
      try{item=start()}catch(e){disabled=true;continue}
    }
    clearTimeout(item.timer)
    item.job=pending.shift()
    // Keep an input in the parent until success so a worker start failure
    // cannot lose the only copy of a locally loaded packet.
    try{item.worker.postMessage(item.job.data)}catch(e){item.fail()}
  }
}
export function unpackAsync(bytes,skip=0,kind='',size=[]){
  return new Promise((resolve,reject)=>{
    const task={data:{bytes,skip,kind,size},resolve,reject}
    if(disabled||bytes.length<54000)local(task)
    else{pending.push(task);dispatch()}
  })
}
