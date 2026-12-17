// Run from the repository root with node viewer/skyway/takes/paths.mjs.
import assert from 'node:assert/strict'
import {inflateSync} from 'node:zlib'
import {readFile} from 'node:fs/promises'
import {Object3D,Vector3 as V} from 'three'
import {takes,parseTake,first,length} from '../flight/choices.js'
import {separate,releaseMotion} from '../flight/separation.js'

const base=process.env.FOLDER||'build/skyway'
const bytes=inflateSync(await readFile(base+'/air/cruise.jet'))
const {assembly}=JSON.parse(bytes.toString('utf8',4,4+bytes.readUInt32LE(0)))
const all=assembly.map(({code,delta})=>({code,delta:new V().fromArray(delta),
  motion:releaseMotion(code,assembly),obj:new Object3D()}))
assert.equal(takes.length,11)
assert.equal(all.length,60)
assert(first<5.74&&first+length>9.4)
for(const raw of ['-1','1.5','2.0','11','12','2e1','<script>','x',null,'',' 0'])assert.equal(parseTake(raw),null)
const signatures=[]
for(const [take,[label]] of takes.entries()){
  assert.equal(parseTake(String(take)),take)
  const signature=[]
  for(const piece of all){
    const {motion,code,delta,obj}=piece
    for(const t of [5.74,9.4]){
      separate(piece,t,take)
      const target=t<6?new V():delta
      const msg=label+' / '+code+' at '+t
      assert(obj.position.distanceTo(target)<1e-8,msg)
      assert(Math.abs(obj.quaternion.w-1)<1e-10,msg)
      separate(piece,t+(t<6?.0001:-.0001),take)
      assert(obj.position.distanceTo(target)<1e-6,msg+' boundary speed')
    }
    const test=(t,id=take)=>{
      separate(piece,t,id)
      obj.updateMatrix()
      return obj.matrix.elements.slice()
    }
    const earlier=test(7.21)
    test(8.42,(take+1)%takes.length)
    test(6.39)
    assert.deepEqual(test(7.21),earlier,'Seeking '+label+' / '+code)
    if(!take)assert.deepEqual(earlier,test(7.21,0))
    let previous
    const centre=new V(motion.joint.x,motion.joint.y,motion.joint.z)
    for(let i=0;i<442;i++){
      const t=5.74+i/120
      separate(piece,t,take)
      assert(Math.abs(obj.quaternion.lengthSq()-1)<1e-8,'Unit quaternion on '+code)
      const v=centre.clone().applyQuaternion(obj.quaternion).add(obj.position)
      assert(Number.isFinite(v.lengthSq()),label+' / '+code)
      if(previous)assert(previous.distanceTo(v)<2.95,'Discontinuous release on '+code+' / '+label+' at '+t)
      previous=v
      if(i%18===0)signature.push(v)
    }
  }
  for(const earlier of signatures){
    const distance=signature.reduce((total,v,i)=>total+v.distanceToSquared(earlier[i]),0)
    assert(Math.sqrt(distance/signature.length)>2.5,'Two motions are too similar, including '+label)
  }
  signatures.push(signature)
}
console.log(all.length+' assemblies × '+takes.length+' openings, continuous endpoints and reversible poses at 120 Hz')
