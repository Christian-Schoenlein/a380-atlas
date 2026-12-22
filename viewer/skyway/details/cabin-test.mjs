// Run against the same built packets and worker the Explore intro requests.
import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import {inflateSync} from 'node:zlib'
import {Group,Mesh,Vector3,Quaternion} from 'three'
import {weaveMap} from '../../cabin-weave.js'
import {arrangement} from './cabin-roses.js'
import {serviceMirror} from './service/lighting.js'
import {test,home,FOLDER} from '../qa.mjs'

const group=new Group(),source=new Mesh()
group.add(source)
serviceMirror(group)
assert.equal(group.children.length,3)
for(const [i,y] of [.9835,1.136].entries()){
 const copy=group.children[i+1]
 assert.equal(copy.geometry,source.geometry)
 assert.equal(copy.material,source.material)
 const p=new Vector3(10.829,y,9.45)
 assert.ok(copy.localToWorld(p.clone()).distanceTo(p)<1e-6)
 p.y+=.31
 assert.ok(Math.abs(copy.localToWorld(p).y-(y-.31))<1e-6)
 if(i)assert.ok(copy.frustumCulled&&copy.boundingSphere.containsPoint(new Vector3(10.9329,y,9.45)))
}

await test(async({page})=>{
 await page.route(home+'fixture',r=>r.fulfill({contentType:'text/html',body:'<!doctype html>'}))
 await page.goto(home+'fixture')
 for(const [name,weave] of [['washroom',true],['aisle',true],['cabin',true],['galley',true],['cabin',false]]){
  const bytes=inflateSync(await readFile(FOLDER+'/details/'+name+'.mesh'))
  const scan=bytes.subarray(-(256**2))
  const expected=!weave||name==='galley'?scan:weaveMap(scan,1)
  const facts=await page.evaluate(({name,weave})=>new Promise((resolve,reject)=>{
   const w=new Worker('details/decoder.js'+(weave?'?v=2':''))
   w.onerror=e=>reject(Error(e.message))
   w.onmessage=({data})=>{
    w.terminate()
    if(data.error)return reject(Error(data.error))
    const p=data.parts.find(p=>p.texture===-1)
    const ix=new (p.v>65535?Uint32Array:Uint16Array)(p.index)
    const xyz=new Uint16Array(p.vertices),tags=new Uint8Array(p.attributes)
    let petals=0,leaves=0,closest=Infinity
    if(name==='washroom')for(const i of ix){
     const id=tags[i*6+5]
     if(id<235||id>237)continue
     if(id!==235)petals++
     else leaves++
     closest=Math.min(closest,p.min[1]+p.span[1]*xyz[3*i+1]/65535)
    }
    const map=new Uint8Array(data.grain,48**3)
    let hash=0
    for(const byte of map)hash=Math.imul(hash^byte,16777619)
    resolve({length:map.length,hash,petals,leaves,closest,valid:ix.length===p.n&&ix.every(i=>i<p.v)})
   }
   w.postMessage({name,base:'./',cabinDetails:weave||undefined})
  }),{name,weave})
  assert.equal(facts.length,expected.length)
  assert.equal(facts.hash,expected.reduce((h,b)=>Math.imul(h^b,16777619),0))
  assert.ok(facts.valid)
  if(name==='washroom'){
   const shape=arrangement(true,true,Vector3,Quaternion)
   assert.equal(facts.petals+facts.leaves,shape.index.length,'Unexpected geometry left in bouquet')
   assert.ok(facts.petals>20000*3)
   assert.ok(facts.closest>.9835,'Bouquet crosses the glass')
  }
  console.log(name,weave?'current':'legacy','indices and weave verified',facts.petals/3,'petal faces')
 }
})
