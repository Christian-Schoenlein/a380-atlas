// Compare the finished, compressed camera packets with independently
// instantiated interactive parts. This runs on the public Flight 7 assets.
import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import path from 'node:path'
import {createHash} from 'node:crypto'
import {inflateSync} from 'node:zlib'
import {MeshoptDecoder} from 'meshoptimizer'
import * as T from 'three'
import {surveys} from './sources.mjs'
import {carafes} from '../inspector/carafes.js'
import {roses} from '../inspector/cabin-detail-roses.js'
import {carrier,centreSeal,sills} from '../cockpit/windshield.js'
import {fitLegends} from '../cockpit/hardware.js'
import {selector,domeLight} from '../cockpit/selector.js'

const folder=process.env.FOLDER||'build/skyway'
const file=name=>readFile(path.join(folder,'details',name))
const files=JSON.parse(await file('shots.json'))
const {views,data:{items},geometryFor}=await surveys(folder)
await MeshoptDecoder.ready
const version=bytes=>createHash('sha256').update(bytes).digest('hex').slice(0,12)
const header=b=>JSON.parse(b.subarray(4,b.readUInt32LE(0)+4))
const common=inflateSync(await file(files.surface))
assert.equal(files.surface,'surface-'+version(common)+'.bin')
assert.equal(common.length,48**3+256**2)
let before=0,after=0,shared=0,checked=0
const matched=[]

function layout({v,n,vs,is,...part}){
  return part
}

// Match positions on the packet's own 16-bit grid with the same finish.
// The exporter is free to reorder vertices, batch parts and add AO samples.
function verify({min,span,stride},bytes){
  const pos=new Uint16Array(bytes.buffer),found=new Map()
  const key=(x,y,z)=>x+65536*y+2**32*z
  for(let i=0;i<bytes.length;i+=stride){
    const id=bytes[i+11],j=i/2
    if(!found.has(id))found.set(id,new Set())
    found.get(id).add(key(pos[j],pos[j+1],pos[j+2]))
  }
  return (g,matrix,start=0,allowRounding=false)=>{
    const {position,finish}=g.attributes,pt=new T.Vector3()
    let count=0
    for(const i of new Set(g.index.array)){
      if(i<start)continue
      pt.fromBufferAttribute(position,i).applyMatrix4(matrix)
      const [x,y,z]=pt.toArray().map((v,j)=>Math.round((v-min[j])*65535/span[j]))
      const set=found.get(finish.getX(i))
      let match=set?.has(key(x,y,z))
      // Label anchors make a second trip through the quantised grid.
      if(!match&&allowRounding){
        for(let a=-1;a<=1;a++)for(let b=-1;b<=1;b++)for(let c=-1;c<=1;c++)
          match||=set?.has(key(x+a,y+b,z+c))
      }
      assert(match,'Missing '+g.name+' vertex at '+pt.toArray())
      count++
    }
    assert(count>0,g.name+' has no checked vertices')
    checked+=count
    return count
  }
}

function inspect(name,p,runs,bytes){
  if(name==='cockpit'&&p.texture<0){
    const check=verify(p,bytes)
    const port=p.spin==='Port'
    const cap=carrier(undefined,port?-1:1)
    cap.updateMatrixWorld()
    check(cap.geometry,cap.matrixWorld)
    matched.push(p.spin)
    for(const mesh of [centreSeal(),sills()]){
      mesh.updateMatrixWorld()
      const g=mesh.geometry,ix=g.index.array,y=new T.Vector3(),included=[]
      const side=i=>y.fromBufferAttribute(g.attributes.position,i).applyMatrix4(mesh.matrixWorld).y
      for(let i=0;i<ix.length;i+=3)if((side(ix[i])+side(ix[i+1])+side(ix[i+2])<0)===port)
        included.push(ix[i],ix[i+1],ix[i+2])
      g.setIndex(included)
      check(g,mesh.matrixWorld)
    }
    if(!port){
      const {group}=selector()
      const dome=domeLight(group).geometry
      dome.setAttribute('finish',new T.Uint16BufferAttribute(new Uint16Array(dome.attributes.position.count).fill(94),1))
      group.updateMatrixWorld()
      group.traverse(o=>{if(o.isMesh)check(o.geometry,o.matrixWorld)})
    }
  }
  for(const [id] of runs){
    if(id<0)continue
    const item=items[id],matrix=new T.Matrix4()
    if(item.matrix)matrix.fromArray(item.matrix)
    const high=name!=='aisle'&&name!=='cabin'
    const pots=item.name.endsWith(' • Beverage')
    const bouquet=item.name.endsWith(' • Rose vanity')
    const labels=name==='cockpit'&&p.alpha&&/Independent standby|Masters • engine start|ECAM • system selection/.test(item.name)
    if(!labels&&(p.texture>=0||!pots&&!bouquet&&item.name!=='1A'))continue
    const d=geometryFor(id,high?'h':'l').find(o=>labels?o.tex===17:!o.uv&&!o.alpha)
    const g=new T.BufferGeometry(),access=new Uint8Array(d.finish.length*2).fill(255)
    g.name=item.name
    g.userData.prism=high?64:0
    for(const [key,array,width,norm] of [
      ['position',d.position,3,false],['normal',d.normal,3,true],
      ['finish',d.finish,1,false],['access',access,2,true]
    ])g.setAttribute(key,new T.BufferAttribute(array,width,norm))
    g.setIndex(new T.BufferAttribute(d.index,1))
    if(labels){
      let moved=0
      const pos=g.attributes.position
      fitLegends(item.name,pos,matrix,()=>{moved++;return pos})
      assert.equal(moved,item.name.includes('Masters')?8:item.name.includes('standby')?4:2)
    }else if(pots)carafes(g,d,access)
    else roses(g,d,bouquet?'bouquet':item.name)
    const count=verify(p,bytes)(g,matrix,labels||pots?0:d.finish.length,labels)
    matched.push(name)
    console.log(name,item.name,count,'matching vertices')
  }
}

for(const {name,bytes,parts} of views){
  const raw=inflateSync(bytes),base=header(raw)
  const data=files[name]?await file(files[name]):bytes
  if(files[name])assert.equal(files[name],name+'-'+version(data)+'.mesh')
  before+=bytes.length
  after+=data.length
  const bundle=inflateSync(data),shot=header(bundle)
  assert.deepEqual(shot.textures,base.textures)
  assert.deepEqual(shot.parts.map(layout),base.parts.map(layout))
  let at=4+bundle.readUInt32LE(0)
  for(const [j,p] of shot.parts.entries()){
    const buffer=new Uint8Array(p.v*p.stride),ix=new Uint32Array(p.n)
    MeshoptDecoder.decodeVertexBuffer(buffer,p.v,p.stride,bundle.subarray(at,at+=p.vs))
    MeshoptDecoder.decodeIndexBuffer(new Uint8Array(ix.buffer),p.n,4,bundle.subarray(at,at+=p.is))
    assert(p.n%3===0&&ix.every(i=>i<p.v))
    inspect(name,p,parts[j],buffer)
  }
  if(shot.surface){
    assert.equal(shot.surface,files.surface)
    assert(raw.subarray(-common.length).equals(common))
    shared++
  }
  assert(bundle.subarray(at).equals(name==='aisle'?common:Buffer.alloc(0)))
}
assert.equal(shared,5)
assert.deepEqual(matched,['Port','Fixed','cockpit','cockpit','cockpit','aisle','galley','washroom','cabin'])
assert(after<before)
console.log(views.length,'views,',checked,'matching vertices,',before-after,'bytes saved')
