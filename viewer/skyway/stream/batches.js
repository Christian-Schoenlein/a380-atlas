// Batch rigid artwork by physical material and motion block. The source group
// is kept as-is for picking, full-size stills and an independent camera move.
import * as T from 'three'
import {drawOnly} from './draw-only.js'
import {cabinPass} from './aisle.js'
export {linkRig} from './rig.js'
const basis=new T.Matrix3()
const plain=new Set(['position','normal','finish','access','uv'])

function translated(m){
  return m[0]===1&&m[5]===1&&m[10]===1&&!(m[1]||m[2]||m[4]||m[6]||m[8]||m[9])
}

function combine(list,old){
  // When the high-resolution inspection layers finish loading, the shader
  // can change while a whole moving group has exactly the same geometry.
  // Transfer ownership only for identical source IDs in identical order.
  const key=list[0].geometry.id+':'+list[0].userData.ids[0]
  const sources=list.map(o=>o.geometry.id+':'+o.userData.ids.join(','))
  const prev=old.get(key)
  if(prev&&prev.userData.sources.length===sources.length&&sources.every((s,i)=>s===prev.userData.sources[i])){
    old.delete(key)
    const obj=new T.Mesh(prev.geometry,list[0].material)
    obj.userData={...prev.userData}
    obj.matrixAutoUpdate=false
    obj.castShadow=list[0].castShadow
    obj.receiveShadow=list[0].receiveShadow
    prev.userData.rigid=false
    return obj
  }
  let count=0,length=0,local=true
  const sphere=new T.Sphere(),source=new T.Sphere()
  for(const obj of list){
    count+=obj.geometry.attributes.position.count
    length+=obj.geometry.index.count
    if(!translated(obj.matrix.elements))local=false
    const g=obj.geometry
    if(!g.boundingSphere)g.computeBoundingSphere()
    sphere.union(source.copy(g.boundingSphere).applyMatrix4(obj.matrix))
  }
  const geo=new T.BufferGeometry(),first=list[0]
  const pos=new Float32Array(count*3),nor=local?new Int8Array(count*3):new Float32Array(count*3)
  const ao=new Uint8Array(count*2),coat=new Uint16Array(count)
  const uv=first.geometry.attributes.uv&&new Float32Array(count*2)
  const faces=count>65535?new Uint32Array(length):new Uint16Array(length)
  let v=0,k=0
  for(const obj of list){
    const g=obj.geometry,a=g.attributes,p=a.position.array,n=a.normal.array
    const m=obj.matrix.elements,h=basis.getNormalMatrix(obj.matrix).elements
    if(local){
      pos.set(p,3*v);nor.set(n,3*v)
      if(m[12]||m[13]||m[14])for(let i=3*v;i<3*v+p.length;i+=3){
        pos[i]+=m[12];pos[i+1]+=m[13];pos[i+2]+=m[14]
      }
    }else{
      for(let i=0,j=3*v;i<p.length;i+=3,j+=3){
        const x=p[i],y=p[i+1],z=p[i+2]
        pos[j]=x*m[0]+y*m[4]+z*m[8]+m[12]
        pos[j+1]=x*m[1]+y*m[5]+z*m[9]+m[13]
        pos[j+2]=x*m[2]+y*m[6]+z*m[10]+m[14]
        const a=n[i],b=n[i+1],c=n[i+2]
        nor[j]=(a*h[0]+b*h[3]+c*h[6])/127
        nor[j+1]=(a*h[1]+b*h[4]+c*h[7])/127
        nor[j+2]=(a*h[2]+b*h[5]+c*h[8])/127
      }
    }
    ao.set(a.access.array,v*2)
    coat.set(a.finish.array,v)
    if(uv)uv.set(a.uv.array,v*2)
    const ix=g.index.array
    // A mirrored installation uses a reversed front-face convention. Once
    // its transform is in the vertices, carry that reversal in the winding.
    if(obj.matrix.determinant()<0){
      for(let i=0;i<ix.length;i+=3){
        faces[k++]=v+ix[i];faces[k++]=v+ix[i+2];faces[k++]=v+ix[i+1]
      }
    }else for(let i=0;i<ix.length;i++)faces[k++]=v+ix[i]
    v+=a.position.count
  }
  geo.setAttribute('position',new T.BufferAttribute(pos,3))
  geo.setAttribute('normal',new T.BufferAttribute(nor,3,local))
  geo.setAttribute('access',new T.BufferAttribute(ao,2,true))
  geo.setAttribute('finish',new T.BufferAttribute(coat,1))
  if(uv)geo.setAttribute('uv',new T.BufferAttribute(uv,2))
  geo.setIndex(new T.BufferAttribute(faces,1))
  const obj=new T.Mesh(geo,first.material)
  obj.matrixAutoUpdate=false
  obj.userData.ids=list.flatMap(o=>o.userData.ids)
  obj.userData.rigid=true
  obj.userData.key=key
  obj.userData.sources=sources
  obj.castShadow=first.castShadow
  obj.receiveShadow=first.receiveShadow
  sphere.radius+=.00002
  geo.boundingSphere=sphere
  drawOnly(geo)
  return obj
}

export function mergeRigid(stage,model,A){
  const rigid=new Map()
  if(window.LIGHT_TUNE?.batches===false)return
  const rest=[]
  for(const o of model.children){
    const g=o.geometry,mat=o.material,id=o.userData.ids[0],parts=A.items[id]?.props
    if(o.userData.moving||o.morphTargetInfluences||mat.transparent||Array.isArray(mat)||!g.index||
       o.isInstancedMesh&&(o.instanceColor||o.count<2||o.count*g.attributes.position.count>13500)||
       !g.attributes.access||!g.attributes.finish||!(g.attributes.normal?.array instanceof Int8Array)||
       Object.keys(g.attributes).some(name=>!plain.has(name))||
       stage.workshop&&parts?.swing||
       stage.departure&&(parts?.departure||parts?.travel!=null||A.departure.drives[id])){
      rest.push(o);continue
    }
    const key=mat.id+':'+Number(o.castShadow)+Number(o.receiveShadow)+Number(!!g.attributes.uv)
    let set=rigid.get(key)
    if(!set)rigid.set(key,set=[])
    if(o.isInstancedMesh){
      for(const id of o.userData.ids){
        set.push({geometry:g,material:mat,matrix:A.items[id].xf,userData:{ids:[id]},
                  receiveShadow:o.receiveShadow,castShadow:o.castShadow})
      }
      o.dispose()
    }else set.push(o)
  }
  const next=rest,old=new Map()
  for(const prev of stage.horizon?.children||[])if(prev.userData.rigid)old.set(prev.userData.key,prev)
  for(const group of rigid.values()){
    // Keep batches within a 16-bit index when possible. Pure translations
    // can also keep the original normalized, signed-byte normals.
    let part=[],size=0
    function flush(){
      if(!part.length)return
      next.push(part.length===1&&part[0].isMesh?part[0]:combine(part,old))
      part=[];size=0
    }
    for(const local of [false,true]){
      for(const obj of group){
        if(translated(obj.matrix.elements)!==local)continue
        const n=obj.geometry.attributes.position.count
        if(size+n>65535)flush()
        part.push(obj);size+=n
      }
      flush()
    }
  }
  model.clear()
  for(const child of next)model.add(child)
}

export function disposeBatches(model){
  if(!model)return
  if(model.airborne)for(const rig of model.airborne.values())rig.dispose()
  for(const obj of model.children){
    if(obj.userData.rigid||obj.userData.placards)obj.geometry.dispose()
    if(obj.isInstancedMesh)obj.dispose()
  }
}

// The aircraft's 4,250 components share shader programs. Warm each material
// once per attribute layout instead of compiling it again for every seat.
export function warmSet(stage,groups=[stage.model,stage.horizon]){
  if(window.LIGHT_TUNE?.warmSet===false)return stage.model
  const queue=new T.Group(),seen=new Set()
  for(const model of groups){
    if(!model)continue
    for(const obj of model.children){
      const m=obj.material,g=obj.geometry
      const key=(Array.isArray(m)?m.map(m=>m.id).join('-'):m.id)+':'+
        (obj.morphTargetInfluences?.length||0)+':'+Number(!!obj.isInstancedMesh)+
        Number(!!obj.instanceColor)+':'+Object.keys(g.attributes).join(',')
      if(!seen.has(key)){queue.children.push(obj);seen.add(key)}
    }
  }
  return queue
}

// While the wide view is already interactive, prepare the detailed shader
// variants over several frames. The first draw keeps the same camera and
// render target as the final pass. Only the list of materials changes.
export async function warmDetail(stage,models,pause,stamp){
  const r=stage.renderer
  const rig=stage.radiance
  const fields=[rig.windows.u.windowLight.value,rig.outer.u.hullBricks.value,
    rig.landing.uniforms.studyMap.value,...rig.exhibit.fields.map(f=>f.texture)]
  for(const field of fields){
    if(!field||field.image?.width<2)continue
    const wait=pause()
    if(wait)await wait
    if(stamp!==stage.ticket||!stage.enabled)return
    r.initTexture(field)
  }
  const queue=warmSet(stage,models).children
  const tasks=[]
  for(let i=0;i<queue.length;i+=9){
    const sample=new T.Group()
    sample.children=queue.slice(i,i+9)
    const previous=r.getRenderTarget()
    try{
      r.setRenderTarget(stage.finish.target)
      tasks.push(r.compileAsync(sample,stage.live,stage.scene))
    }finally{r.setRenderTarget(previous)}
    const wait=pause()
    if(wait)await wait
    if(stamp!==stage.ticket||!stage.enabled)break
  }
  await Promise.all(tasks)
}

// A completed WebGL link does not imply that Metal has seen the render
// pipeline for that material yet. Prime one tiny draw per cabin pipeline
// inside the HDR target, including the surfaces opposite the camera.
// An unrestricted orbit can still draw the original meshes at any time.
export function primeCabin(stage) {
  const {renderer:r,scene,model,finish,live}=stage
  // The cabin uses the single-sample depth prepass during a drag. A warm
  // MSAA preview alone still leaves a cold pipeline on the first turn.
  const moving=stage.seated&&finish?.target.samples&&window.LIGHT_TUNE?.relight!==false
  if(!finish||!moving&&!stage.eyeline?.active||r.shadowMap.needsUpdate||window.LIGHT_TUNE?.primeCabin===false)return
  const warmed=moving?(stage.preparedLook??=new WeakSet()):(stage.preparedPipelines??=new WeakSet())
  const candidates=new Map(),children=model.children
  for(const obj of children){
    const material=moving&&Array.isArray(obj.material)?obj.material.at(-1):obj.material
    if(!obj.frustumCulled||!obj.geometry.index||!obj.visible||!obj.layers.isEnabled(0)||Array.isArray(material))continue
    const program=r.properties.get(material).currentProgram
    if(!program||warmed.has(program))continue
    const prev=candidates.get(program)
    if(!prev||obj.geometry.index.count<prev.geometry.index.count)candidates.set(program,obj)
  }
  if(!candidates.size)return
  const target=moving?new T.WebGLRenderTarget(1,1,{
    type:T.HalfFloatType,depthTexture:new T.DepthTexture(1,1,T.UnsignedIntType)
  }):finish.target
  const previous=r.getRenderTarget()
  const rect=target.viewport.clone(),clip=target.scissorTest,scissor=target.scissor.clone()
  const draws=new Map()
  try{
    model.children=Array.from(candidates.values())
    for(const obj of model.children){
      obj.frustumCulled=false
      const g=obj.geometry
      if(!draws.has(g))draws.set(g,{...g.drawRange})
      g.setDrawRange(0,3)
    }
    target.viewport.set(0,0,1,1)
    target.scissor.set(0,0,1,1)
    target.scissorTest=true
    r.setRenderTarget(target)
    if(moving)cabinPass(stage,r,scene,live)
    else r.render(scene,live)
    for(const program of candidates.keys())warmed.add(program)
  }finally{
    target.viewport.copy(rect)
    target.scissor.copy(scissor)
    target.scissorTest=clip
    r.setRenderTarget(previous)
    if(moving)target.dispose()
    for(const [g,d] of draws)g.setDrawRange(d.start,d.count)
    for(const obj of model.children)obj.frustumCulled=true
    model.children=children
  }
}
