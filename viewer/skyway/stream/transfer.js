import {decode} from './packet.js'

let disabled=typeof Worker==='undefined'||window.LIGHT_TUNE?.workers===false
const mobile=matchMedia('(pointer:coarse)').matches
const count=Math.max(1,Math.min(mobile?2:4,(navigator.hardwareConcurrency||6)-2))
const pending=[],pool=new Set()
let url

function close(item){
  clearTimeout(item.timer)
  item.worker.terminate()
  pool.delete(item)
  if(!pool.size&&url){URL.revokeObjectURL(url);url=null}
}
function start(){
  if(!url)url=URL.createObjectURL(new Blob([ATLAS_DECODER],{type:'text/javascript'}))
  const item={worker:new Worker(url),ready:false,job:null}
  const fail=event=>{
    event?.preventDefault()
    item.job?.reject(Error('Aircraft decoder failed'))
    close(item)
    disabled=true
    dispatch()
  }
  item.worker.onerror=item.worker.onmessageerror=fail
  item.worker.onmessage=({data})=>{
    if(data.ready)item.ready=true
    else{
      if(data.error)item.job.reject(Error(data.error))
      else item.job.resolve(data.pixels)
      item.job=null
    }
    clearTimeout(item.timer)
    item.timer=setTimeout(()=>close(item),mobile?8000:30000)
    dispatch()
  }
  item.timer=setTimeout(fail,4000)
  pool.add(item)
}
function dispatch(){
  if(disabled){
    for(const job of pending.splice(0))decode(job.data).then(job.resolve,job.reject)
    return
  }
  for(const item of pool){
    if(!pending.length)return
    if(!item.ready||item.job)continue
    clearTimeout(item.timer)
    item.job=pending.shift()
    // Transfer only after a worker handshake. A blocked worker or blob URL
    // can still fall back locally without ever copying a 40 MB input.
    const {data}=item.job
    const buffers=[data.bytes.buffer]
    if(data.kind==='tiles')for(const more of data.size[0])buffers.push(more.buffer)
    if(data.kind==='reflections'&&data.size[2])buffers.push(data.size[2].buffer)
    if(data.kind==='page'&&data.size[0].buffer!==data.bytes.buffer)buffers.push(data.size[0].buffer)
    try{item.worker.postMessage(data,buffers)}catch{
      decode(data).then(item.job.resolve,item.job.reject)
      item.job=null
    }
  }
  const starting=Array.from(pool).filter(w=>!w.ready).length
  try{
    for(let i=starting;i<pending.length&&pool.size<count;i++)start()
  }catch{disabled=true;dispatch()}
}
export function unpackAsync(bytes,skip=0,kind='',size=[]){
  const data={bytes,skip,kind,size,length:bytes.rawLength}
  if(disabled||kind!=='art'&&kind!=='shine'&&kind!=='tiles'&&bytes.length<54000)return decode(data)
  return new Promise((resolve,reject)=>{
    pending.push({data,resolve,reject})
    dispatch()
  })
}
