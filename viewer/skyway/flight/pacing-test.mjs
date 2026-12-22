// Run with Node. Replay cold starts and the staggered worker downloads on
// a virtual clock, independently of the rendering machine's performance.
import assert from 'node:assert/strict'
import {pace,sequence} from './pacing.js'
import {cuts,duration,stages,cue} from './launch.js'
import {arrange} from './phrases.js'
const releaseMarks=[cue(6.8),cue(8.35)]

let wall=0
globalThis.location={href:'https://a380.test/'}
let entries=[]
globalThis.performance={now:()=>wall*1000,getEntriesByName:()=>entries}
// Whether the aircraft preloaded before the player or spent time queued
// after it started, the opening tempo should reflect the full wait.
function openingRate(playerStart,requestStart){
  wall=3.51
  entries=[{startTime:requestStart*1000,responseEnd:3380}]
  const p=pace(new Set(),playerStart)
  p.begin('bank')
  wall+=1.57
  p.reset(true)
  return p.softLimit(0,1/60)
}
const opening=openingRate(0,0)
assert(opening<.3)
assert.equal(openingRate(2,0),opening,'Lost preload time')
assert.equal(openingRate(0,3.18),opening,'Lost queued time')
entries=[]

// The score runs independently of the animation frames. WebKit exposes
// its time in audio quanta. Include long frames and a delayed first bar.
const simulate=({lead,cruise,queue,score},hz,quantum=0,late=0)=>{
  assert.equal(queue.length,sequence.length)
  wall=0
  const loaded=new Set(),p=pace(loaded,-cruise)
  let t=0,next=0,stalled=0,started=false,tick,delay=0,now=0
  const marks=new Map()
  p.begin(sequence[0])
  while(t<duration){
    assert(wall<200,'Tour failed to finish at '+t)
    while(next<sequence.length&&queue[next]<=wall){
      const key=sequence[next++]
      p.end(key);loaded.add(key)
      if(next<sequence.length)p.begin(sequence[next])
    }
    if(wall>=lead){
      if(!started){
        p.reset(score)
        started=true
        if(score)tick=arrange(0,p,(at,end,extra)=>{
          assert(at-now>.06,'Missed audio scheduling deadline')
          assert(Math.abs(at-end-delay)<.001,'Off-grid edit')
          delay+=extra
        })
      }
      const rate=p.softLimit(t,1/hz)
      assert(rate>=.11999&&rate<=1.00001,'Camera speed out of range')
      now=wall-lead
      if(quantum)now=Math.floor(now/quantum)*quantum
      const to=tick?tick(now,now>=late):t+rate/hz
      assert(to>=t-1e-6,'Reversed camera at '+t+' → '+to)
      assert(to-t<.105,'Jumped camera at '+t+' → '+to)
      if(next<sequence.length&&to>=stages[next][2])stalled+=1/hz
      else t=to
      for(const mark of [...releaseMarks,cuts.pull,cuts.wide,cuts.cockpit,5.625,8.75,cuts.section,cuts.exit,39.84]){
        if(!marks.has(mark)&&t>=mark){
          marks.set(mark,wall)
          if(tick&&[5.625,8.75,cuts.section,cuts.exit,39.84].includes(mark))
            assert(Math.abs(t+delay-now)<.012,'Missed musical cue at '+mark)
        }
      }
    }
    wall+=1/hz
  }
  return {dive:marks.get(cuts.cockpit)-marks.get(cuts.wide),
    release:marks.get(releaseMarks[1])-marks.get(releaseMarks[0]),elapsed:wall-lead,stalled}
}
// Simulate the original cold-start traces below with the section
// packet inserted after the cockpit and the studies in launch order.
function reorder(times,mbps){
  const queue=times.slice(0,6)
  let t=times[5]+stages[6][1]*8/mbps+.065
  queue.push(t)
  for(const i of [6,7,11,12,8,9,10])queue.push(t+=times[i]-times[i-1])
  return queue
}
const traces={
  // Rotation cold starts with the geometry deadlines from throttled playback.
  '3 Mbps slow decoder':{score:true,lead:1.573,cruise:5.663,queue:[4.522,13.62,17.072,23.469,30.276,41.281,45.237,52.711,55.759,58.518,61.11,63.498,66.99,67.04]},
  '5 Mbps slow decoder':{score:true,lead:1.579,cruise:3.386,queue:[2.139,8.289,10.389,14.268,18.48,25.294,27.708,32.305,34.269,36.027,37.692,39.221,41.419,41.469]},
  loaded:{lead:1,cruise:.085,queue:sequence.map((_,i)=>.012*(i+1))},
  'warm replay':{score:true,lead:1,cruise:.085,queue:sequence.map((_,i)=>.012*(i+1))},
  'late cockpit':{score:true,lead:.5,cruise:.14,queue:sequence.map((key,i)=>.04*(1+i)+(i>=5?21.1:0))},
  '10 Mbps':{lead:.79,cruise:1.28,queue:[1.02,3.21,4.32,6.39,8.64,12.26,14.77,15.91,16.86,18.1,18.14,19.21,20.28]},
  '5 Mbps':{lead:.9,cruise:3,queue:[1.98,6.14,8.31,12.31,16.61,23.51,28.31,30.36,32.07,34.4,34.44,36.34,38.17]},
  '3 Mbps':{lead:.79,cruise:5.25,queue:[3.22,10.02,13.57,20.14,27.17,38.45,46.27,49.53,52.23,55.98,56.02,59.07,61.98]},
  // Cold first taps measured on the public launch edit with the concurrent
  // audio request. Use the actual packet order and no audio startup grace.
  '10 Mbps scored':{score:true,lead:1.595,cruise:1.697,queue:[1.038,4.07,5.204,7.247,9.496,13.12,14.563,17.08,18.194,19.244,20.244,21.196,22.422,22.472]},
  '5 Mbps scored':{score:true,lead:1.591,cruise:3.38,queue:[2.155,7.571,9.738,13.746,18.028,24.887,27.702,32.495,34.528,36.428,38.229,39.927,42.206,42.256]},
  '3 Mbps scored':{score:true,lead:1.599,cruise:5.651,queue:[4.574,12.44,15.956,22.503,29.404,40.488,44.788,52.491,55.631,58.551,61.337,63.9,67.456,67.506]}
}
for(const [name,trace] of Object.entries(traces))for(const hz of [30,60,120]){
  const values=simulate(name==='loaded'||trace.score?trace:{...trace,queue:reorder(trace.queue,parseInt(name))},hz)
  console.log(name,hz+' Hz',Object.fromEntries(Object.entries(values).map(([k,v])=>[k,+v.toFixed(3)])))
  assert(values.dive<2.85,'The bank lost its acceleration at '+name)
  assert(values.release<2.1,'The separation lost its acceleration at '+name)
  assert(values.stalled<.145,'A buffer indicator would appear at '+name)
  if(trace.score)assert.equal(values.stalled,0,'Cold start stalled at '+name)
  if(name==='loaded'||name==='warm replay')assert(Math.abs(values.elapsed-duration)<2/hz)
}

// The display module overlaps the mesh. On success it saves about
// 0.36 MB. A stalled module may add 250 ms before the old atlas and
// another 100 ms of setup. Neither path should interrupt the dive.
for(const name of ['3 Mbps','5 Mbps','10 Mbps','3 Mbps scored','5 Mbps scored','10 Mbps scored']){
  const trace=traces[name],mbps=parseInt(name)
  const base=trace.score?trace.queue:reorder(trace.queue,mbps)
  const cockpit=sequence.indexOf('cockpit')
  for(const delta of [-.36*8/mbps,.35]){
    const queue=base.map((t,i)=>i<cockpit?t:t+delta)
    for(const hz of [30,60,120]){
      const {stalled,dive}=simulate({...trace,queue},hz)
      assert.equal(stalled,0,'Cockpit artwork blocked '+name)
      assert(dive<2.85,'The cockpit approach slowed at '+name)
    }
  }
}

for(const hz of [24,30,50,59.94,60,90,120]){
  for(const name of ['3 Mbps slow decoder','5 Mbps slow decoder','10 Mbps scored','late cockpit']){
    const test=traces[name]
    const v=simulate(test,hz,1024/48000,8)
    assert.equal(v.stalled,0)
    assert(v.elapsed<Math.max(duration+(name==='late cockpit'?15:8),test.queue.at(-1)+19),'Unneeded musical repeats on '+name)
  }
}
