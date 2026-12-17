// A gaze is free to turn about one fixed eye. While that condition
// holds, the original tangent-plane shader can address a smaller list
// of candidate hits. Walking, slicing and Orbit always use full pages.
import {unpackAsync} from './transfer.js'
import exposed from '../inspector/landing/sightlines.json'

let index
export function prepareContacts(){
  if(window.LIGHT_TUNE?.contacts===false)return
  index??=fetch('dawn/contacts/index.json').then(r=>r.ok?r.json():{}).catch(()=>({}))
  return index
}

async function subset(key,eye,info){
  const files=(await prepareContacts())?.[eye]
  if(!files)return info
  const bank=key==='19'?'portal':key==='46'||key==='47'?'bed':'upright'
  const pages={...info[bank]}
  const m=pages.geometry.cols
  await Promise.all(Object.entries(files).map(async([zone,[code,n,size]])=>{
    const original=pages[zone]
    if(!original?.[key]||!Number.isInteger(n)||n<0||n>original.count||!/^[a-f0-9]{16}$/.test(code))
      throw Error('Cabin lighting mismatch')
    const response=await fetch('dawn/contacts/'+code+'.bin')
    if(!response.ok)throw Error('Missing cabin lighting')
    const bytes=new Uint8Array(await response.arrayBuffer())
    if(bytes.length!==size)throw Error('Incomplete cabin lighting')
    bytes.rawLength=m*2+12*n
    const raw=await unpackAsync(bytes),cut=m*2+5*n
    if(raw.length!==cut+7*n)throw Error('Missing cabin samples')
    pages[zone]={...original,count:n,pair:[raw.subarray(0,cut),raw.subarray(cut)]}
  }))
  return {[bank]:pages}
}

export function contactPages(owner,key,info,eye){
  // The old fixed-eye subsets omit light behind the original stair
  // cheeks. Use the complete local pages at these eleven positions.
  if(!key||!eye||exposed[eye]||window.LIGHT_TUNE?.contacts===false){
    owner.contactEye=owner.contactJob=null
    return owner.loadPages(key,info,eye)
  }
  if(owner.contactEye===eye)return owner.contactJob
  owner.contactEye=eye
  const task=subset(key,eye,info).catch(()=>info).then(records=>{
    if(owner.contactJob!==task)return
    return owner.loadPages(key,records,eye)
  })
  owner.contactJob=task
  task.catch(()=>{if(owner.contactJob===task)owner.contactEye=null})
  return task
}
