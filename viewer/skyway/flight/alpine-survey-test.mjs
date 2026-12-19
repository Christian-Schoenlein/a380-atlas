import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {survey} from './alpine-survey.js'

// Check the linear-time skyline calculation against independent sightlines
// across both sample pitches, including rays that cross the grid transition.
const bytes=gunzipSync(readFileSync(new URL('./terrain/mont-blanc.dem',import.meta.url)))
const size=1664,length=size*size,job=survey(bytes)
let frame
do{frame=job.next()}while(!frame.done)
const {relief,skyline}=frame.value
const metres=i=>(i-832)*25+125*Math.sign(i-832)*Math.max(0,Math.abs(i-832)-560)
const height=k=>relief[4*k]*32+relief[4*k+1]/8
const along=i=>i+1
const back=i=>i-1
let checked=0
for(const x of [0,20,271,272,273,300,551,794,831,832,1111,1391,1392,1393,1558,1663]){
  for(let y=0;y<size;y+=17){
    const j=y*size+x
    const here=height(j)
    for(const [coordinate,step,stride,encoded] of [
      [x,back,1,relief[j*4+2]],[x,along,1,skyline[j*2]],[y,along,size,skyline[j*2+1]]
    ]){
      let highest=0
      for(let k=step(coordinate);k>=0&&k<size;k=step(k)){
        const rise=height(j+stride*(k-coordinate))-here
        const run=Math.abs(metres(k)-metres(coordinate))
        if(rise>0)highest=Math.max(highest,255*rise/(rise+run))
      }
      assert.equal(encoded,Math.round(highest))
      checked++
    }
  }
}
assert.throws(()=>survey(bytes.subarray(1)).next(),/Incomplete/)
console.log(checked,'horizon samples matched exhaustive terrain rays')
