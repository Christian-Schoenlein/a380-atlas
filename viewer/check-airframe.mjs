import fs from 'node:fs/promises'
import assert from 'node:assert/strict'
import { Matrix4 } from 'three'
import { Airframe } from './airframe.js'

const name=process.env.RIG_DATA||'build/installed'
const a=JSON.parse(await fs.readFile(process.env.CATALOGUE||'build/web/manifest.json'))
const rig=a.motion
const keys=JSON.parse(await fs.readFile(name+'-web.json'))
const bytes=await fs.readFile(name+'-web.bin')
const samples=new Float32Array(bytes.buffer,bytes.byteOffset,bytes.byteLength/4)
const stride=keys.length*17+1
assert.equal(samples.length%stride,0)
const batched=keys.map(id=>{
  const item=a.items[id]
  const matrix=new Matrix4()
  if(item.matrix)matrix.fromArray(item.matrix)
  return {matrix,userData:{ids:[id]},visible:true}
})
const stage=new Airframe(a)
stage.bind(batched)
assert.equal(stage.shafts.length,408)
assert.equal(stage.panels.length,299)
let tests=0,worst=0,part='',when=0
for(let off=0;off<samples.length;off+=stride){
  const n=samples[off]
  const read=k=>rig.animation[k]?.[n-1]??0
  const p=Object.fromEntries(Object.keys(rig.keys).map(k=>[k,k.endsWith(' speed')?1:read(k)]))
  stage.setTurns(read)
  stage.pose(p)
  for(const [j,item]of batched.entries()){
    const label=a.items[keys[j]].name
    assert.equal(+!item.visible,samples[off+1+j],n+' '+label)
    if(!item.visible)continue
    for(const [i,v]of item.matrix.elements.entries()){
      const err=Math.abs(v-samples[off+1+keys.length+16*j+i])
      assert(Number.isFinite(err))
      if(err>worst){worst=err;part=label;when=n}
    }
    tests++
  }
}
console.log('Complete controls',tests,'visible poses in',samples.length/stride,'native measurements.',{worst,part,when})
assert(worst<.00015)
const commands=Object.fromEntries(a.workshop.channels.map(k=>[k,1]))
for(const [h,door,fan,aft,inner] of [[0,1,1,1,1],[.75,.36390625,.9133333333,.83414634146,1],[1,.115,.740,.575,.93]]){
  commands['High lift']=h
  stage.pose(commands)
  const expected={'Body gear doors':door,'E1 fan doors':fan,'E4 fan doors':fan,
    'E1 aft cowls':aft,'E4 aft cowls':aft,'E2 aft cowls':inner,'E3 aft cowls':inner}
  for(const [j,k]of a.workshop.channels.entries())
    assert(Math.abs(stage.gates.values[j]-(expected[k]??1))<.000001,k+' at '+h+' got '+stage.gates.values[j])
}
const audit={samples:samples.length/stride,transforms:tests,shafts:stage.shafts.length,panels:stage.panels.length,
             peak_component_error:worst,part,frame:when,visibility_errors:0}
await fs.writeFile(name+'-web-check.json',JSON.stringify(audit,null,2)+'\n')
