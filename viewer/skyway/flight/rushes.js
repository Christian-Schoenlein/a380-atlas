import {makeStage} from './stage.js'
import {flying} from './director.js'
import {duration,sequence} from './itinerary.js'
const canvas=document.querySelector('canvas'),now=()=>performance.now()
const start=now(),log={}
const stage=window.stage=await makeStage(canvas,{signal:new AbortController().signal,onStep:k=>{log[k]=now()-start},qa:true})
const shot=window.shot=(t,age=t)=>{
  const raw=typeof t==='object'?t:typeof t==='number'?stage.direct(t,age):
    {view:flying(stage.camera.aspect,t),cut:-1,openness:t==='cutaway'?1:0,spread:t==='assembly'?1:0,dusk:t==='assembly'?.82:0}
  const {calls,triangles}=stage.draw(raw,age)
  return [calls,triangles,raw]
}
shot(0)
log.hero=now()-start
if(!location.search.includes('partition'))for(const key of sequence)await stage.prepare(key)
if(!location.search.includes('partition'))await stage.fillSky()
log.groups=stage.count
log.end=duration
window.markers=log
