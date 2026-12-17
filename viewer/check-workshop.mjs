import fs from 'node:fs/promises'
import assert from 'node:assert/strict'
import { Mechanisms } from './actuators.js'

const name=process.env.SHOP_DATA||'build/workshop'
const meta=JSON.parse(await fs.readFile(name+'.json','utf8'))
const study=process.env.CATALOGUE?
   JSON.parse(await fs.readFile(process.env.CATALOGUE,'utf8')).workshop:meta
const engine=new Mechanisms(study)
const bytes=await fs.readFile(name+'-truth.bin')
const tape=new Float64Array(bytes.buffer,bytes.byteOffset,bytes.byteLength/8)
const n=study.nodes.length,c=study.channels.length,stride=c+n*17
assert.equal(tape.length%stride,0)
const worst={error:0,name:'',row:0}
let transforms=0
for(let k=0;k<tape.length;k+=stride){
  engine.values.set(tape.subarray(k,k+c))
  engine.pose()
  const ref=k+n+c
  for(const {node,name} of meta.items){
    transforms++
    const m=engine.world[node].elements
    assert.equal(+!engine.visible[node],tape[k+c+node],name+' in sample '+k/stride)
    for(let i=0;i<16;i++){
      const delta=Math.abs(m[i]-tape[ref+node*16+i])
      assert(Number.isFinite(delta),name)
      if(delta>worst.error)Object.assign(worst,{error:delta,name,row:k/stride})
    }
  }
}
assert(worst.error<.00015,JSON.stringify(worst))
console.log('Three.js pose replay',transforms,'placements, all visibility flags correct.',worst)
