import {decode} from './packet.js'
self.onmessage=async({data})=>{
  try{
    const pixels=await decode(data)
    let transfers
    if(data.kind==='mesh'&&pixels[2]){
      transfers=[pixels[0].buffer,pixels[1].buffer]
      for(const parts of Object.values(pixels[2]))for(const p of parts){
        transfers.push(p.position.buffer,p.normal.buffer,p.finish.buffer,p.index.buffer)
        if(p.uv)transfers.push(p.uv.buffer)
        if(p.field)transfers.push(p.field.data.buffer,p.field.units.buffer)
      }
    }else transfers=Array.isArray(pixels)?pixels.map(v=>v.buffer):[pixels.buffer]
    self.postMessage({pixels},transfers)
  }catch(e){self.postMessage({error:e.message})}
}
self.postMessage({ready:true})
