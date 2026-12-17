import * as T from 'three'
import {unpackAsync} from './transfer.js'
import {lookView} from './overlook.js'
import {floorView} from './freewalk.js'
import exposed from '../inspector/landing/sightlines.json'

// Use the union of the eleven new 360° sightlines when walking around
// the forward opening. Beyond the lobby the original survey still fits.
const lobby=new Set(Object.values(exposed).flat())

// A small, optional union of visible triangle clusters, sampled along the
// automatic walking route. Manual visitors can turn away from the rail.
// In either case, an unmeasured eye, level or packet draws in full.
let survey,fetching,last
async function read(){
  try{
    const reply=await fetch('dawn/aisle.bin',{priority:'low'})
    if(!reply.ok)return
    const bytes=new Uint8Array(await reply.arrayBuffer())
    bytes.rawLength=new DataView(bytes.buffer).getUint32(0,true)
    if(bytes.rawLength>32*1024*1024)return
    const result=await unpackAsync(bytes,4)
    const p=new Uint32Array(result.buffer,result.byteOffset,result.byteLength/4)
    if(p[0]===0xa3805a01&&p[6+p[4]]===p.length)survey=p
    if(globalThis.__FLIGHT_DEBUG__)globalThis.aisleSurvey=survey
  }catch{}
}

export function walkView(stage){
  const w=stage.walk
  if(!w)return lookView(stage)
  if(w.manual||w.riding)return floorView(stage)
  if(!globalThis.__A380_LIGHT_MIP__||window.LIGHT_TUNE?.walkView===false||
      stage.activeShot.scene!=='01')return null
  if(!fetching)fetching=read()
  // The guided walk has its own compressed geometry. The free-walk
  // index can wait until the first cabin view has reached the screen.
  const floor=stage.canvas.dataset.stream==='complete'?floorView(stage):null
  if(floor)return floor
  const p=survey
  if(!p||w.manual||w.riding||w.last!==p[5])return null
  const camera=stage.live,lens=camera.projectionMatrix.elements
  if(!stage.walkSurveyOrigin||camera.position.distanceToSquared(stage.walkSurveyOrigin)>1.55**2||
      (1+Math.abs(lens[8]))/lens[0]>1.22||(1+Math.abs(lens[9]))/lens[5]>1.63)return null
  // Looking around can pause the ride without moving off the route.
  const a=Math.floor(w.elapsed),d=w.elapsed-a,route=w.route.positions
  const head=route[a],next=route[Math.min(w.last,a+1)]
  for(let i=3;i<5;i++)if(Math.abs(w.pose[i]-head[i]-(next[i]-head[i])*d)>.008)return null
  const cell=Math.floor((w.elapsed-p[3])/p[1])
  if(cell<0||cell>=p[4])return null
  if(last?.cell===cell&&last.revision===stage.revision)return last
  const masks=new Map()
  for(let i=p[6+cell];i<p[7+cell];){
    const tag=p[i++],words=tag>>>24
    masks.set(tag&0xffffff,words?i:0)
    i+=words
  }
  return last={cell,revision:stage.revision,masks,p,stride:p[2]*3,front:camera.position.x<12}
}

// Reuse the original vertex and material buffers. Each view holds one
// compact index stream per draw. Preserve source order, including coplanar
// details. Index storage follows the lifetime of the underlying geometry.
const streams=new WeakMap()
function indexStream(g,view){
  let group=streams.get(g)
  if(!group){
    group={slots:[]}
    streams.set(g,group)
    g.addEventListener('dispose',()=>{
      for(const copy of group.slots)copy.dispose()
      streams.delete(g)
    })
  }
  if(group.view!==view){
    group.view=view
    group.used=0
  }
  const i=group.used++
  if(group.slots[i])return group.slots[i]
  const copy=new T.BufferGeometry()
  copy.attributes=g.attributes
  copy.boundingBox=g.boundingBox
  copy.boundingSphere=g.boundingSphere
  const ix=g.index.array
  copy.setIndex(new T.BufferAttribute(new ix.constructor(ix.length),1).setUsage(T.DynamicDrawUsage))
  return group.slots[i]=copy
}

function configure(row,view){
  const {mesh,source:g}=row
  row.view=view
  row.clusters=null
  row.enabled=null
  if(!view||g.userData.prism===undefined||!mesh.userData.ids||!g.index)return
  const {p,masks,stride}=view
  const input=g.index.array
  const remap=g.userData.corridor
  if(remap&&remap.batch*3!==stride)return
  const n=Math.ceil(input.length/stride),len=Math.ceil((remap?.full??n)/32)
  let full=false,any=false
  const union=new Uint32Array(len)
  const members=mesh.userData.ids
  if(view.front&&members.some(id=>lobby.has(id)))return
  row.enabled=new Uint8Array(members.length)
  for(let i=0;i<members.length;i++){
    const tag=members[i]*128+g.userData.prism
    const start=masks.get(tag)
    if(start===0||start===undefined&&view.tags?.has(tag))continue
    any=true
    row.enabled[i]=1
    if(!start||p[start-1]>>>24!==len){full=true;continue}
    for(let k=0;k<len;k++)union[k]|=p[start+k]
  }
  if(!any||full||g.userData.pretrim||window.LIGHT_TUNE?.clusters===false)return
  const copy=indexStream(g,view)
  const array=copy.index.array
  let used=0
  // A corridor packet can already have omitted blocks that are hidden
  // from every point along the walk. The draw survey uses the original IDs.
  const enabled=i=>{
    const f=remap?remap.original[i]:i
    return union[f>>5]&(1<<(f&31))
  }
  for(let i=0;i<n;){
    if(!enabled(i)){++i;continue}
    const begin=i*stride
    do{i++}while(i<n&&enabled(i))
    const end=Math.min(i*stride,input.length)
    array.set(input.subarray(begin,end),used)
    used+=end-begin
  }
  if(used===0||used===input.length)return
  copy.index.clearUpdateRanges()
  copy.index.addUpdateRange(0,used)
  copy.index.needsUpdate=true
  copy.setDrawRange(0,used)
  row.clusters=copy
}

// Test individual instances against the guarded frustum. The full transform
// table and index stream are restored before any pick, shadow or reflection.
const work=new WeakMap()
export function packInstances(mesh,boxes,frame,memo,view){
  const n=boxes.length
  if(mesh.instanceColor||mesh.morphTexture||mesh.morphTargetInfluences)return
  let row=work.get(mesh)
  if(!row){
    row={mesh,source:mesh.geometry,attribute:mesh.instanceMatrix,count:n,
      scratch:n>1?new Float32Array(16*n):null}
    work.set(mesh,row)
  }
  if(row.view!==view)configure(row,view)
  const {enabled,clusters}=row
  const input=row.attribute?.array
  let kept=0
  for(let i=0;i<n;++i){
    if(enabled&&!enabled[i]||!frame.intersectsBox(boxes[i]))continue
    if(n>1)for(let k=0;k<16;k++)row.scratch[kept*16+k]=input[i*16+k]
    ++kept
  }
  if(!kept)return false
  if(kept===n&&!clusters)return true
  if(kept<n){
    row.original=input
    row.attribute.array=row.scratch
    row.attribute.needsUpdate=true
    mesh.count=kept
  }
  if(clusters)mesh.geometry=clusters
  memo.push(row)
  return true
}

export function restoreInstances(memo){
  for(const row of memo){
    if(row.original){
      row.mesh.count=row.count
      row.attribute.array=row.original
      row.attribute.needsUpdate=true
      row.original=null
    }
    row.mesh.geometry=row.source
  }
  memo.length=0
}

// Render a depth-only pass of solid cabin parts before evaluating lights.
// This keeps the expensive surface and reflection lookups on the closest
// seats and fittings. Never write blockers for glass, labels or cutouts.
let depth
export function cabinPass(stage,r,scene,eye){
  if(window.LIGHT_TUNE?.prime===false||!(stage.seated||stage.eyeline?.active&&window.LIGHT_TUNE?.primeLook!==false)||stage.renderer.shadowMap.needsUpdate||
      r.getRenderTarget()?.samples>0)return r.render(scene,eye)
  if(!depth){
    depth=new T.Scene()
    depth.matrixWorldAutoUpdate=false
    depth.overrideMaterial=new T.MeshBasicMaterial({side:T.DoubleSide,colorWrite:false})
  }
  const saved=[]
  const clear=r.autoClearDepth
  depth.children=[stage.model]
  try{
    for(const obj of stage.model.children){
      if(!obj.visible||!obj.layers.isEnabled(0))continue
      const m=obj.material
      if(m.alphaTest||m.transparent||!m.depthWrite||Array.isArray(m)){
        saved.push(obj)
        obj.visible=false
      }
    }
    r.render(depth,eye)
  }finally{
    for(const obj of saved)obj.visible=true
    depth.children=[]
  }
  try{
    r.autoClearDepth=false
    r.render(scene,eye)
  }finally{
    r.autoClearDepth=clear
  }
}
