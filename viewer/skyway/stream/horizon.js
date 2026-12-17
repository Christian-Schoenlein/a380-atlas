// Supplementary wide-shot geometry. All poses, artwork, shadows and lights
// remain live. Camera and part inspection always use the source hierarchy.
import * as T from 'three'
import {unpackAsync} from './transfer.js'
const eye=new T.Vector3()
const scenes=new Set(['02','03','25','45','48','50'])
const options=window.LIGHT_TUNE||{}
let loaded,cache,bypass=new Set()

function eligible(stage){
  if(!globalThis.__A380_LIGHT_MIP__||options.horizon===false||stage.clip||stage.pickInfo||
     stage.motion||stage.seated||stage.assembly?.scope||!stage.finish)return false
  const scene=stage.activeShot.scene,c=stage.live
  if(!scenes.has(scene)||bypass.has(scene))return false
  const axis=c.projectionMatrix.elements[0]
  if(c.isPerspectiveCamera){
    const dist=c.position.distanceTo(stage.orbit.target)
    if(dist<45||2*dist/axis<52)return false
    eye.copy(c.position)
    eye.x-=35;eye.z-=8
    if(eye.length()<53)return false
  }else if(2/axis<56)return false
  return true
}
async function request(file){
  for(let i=0;;i++){
    try{
      const response=await fetch('dawn/horizon/'+file+'.bin'+(file==='view'?'?pack=10':''),{cache:i?'reload':'default'})
      if(!response.ok)throw Error('Missing distance packet')
      return new Uint8Array(await response.arrayBuffer())
    }catch(error){if(i>0)throw error}
  }
}
async function catalogue(){
  const input=await request('view')
  const bytes=await unpackAsync(input)
  const [files,metadata,lookup]=JSON.parse(new TextDecoder().decode(bytes))
  if(!files.every(file=>/^view-[0-9a-f]{14}$/.test(file)))throw Error('Distance packet mismatch')
  return cache={files,metadata,lookup}
}
export function readyHorizon(stage){
  if(eligible(stage)){
    if(!loaded)loaded=catalogue().catch(()=>null)
    return loaded
  }
}
export function horizonData(key,block){
  return key.startsWith('view-')?request(key):block(key)
}
export function widePlan(stage,state,A){
  if(!cache||!eligible(stage)||state.opened)return null
  const {files,metadata,lookup}=cache
  const table=lookup[stage.activeShot.scene]
  if(!table)return null
  const plan=new Map()
  for(const [k,b] of state.selections){
    const code=table[b.key]
    if(code===null)continue
    if(code===undefined){plan.set(k,b);continue}
    const m=A.meshes[b.id],level='w'+code
    if(!m[level]){
      const [f,offset,vis,layout]=metadata[code]
      m[level]=layout
      m[level+'vis']=vis
      m[level+'f']=[files[f],offset]
      m[level+'source']=b.level
    }
    plan.set(k,{...b,level,key:b.id+level})
  }
  return plan
}
export function retryWide(stage){
  if(!stage.enabled)return
  stage.ticket++
  bypass.add(stage.activeShot.scene)
  stage.refresh().catch(stage.failure)
}

// Changing the draw list has no effect on the object/instance IDs used by
// the inspector. Commit both passes at once, then use an unjittered source
// frame (with fresh shadows) for the first temporal sample at rest.
export function paintHorizon(stage,renderer,scene,camera,paint){
  const rig=stage.horizon
  const swap=rig&&eligible(stage)
  if(!swap){
    if(stage.motionShadows){
      renderer.shadowMap.needsUpdate=stage.sun.castShadow
      stage.motionShadows=false
    }
    return paint(stage,renderer,scene,camera)
  }
  if(renderer.shadowMap.needsUpdate)stage.motionShadows=true
  stage.model.visible=false
  if(rig.airborne)for(const set of rig.airborne.values())set.update(stage.departure?.frame)
  rig.visible=true
  stage.redrawFull=options.horizon!=='hold'
  try{
    return renderer.render(scene,camera)
  }finally{
    stage.model.visible=true
    rig.visible=false
  }
}
export function readyStill(stage,r){
  const drawn=stage.redrawFull
  if(!drawn)return false
  if(stage.motionShadows)r.shadowMap.needsUpdate=stage.sun.castShadow
  stage.redrawFull=stage.motionShadows=false
  return true
}
