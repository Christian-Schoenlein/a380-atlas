// A fixed-eye packet indexes exactly the same mesh data as the full
// explorer, omitting clusters hidden from every direction at that eye.
// Unavailable packets and all free-moving views use the original atlas.
import {prepareContacts} from './contacts.js'
import {primeFields} from './volumes.js'
import {unpackAsync} from './transfer.js'

export async function viewFile(name){
  const res=await fetch('dawn/views/'+name+'.bin')
  if(!res.ok)throw Error('Missing cabin packet')
  return new Uint8Array(await res.arrayBuffer())
}
function eligible(stage){
  return globalThis.__A380_LIGHT_MIP__&&stage.eyeline?.active&&
    !stage.eyeline.fallback&&!stage.eyeline.pending&&!stage.clip&&!stage.pickInfo&&!stage.motion&&
    window.LIGHT_TUNE?.views!==false&&window.LIGHT_TUNE?.around!==false&&
    window.LIGHT_TUNE?.around!=='audit'
}

export function prepareViews(stage){
  if(!eligible(stage))return
  primeFields()
  prepareContacts()
  const eye=stage.eyeline,shot=stage.activeShot.id
  if(eye.bay)return
  if(!eye.mapping)eye.mapping=viewFile(shot).then(async bytes=>{
    const packet=await unpackAsync(bytes)
    const [version,id,files,skip,table]=JSON.parse(new TextDecoder().decode(packet))
    if(version!==2||id!==shot||!files.every(file=>/^seat-[a-f0-9]{16}$/.test(file)))
      throw Error('Cabin packet mismatch')
    eye.delivery={files,skip:new Set(skip),table}
  }).catch(()=>eye.fallback=true)
  return eye.mapping
}

export function cabinPlan(stage,state,A){
  const eye=stage.eyeline
  if(eye?.bay&&eye.active&&!eye.pending&&!stage.clip){
    // The full compartment moves under the viewer. Keep the loaded
    // camera's local lighting and use the physical fixtures when empty.
    state.interior=true
    return
  }
  // Coverage is spherical at this fixed eye even when a wide lens or
  // a landscape viewport shows a field wider than the cabin is long.
  if(!eligible(stage)||!eye.delivery||!eye.reserve||state.opened)return
  applySurvey(state,A,eye.delivery,eye.exposed)
  state.interior=true
}

export function applySurvey(state,A,{files,skip,table,batch},exposed){
  const plan=new Map()
  for(const [key,b] of state.selections){
    if(A.meshes[b.id].landing||exposed&&b.items.some(i=>exposed.has(i))){plan.set(key,b);continue}
    if(skip.has(b.key))continue
    const code=table[b.key]
    if(!code){plan.set(key,b);continue}
    const [f,offset,vis,layout]=code
    const file=files[f],m=A.meshes[b.id]
    const level=(batch?'w':'v')+b.level+file.slice(5)+'_'+offset
    if(!m[level]){
      const source=m[b.level]
      m[level]=layout.map(row=>{
        if(typeof row==='number')return [...source[row].slice(0,8),source[row][8]||null,row]
        const [i,n,index,vertices,indices,bounds,runs]=row
        const base=source[i]
        let remap
        if(runs){
          const full=Math.ceil(base[3]/(batch*3))
          const original=[]
          for(let j=0;j<runs.length;j+=2){
            for(let f=0;f<runs[j+1];f++)original.push(runs[j]+f)
          }
          remap={full,batch,original}
        }
        return [base[0],base[1],n,index,base[4],vertices,indices,base[7],null,i,bounds,remap]
      })
      m[level+'vis']=vis
      m[level+'f']=[file,offset]
      m[level+'source']=b.level
    }
    plan.set(key,{...b,level,key:b.id+level})
  }
  state.selections=plan
}
