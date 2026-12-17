import fs from 'node:fs/promises'
import assert from 'node:assert/strict'
import { Matrix4 } from 'three'
import { FlightPath } from './flight-path.js'

const name=process.env.FLY_DATA||'build/flight50'
const a=JSON.parse(await fs.readFile(process.env.CATALOGUE||'build/web/manifest.json'))
const study=a.departure
const ids=a.scenes['50'].items
async function array(key){
  const b=await fs.readFile(name+key)
  return new Float32Array(b.buffer,b.byteOffset,b.byteLength/4)
}
const samples=await array('-web.bin')
const truth=await array('-web-weights.bin')
const stride=ids.length*17+1
assert.equal(samples.length%stride,0)
const batch=ids.map(id=>{
  const item=a.items[id]
  const matrix=new Matrix4()
  if(item.matrix)matrix.fromArray(item.matrix)
  const n=item.props?.shapes?.[1]
  return {matrix,userData:{ids:[id]},visible:true,morphTargetInfluences:n?new Float32Array(n):null}
})
const stage=new FlightPath(a)
stage.bind(batch)
assert.equal(stage.links.length,950+329)
assert.equal(stage.pods.length,16)
assert.equal(stage.gates.length,222)
assert.equal(study.samples.length,truth.length)
let tests=0,worst=0,part='',when=0,values=0
for(let off=0;off<samples.length;off+=stride){
  const n=samples[off]
  stage.pose(n)
  for(const [j,obj]of batch.entries()){
    const item=a.items[ids[j]]
    assert.equal(obj.visible,!!samples[off+1+j],item.name+' frame '+n)
    if(!obj.visible)continue
    for(const [i,v]of obj.matrix.elements.entries()){
      const err=Math.abs(v-samples[off+1+ids.length+16*j+i])
      assert(Number.isFinite(err))
      if(err>worst){worst=err;part=item.name;when=n}
    }
    tests++
  }
}
for(let n=1;n<=study.frames;n++){
  stage.pose(n)
  for(const [w,offset,count]of stage.surfaces){
    assert.equal(w.length,count)
    for(let i=0;i<count;i++){
      assert.equal(w[i],truth[(n-1)*study.width+offset+i])
      values++
    }
  }
}
assert.equal(values,truth.length)
const audit={samples:samples.length/stride,transforms:tests,shafts:12,engines:stage.pods.length/4,
             animated_meshes:stage.surfaces.length,frame_weights:values,gear:stage.legs.size,
             peak_component_error:worst,part,frame:when,visibility_errors:0}
console.log(audit)
assert(worst<.00015)
await fs.writeFile(name+'-web-check.json',JSON.stringify(audit,null,2)+'\n')
