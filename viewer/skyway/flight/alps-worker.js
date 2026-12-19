import {survey} from './alpine-survey.js'

self.onmessage=({data})=>{
  const task=survey(data)
  let result
  do{result=task.next()}while(!result.done)
  const {relief,skyline}=result.value
  postMessage(result.value,[relief.buffer,skyline.buffer])
}
