// Run from the repository root with FOLDER=build/flight7.
import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import {inflateSync} from 'node:zlib'
import {timeline} from './director.js'
import {cuts,duration,sequence,stages,transport,cue,launch,flyout,playable} from './launch.js'
import {defaultTake} from './choices.js'

const folder=process.env.FOLDER||'build/skyway'
const bytes=inflateSync(await readFile(folder+'/air/cruise.jet'))
const meta=JSON.parse(bytes.toString('utf8',4,4+bytes.readUInt32LE(0)))
const interval=1/120
const close=(a,b)=>assert(Math.abs(a-b)<1e-7,a+' vs '+b)
assert.equal(duration,40)
assert.equal(sequence.length,new Set(sequence).size)
assert.deepEqual(sequence,['bank','decks','far','ribs','engine','cockpit','section',
  'aisle','galley','cargo','crew','washroom','cabin','window'])
const loaded=new Set()
for(const [id,,at] of stages){
  assert(playable(at-interval,loaded),id+' was needed too early')
  assert(!playable(at,loaded),'unloaded '+id)
  loaded.add(id)
  assert(playable(at,loaded))
}
assert(playable(20,new Set(['section'])))
assert(playable(30,new Set(['crew'])))
assert(!playable(34,new Set(['window'])))
assert(playable(39,new Set(['bank','far'])))
for(let t=0;t<cuts.section;t+=interval){
  close(cue(transport(t)),t)
  const speed=(transport(t+interval)-transport(t))/interval
  assert(speed>0&&speed<2.1,'Invalid camera speed at '+t)
}
const marks=[[17.2,'cockpit'],[18.75,'section'],[23.99,'section'],[24,'aisle'],
  [26.875,'galley'],[28.125,'cargo'],[29.375,'crew'],[30.625,'washroom'],
  [31.875,'cabin'],[33.75,'window'],[37.5,undefined]]
for(const aspect of [390/844,1,1.1,16/10,16/9,2.4]){
  const stage={camera:{aspect},direct:(t,time,x,y,e)=>timeline(aspect,meta,time,t,x,y,e)}
  const sample=t=>launch(stage,t,9+t,.19,-.4,9)
  const first=stage.direct(0,9,.19,-.4).view
  const shot=sample(0).view
  for(const key of ['yaw','bank','alt','width','distance','sx','sy'])close(shot[key],first[key])
  assert.equal(sample(7).take,defaultTake)
  assert.deepEqual(sample(duration).view,flyout(aspect))
  assert.equal(sample(duration).dusk,0)
  for(const [t,name] of marks){
    assert.equal(sample(t).detail,name,t+'s')
    const snapshot=structuredClone(sample(t))
    sample(8.15)
    sample(37.96)
    assert.deepEqual(sample(t),snapshot,'seek must be deterministic')
  }
  for(let i=0;i<=duration/interval;i++){
    const t=i*interval,frame=sample(t)
    assert(!frame.into,'Unexpected dissolve at '+t)
    assert(frame.view||frame.passage||frame.detail,'Missing camera at '+t)
    if(frame.view)assert(frame.view.width>0&&frame.view.distance>0)
    if(frame.passage)assert(frame.passage.height>0&&frame.passage.eye.every(Number.isFinite))
    else if(frame.detail)assert(frame.progress>=0&&frame.progress<=(frame.detail==='section'?5.25:1))
  }
}
console.log('Launch camera, asset deadlines, cuts, scan and handoff passed at 6 aspect ratios')
