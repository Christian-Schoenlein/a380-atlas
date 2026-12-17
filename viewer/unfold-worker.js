import {unfold} from './unfold.js'

self.onmessage=({data})=>{
  try{
    const pixels=unfold(data)
    self.postMessage({pixels},[pixels.buffer])
  }catch(error){self.postMessage({error:error.message})}
}
