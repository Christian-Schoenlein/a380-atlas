// Wide departure view. The master rig remains the source of every evaluated
// pose. The color pass and its shadow pass read the same matrix per vertex.
import * as T from 'three'
import {drawOnly} from './draw-only.js'

const rows=28
const stride=rows*4
const matrix=new T.Matrix3()
const transformCode=`
  uniform highp sampler2D evaluated;
  attribute float rigRow;
  vec4 motionValue(int column){
    return texelFetch(evaluated,ivec2(column,int(rigRow)),0);
  }
  mat4 motionFrame(int column){
    return mat4(motionValue(column),motionValue(column+1),motionValue(column+2),motionValue(column+3));
  }
  mat3 motionNormal(){
    return mat3(motionValue(4).xyz,motionValue(5).xyz,motionValue(6).xyz);
  }
`

function deform(color){
  return `
    vec4 route=motionValue(7);
    int targets=int(route.y);
    int vertex=int(route.x)+gl_VertexID;
    int count=int(route.z);
    for(int i=0;i<targets;i++){
      vec4 units=motionValue(8+i);
      float influence=units.w;
      if(influence!=0.){
        int offset=vertex+i*count;
        uvec4 shape=texelFetch(flex,ivec2(offset&2047,offset>>11),0);
        moved+=vec3(ivec3(shape.xyz)-ivec3(32768))*units.xyz*influence;
        ${color?`
          if(shape.w!=0u){
            int b=int(route.w)+int(shape.w);
            ivec3 bits=ivec3(texelFetch(flex,ivec2(b&2047,b>>11),0).xyz);
            objectNormal+=vec3(bits-ivec3(128))/63.5*influence;
          }`:''}
      }
    }
  `
}

function programs(material,data,leg,flex){
  const key=material.customProgramCacheKey()+(flex?'-flex':'-moving')
  const setup=material.onBeforeCompile,color=material.clone()
  const depth=new T.MeshDepthMaterial({depthPacking:T.RGBADepthPacking,side:material.side})
  function inject(shader,render=false){
    shader.uniforms.evaluated={value:data}
    if(flex)shader.uniforms.flex={value:flex}
    shader.vertexShader=transformCode+(flex?'uniform highp usampler2D flex;\n':'')+shader.vertexShader
      .replace('#include <morphnormal_vertex>',render?'vec3 moved=position;'+(flex?deform(true):''):'')
      .replace('#include <defaultnormal_vertex>',`
        objectNormal=motionNormal()*objectNormal;
        #include <defaultnormal_vertex>`)
      .replace('#include <morphtarget_vertex>',
        (render?'':'vec3 moved=position;'+(flex?deform(false):''))+
        'transformed=(motionFrame(0)*vec4(moved,1.)).xyz;')
  }
  depth.customProgramCacheKey=()=>flex?'depart-shadow-flex':'depart-shadow'
  depth.onBeforeCompile=shader=>inject(shader)
  color.customProgramCacheKey=()=>key
  color.onBeforeCompile=(shader,renderer)=>{
    setup(shader,renderer)
    inject(shader,true)
    if(leg){
      // A landing-gear sample is indexed both by the rest position and by
      // its particular rail. Two cylinders can cross the same column.
      shader.vertexShader=shader.vertexShader
        .replace('uniform mat4 travelHome; uniform int travelLink;','flat out highp int travelLink;')
        .replace('vHome=travelLink==0?vSurface:(travelHome*vec4(transformed,1.)).xyz;',`
          travelLink=int(motionValue(7).x);
          vHome=(motionFrame(8)*vec4(position,1.)).xyz;`)
      shader.fragmentShader=shader.fragmentShader
        .replace('uniform int travelLink;','flat in highp int travelLink;')
    }
  }
  return {color,depth}
}

function join(list){
  let n=0,k=0
  for(const record of list){
    const g=record.part.geometry
    n+=g.attributes.position.count
    k+=g.index.count
  }
  const pos=new Float32Array(3*n),nor=new Int8Array(3*n)
  const ao=new Uint8Array(2*n),finish=new Uint16Array(n)
  const indices=n>65535?new Uint32Array(k):new Uint16Array(k)
  const ordinals=new Uint16Array(n)
  let v=0,i=0
  for(const {part,row} of list){
    const g=part.geometry,a=g.attributes,end=v+a.position.count
    pos.set(a.position.array,v*3)
    nor.set(a.normal.array,v*3)
    ao.set(a.access.array,v*2)
    finish.set(a.finish.array,v)
    ordinals.fill(row,v,end)
    const ix=g.index.array
    if(part.matrix.determinant()<0){
      for(let j=0;j<ix.length;j+=3){
        indices[i++]=v+ix[j];indices[i++]=v+ix[j+2];indices[i++]=v+ix[j+1]
      }
    }else for(let j=0;j<ix.length;j++)indices[i++]=v+ix[j]
    v=end
  }
  const geometry=new T.BufferGeometry()
  geometry.setIndex(new T.BufferAttribute(indices,1))
  geometry.setAttribute('position',new T.BufferAttribute(pos,3))
  geometry.setAttribute('normal',new T.BufferAttribute(nor,3,true))
  geometry.setAttribute('access',new T.BufferAttribute(ao,2,true))
  geometry.setAttribute('finish',new T.BufferAttribute(finish,1))
  geometry.setAttribute('rigRow',new T.BufferAttribute(ordinals,1))
  // Multi-part rig bounds vary with the active pose. Its meshes have
  // frustumCulled=false, but the renderer also uses a centre for sorting.
  geometry.computeBoundingSphere()
  return drawOnly(geometry)
}

// One texel per morph delta, identical to the full inspection path. Offsets
// are per source, so no additional texture layers or zero-filled shapes are
// needed for two neighbouring panels with different numbers of key poses.
function flexField(list,pixels){
  const source=part=>part.geometry.morphAttributes.position[0].field
  const total=list.reduce((n,r)=>n+source(r.part).span,0)
  const height=Math.ceil(total/2048)
  const values=new Uint16Array(2048*height*4)
  let v=0,start=0
  for(const {part,row} of list){
    const {count,layers,span,units,data}=source(part)
    const base=row*stride
    pixels[base+28]=start-v
    pixels[base+29]=layers
    pixels[base+30]=count
    pixels[base+31]=start+count*layers-1
    for(let i=0;i<layers;i++){
      const target=base+32+i*4
      pixels[target]=units[i*3]
      pixels[target+1]=units[i*3+1]
      pixels[target+2]=units[i*3+2]
    }
    values.set(data.subarray(0,span*4),start*4)
    start+=span
    v+=count
  }
  const field=new T.DataTexture(values,2048,height,T.RGBAIntegerFormat,T.UnsignedShortType)
  field.internalFormat='RGBA16UI'
  if(!window.LIGHT_TUNE?.retainCPU)field.onUpdate=t=>{t.image.data=null;t.onUpdate=null}
  field.needsUpdate=true
  return field
}

function payload(list){
  const pixels=new Float32Array(stride*list.length)
  const data=new T.DataTexture(pixels,rows,list.length,T.RGBAFormat,T.FloatType)
  const flex=list[0].part.morphTargetInfluences?flexField(list,pixels):null
  const geometry=join(list)
  const store={
    refs:0,geometry,pixels,data,flex,
    parts:list.map(o=>o.part.geometry.id),
    ids:list.map(o=>o.id),
    release(){
      if(--store.refs===0){
        data.dispose()
        flex?.dispose()
        geometry.dispose()
      }
    }
  }
  return store
}

function create(list,key,lighting,previous){
  const first=list[0].part
  const old=previous?.store
  const shared=old?.parts.length===list.length&&list.every((o,i)=>
    o.part.geometry.id===old.parts[i]&&o.id===old.ids[i])
  const store=shared?old:payload(list)
  store.refs++
  const {pixels,data,geometry,flex}=store
  const leg=list[0].tag!=null
  const {color,depth}=programs(first.material,data,leg&&lighting.active,flex)
  const mesh=new T.Mesh(geometry,color)
  mesh.customDepthMaterial=depth
  mesh.castShadow=first.castShadow
  mesh.receiveShadow=first.receiveShadow
  mesh.matrixAutoUpdate=false
  mesh.frustumCulled=false
  mesh.userData={moving:true,key,ids:store.ids}
  const sources=list.map(r=>r.source)
  if(leg&&lighting.active)for(let j=0;j<list.length;j++){
    const tag=list[j].tag
    const base=j*stride
    pixels[base+28]=tag
    lighting.matrices[tag].toArray(pixels,base+32)
  }
  let frame=-1
  return {
    mesh,store,
    update(position){
      if(frame===position)return
      frame=position
      // The visibility gates are shared by all members of this batch.
      mesh.visible=sources[0].visible
      if(!mesh.visible)return
      for(let j=0;j<sources.length;j++){
        const m=sources[j].matrix
        const base=j*stride
        m.toArray(pixels,base)
        const e=matrix.getNormalMatrix(m).elements
        for(let c=0;c<3;c++){
          const start=base+16+c*4
          pixels[start]=e[c*3]
          pixels[start+1]=e[c*3+1]
          pixels[start+2]=e[c*3+2]
        }
        if(flex){
          const w=sources[j].morphTargetInfluences
          for(let k=0;k<w.length;k++)pixels[base+35+4*k]=w[k]
        }
      }
      data.needsUpdate=true
    },
    dispose(){
      store.release()
      color.dispose()
      depth.dispose()
    }
  }
}

// Prepare a separate draw list. During a refinement the old list is still
// being played and cannot be rebound until its replacement has compiled.
export function linkRig(stage,model,primary,A){
  const opts=window.LIGHT_TUNE
  if(!stage.departure||opts?.rig===false||opts?.batches===false||stage.renderer.capabilities.maxVertexTextures<8)return
  const lighting=stage.radiance.landing
  const original=new Map()
  for(const o of primary.children){
    const id=o.userData.ids[0]
    if(!original.has(id)||o.morphTargetInfluences)original.set(id,o)
  }
  const groups=new Map()
  for(const part of model.children){
    const id=part.userData.ids[0],attr=part.geometry.attributes
    const props=A.items[id]?.props,mat=part.material
    const tag=props?.travel!=null?props.travel+1:null
    const source=original.get(id)
    const shape=part.morphTargetInfluences
    if(!source||part.isInstancedMesh||mat.transparent||mat.map||Array.isArray(mat)||
       part.userData.ids.length!==1||!part.castShadow||!part.receiveShadow||
       !attr.finish||!attr.access||!part.geometry.index||!(attr.normal?.array instanceof Int8Array)||
       (shape?(opts?.flex===false||!props?.shapes||shape.length>20||
        source.morphTargetInfluences?.length!==shape.length):tag==null&&!A.departure.drives[id]))continue
    const role=shape?'wing-'+(props.gate?.join('/')||'fixed'):tag==null?'pod':'leg'
    // Material programs gain bounce / hull lighting as the second pass
    // arrives. Both use the same geometric layout. Verify that every
    // member has the same program below before combining the draw.
    const key=role+':'+mat.customProgramCacheKey().replace(/[bh]/g,'')
    let list=groups.get(key)
    if(!list)groups.set(key,list=[])
    list.push({part,source,id,tag,row:list.length})
  }
  const map=model.airborne=new Map(),skip=new Set()
  for(const [key,list] of groups){
    if(list.length<3||list.length>stage.renderer.capabilities.maxTextureSize)continue
    if(list.some(x=>x.part.material.customProgramCacheKey()!==list[0].part.material.customProgramCacheKey()))continue
    const item=create(list,key,lighting,stage.horizon?.airborne?.get(key))
    map.set(key,item)
    for(const {part} of list)skip.add(part)
  }
  if(!map.size)return
  const filtered=model.children.filter(o=>!skip.has(o))
  model.clear()
  for(const o of filtered)model.add(o)
  for(const item of map.values())model.add(item.mesh)
}
