// Bind the camera bakes to the same physical parts as the streamed model.
// All matching, trimming and fitting happen here, never in the render loop.
import {createHash} from 'node:crypto'
import {readFile,writeFile} from 'node:fs/promises'
import {deflateSync} from 'node:zlib'
import path from 'node:path'
import * as T from 'three'
import {MeshoptSimplifier} from 'meshoptimizer'
import {fitting,finishFitting,fitHardware} from '../inspector/fittings.js'
import {landingPart,refit,portal} from '../inspector/landing/geometry.js'
import {buildReturn} from '../stream/cabin-shell.js'
import {fitLegends} from '../cockpit/hardware.js'
import {centreSeal,sills,carrier} from '../cockpit/windshield.js'
import {selector,domeLight} from '../cockpit/selector.js'
import {repack} from './batch.mjs'
import {surveys} from './sources.mjs'
import {brewLight} from './contact.mjs'

// Preserve the baked light on the existing surfaces. New vertices
// use the same material and ambient occlusion as the interactive object,
// exposed to match the room. Specular highlights still move with the eye.
function illumination(name,finishes){
  const swatch=finishes.map(c=>c.slice(0,3).map(v=>255*Math.sqrt(v)))
  return (id,ao,old)=>{
    if(old)return swatch[id].map((v,i)=>old[i]*v/Math.max(1,swatch[old[3]][i]))
    if(id===235)return [18+48*ao,32+72*ao,11+31*ao]
    if(id===236||id===237)return [24+(id===237?143:172)*ao,3+30*ao**3,12+34*ao**2]
    const c=swatch[id]
    if(name==='cockpit')return c.map(v=>v*(.34+.57*ao))
    if(name==='aisle')return c.map((v,i)=>v*(.24+.44*ao)*[1,.965,.91][i])
    if(id===189||id===199){
      const rubber=id===189
      return [1,.948,.893].map(v=>v*((rubber?22:25)+ao*(rubber?28:40)))
    }
    return c.map((v,i)=>v*(.35+.66*ao)*[1,.942,.866][i])
  }
}

// Transfer the baked light, never the old topology. Keep the two sides of
// a stamped sheet separate by including the normal in the sample distance.
function transferLight(survey,source,object){
  const donors=new Map()
  for(const [i,id] of survey.finish.entries()){
    if(!donors.has(id))donors.set(id,[])
    donors.get(id).push(i)
  }
  const bytes=new Uint8Array(object.finish.length*12)
  const {position:p,normal:n}=survey,{position:q,normal:m}=object
  for(const [i,id] of object.finish.entries()){
    const b=3*i
    let best=Infinity,from=0
    for(const j of donors.get(id)||[]){
      const a=3*j
      const d=(p[a]-q[b])**2+(p[a+1]-q[b+1])**2+(p[a+2]-q[b+2])**2
      if(d>best)continue
      const cost=d+(.028/127)**2*((m[b]-n[a])**2+(m[b+1]-n[a+1])**2+(m[b+2]-n[a+2])**2)
      if(cost<best){best=cost;from=j}
    }
    if(!Number.isFinite(best))throw Error('Missing lighting for appliance finish '+id)
    bytes.set(source.subarray(12*from+8,12*from+12),12*i+8)
  }
  return bytes
}

function trim(g,keep){
  const {array:ix}=g.index
  const indices=[]
  for(let i=0;i<ix.length;i+=3){
    const a=ix[i],b=ix[i+1],c=ix[i+2]
    if(keep(a,b,c))indices.push(a,b,c)
  }
  g.setIndex(indices)
}

function fixtures(p,entry,write){
  if(entry){
    // At the far end of the aisle use the same sub-pixel tolerance as
    // the surrounding cabin. Preserve the opening and the grab rails.
    const door=portal(),{position,normal}=door.attributes
    const n=Float32Array.from(normal.array,value=>value/127)
    const [indices]=MeshoptSimplifier.simplifyWithAttributes(door.index.array,position.array,3,
      n,3,[.0017,.0017,.0017],null,3*Math.floor(door.index.count*.101/3),.0027,['ErrorAbsolute','Prune'])
    door.setIndex(new T.BufferAttribute(indices,1))
    write(door,new T.Matrix4())
    const jambs=buildReturn(),pos=jambs.attributes.position
    // The top of the return is behind the ceiling and outside this crop.
    trim(jambs,(a,b,c)=>Math.max(pos.getZ(a),pos.getZ(b),pos.getZ(c))<=p.min[2]+p.span[2])
    write(jambs,new T.Matrix4())
    return
  }
  // The left liner and linkage travel with the pressure shell during
  // the approach. Split both new seals by the same plane as the frame.
  const port=p.spin==='Port'
  for(const mesh of [centreSeal(),sills()]){
    mesh.updateMatrixWorld()
    const pos=mesh.geometry.attributes.position,y=new T.Vector3()
    const lateral=i=>y.fromBufferAttribute(pos,i).applyMatrix4(mesh.matrixWorld).y
    trim(mesh.geometry,(a,b,c)=>(lateral(a)+lateral(b)+lateral(c)<0)===port)
    write(mesh.geometry,mesh.matrixWorld)
  }
  const cap=carrier(undefined,port?-1:1)
  cap.updateMatrixWorld()
  write(cap.geometry,cap.matrixWorld)
  if(port)return
  const {group}=selector()
  const dome=domeLight(group)
  const g=dome.geometry
  const count=g.attributes.position.count
  g.setAttribute('finish',new T.Uint16BufferAttribute(new Uint16Array(count).fill(94),1))
  g.setAttribute('access',new T.BufferAttribute(new Uint8Array(count*2).fill(206),2,true))
  group.updateMatrixWorld()
  group.traverse(mesh=>{if(mesh.isMesh)write(mesh.geometry,mesh.matrixWorld)})
}

function assemble(name,{items,finishes},geometryFor){
  const shade=illumination(name,finishes)
  return (p,runs)=>{
    // The lower deck and engine use response classes instead of the
    // original finish IDs. Their source meshes have no refitted geometry.
    if(['crew','cargo','engine'].includes(name))return
    const opaque=p.texture<0&&!p.alpha
    const deck=name==='cockpit'
    const plan=new Map()
    let entry=false
    for(const [id] of runs){
      if(id<0)continue
      const item=items[id],kind=opaque&&fitting(item.name),landing=landingPart(item.name)
      if(landing==='entry'&&opaque)entry=true
      if(landing||kind&&kind!=='reveal'||deck&&!opaque)plan.set(id,{item,kind,landing})
    }
    if(!plan.size&&!(deck&&opaque))return
    return {
      item(dest,id,bytes,index){
        if(!plan.has(id))return
        const {item,kind,landing}=plan.get(id)
        const matrix=new T.Matrix4()
        if(item.matrix)matrix.fromArray(item.matrix)
        const survey=dest.local(matrix,bytes,index)
        const high=name==='galley'||name==='washroom'
        const d=kind==='beverage'?geometryFor(id,high?'h':'l').find(o=>!o.alpha&&!o.uv):survey
        if(d!==survey)bytes=transferLight(survey,bytes,d)
        const g=new T.BufferGeometry()
        g.name=item.name
        g.userData.prism=high?64:0
        const access=new Uint8Array(d.finish.length*2).fill(255)
        if(landing)refit(landing,g,d)
        if(kind)finishFitting(kind,d,access)
        for(const [key,array,width,norm] of [
          ['position',d.position,3,false],['normal',d.normal,3,true],
          ['finish',d.finish,1,false],['access',access,2,true]
        ])g.setAttribute(key,new T.BufferAttribute(array,width,norm))
        g.setIndex(new T.BufferAttribute(d.index,1))
        if(kind)fitHardware(kind,g,d,access)
        if(kind==='beverage'&&high)bytes=brewLight(g,bytes,shade)
        if(deck&&d.uv&&d.finish[0]===95){
          const pos=g.attributes.position
          fitLegends(item.name,pos,matrix,()=>pos)
        }
        dest.write(g,matrix,shade,{bytes,transformNormals:!!landing||d!==survey})
        return true
      },
      extra(dest){
        if(entry||deck&&opaque)fixtures(p,entry,(g,matrix)=>dest.write(g,matrix,shade))
      }
    }
  }
}

export async function assembleDetails(target){
  await MeshoptSimplifier.ready
  const {views,data,geometryFor}=await surveys(target)
  const folder=path.join(target,'details'),files={}
  // Both edits visit the aisle first. Keep the common grain in that
  // packet. Independent seeks can load the same bytes on their own.
  let shared
  for(const view of views){
    const {name}=view
    const bytes=await repack(view,assemble(name,data,geometryFor),grain=>{
      if(name==='aisle'){
        shared=grain
        files.surface='surface-'+createHash('sha256').update(grain).digest('hex').slice(0,12)+'.bin'
      }else if(shared?.equals(grain))return files.surface
      else throw Error('Mismatched surface map in '+name)
    })
    if(bytes===view.bytes)continue
    const version=createHash('sha256').update(bytes).digest('hex').slice(0,12)
    files[name]=name+'-'+version+'.mesh'
    await writeFile(path.join(folder,files[name]),bytes)
    if(process.env.DEBUG)console.log(name,bytes.length-view.bytes.length,'bytes')
  }
  if(shared)await writeFile(path.join(folder,files.surface),deflateSync(shared,{level:9}))
  await writeFile(path.join(folder,'shots.json'),JSON.stringify(files))
  return files
}

export async function shotFile(folder,name){
  const files=await readFile(path.join(folder,'shots.json'),'utf8').then(JSON.parse,error=>{
    if(error.code==='ENOENT')return {}
    throw error
  })
  return path.join(folder,files[name]||name+'.mesh')
}

if(import.meta.main)await assembleDetails(process.env.FOLDER||'build/skyway')
