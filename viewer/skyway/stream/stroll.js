// A changing point of view must never starve an unfinished mesh request.
// Commit the current region, then take the newest position. Diffuse light
// and close-up contact pages can resolve independently of the furniture.
import {unpackAsync} from './transfer.js'
import {block,painted} from './runtime.js'
import {applySurvey} from './views.js'
import {fetchBin} from './network.js'
import {prepareFloor} from './freewalk.js'

let route,corridor
async function read(rail=false){
  try{
    const reply=await fetch(rail?'dawn/corridor/plan.bin':'dawn/route.bin')
    if(!reply.ok)return
    const raw=new Uint8Array(await reply.arrayBuffer())
    raw.rawLength=new DataView(raw.buffer).getUint32(0,true)
    if(!raw.rawLength||raw.rawLength>1_000_000)return
    const data=await unpackAsync(raw,4)
    const [version,last,stride,names,times,sizes,skip,table,batch]=JSON.parse(new TextDecoder().decode(data))
    const pattern=rail?/^mesh-[0-9a-f]{16}$/:/^mesh-[0-9a-f]{14}$/
    if(version!==1||!stride||!names.every(n=>pattern.test(n))||
       !times.every(g=>g.every(n=>!!names[n])))return
    if(!rail)return {last,stride,names,times}
    if(batch!==32||sizes.length!==names.length)return
    const files=names.map(n=>'walk-'+n.slice(5))
    return {last,stride,names:files,times,files,sizes:new Map(files.map((file,i)=>[file,sizes[i]])),
      skip:new Set(skip),table,batch}
  }catch{}
}
const use=stage=>stage.walk&&window.LIGHT_TUNE?.stroll!==false

// Share the compressed input across a look-ahead request and the normal
// reader. Workers receive a copy because their input buffer is transferred.
async function parcel(course,key){
  if(!key.startsWith('walk-'))return block(key)
  const size=course.index?.sizes?.get(key)
  const bytes=await fetchBin('dawn/corridor/mesh-'+key.slice(5)+'.bin',undefined,'high')
  if(bytes.length!==size)throw Error('Missing cabin route')
  return bytes
}
function packet(course,key){
  const {cache}=course
  let value=cache.get(key)
  if(!value){
    value=parcel(course,key).then(bytes=>{
      course.bytes+=bytes.length
      if(course.bytes>31_000_000){
        course.bytes=0
        cache.clear()
      }
      return bytes
    }).catch(error=>{cache.delete(key);throw error})
    cache.set(key,value)
  }
  return value
}
export function floorPacket(stage,key,read){
  const course=stage.course
  if(!use(stage)||!course||course.walk!==stage.walk||!/^(mesh|walk)-/.test(key))return read(key)
  return packet(course,key).then(data=>{
    const copy=data.slice()
    copy.rawLength=data.rawLength
    return copy
  })
}
function makeCourse(stage){
  const walk=stage.walk,epoch=stage.epoch
  if(walk.manual||walk.riding)prepareFloor()
  const valid=()=>stage.enabled&&stage.walk===walk&&stage.epoch===epoch
  const course={walk,valid,cache:new Map(),bytes:0,mark:-1,start:performance.now()}
  stage.course=course
  if(globalThis.__A380_LIGHT_MIP__&&stage.activeShot.scene==='01'&&!walk.manual&&!walk.riding&&
      window.LIGHT_TUNE?.corridor!==false){
    corridor??=read(true)
    course.plan=corridor.then(index=>{
      if(!valid()||course.free||index?.last!==walk.last)return
      course.index=index
      ahead(course)
    })
  }
  if(window.LIGHT_TUNE?.ahead!==false){
    route??=read()
    route.then(index=>{
      if(!valid()||index?.last!==walk.last)return
      course.basic=index
      if(!course.index)course.index=index
      ahead(course)
    })
  }
  return course
}

// Every retained run has the same vertices, normals and triangle order as
// the master. Look freely on the rail. Step off it and restore the master
// before moving or boarding a staircase under manual control.
export function leaveRail(stage){
  const c=stage.course
  if(!c?.valid()||c.free)return
  c.free=true
  c.index=c.basic
  c.mark=-1
}
export function railPlan(stage,state,A){
  const c=stage.course
  if(!use(stage)||!c?.valid())return
  if(c.walk.manual||c.walk.riding||state.opened)leaveRail(stage)
  if(!c.index?.batch)return
  applySurvey(state,A,c.index)
  state.corridor=true
}
export function offRail(stage){
  const c=stage.course
  return c?.valid()&&c.trimmed&&(stage.walk.manual||stage.walk.riding)
}
export function newRegion(stage,jump){
  const c=stage.course
  if(jump&&c)c.foot=null
  return jump||offRail(stage)&&!(c.busy&&c.free)
}
export function markRail(stage,state){
  const c=stage.course
  if(!c?.valid())return
  c.trimmed=!!state.corridor
  if(!c.trimmed)c.foot=null
  if(!c.rate&&state.corridor&&c.walk.elapsed<=36){
    // Use this visit's measured throughput. Cached rooms and fast links
    // proceed at the recorded rate without an artificial loading delay.
    let bytes=0,last=c.start
    for(const entry of performance.getEntriesByType('resource')){
      if(entry.startTime<c.start||!entry.responseEnd)continue
      bytes+=entry.encodedBodySize||0
      last=Math.max(last,entry.responseEnd)
    }
    const seconds=Math.max(.08,(last-c.start)*.001)
    c.rate=Math.max(bytes,c.bytes+2_250_000)/seconds
  }
}
function ahead(course){
  const {index,walk,valid,cache}=course
  if(!index||!valid()||!walk.playing||walk.manual||walk.riding||course.front||window.LIGHT_TUNE?.ahead===false)return
  const {stride,names,times}=index
  const t=Math.floor(walk.elapsed/stride)
  if(t===course.mark)return
  course.mark=t
  const jobs=new Set()
  for(let i=t;i<Math.min(times.length,t+14);i++){
    for(const n of times[i])if(!cache.has(names[n]))jobs.add(names[n])
  }
  const queue=[...jobs]
  const next=async()=>{
    while(valid()&&course.index===index&&course.mark===t&&queue.length&&walk.playing){
      const key=queue.shift()
      if(cache.has(key))continue
      try{await packet(course,key)}catch{}
    }
  }
  for(let i=0;i<5;i++)next()
}

// The first stairs lead almost immediately to another deck. Reserve a
// short head start for its fittings before the large room-wide light grids
// compete for the same connection. No geometry waits on this reservation.
async function firstSteps(course){
  const {index,walk,valid,cache}=course
  if(!index||window.LIGHT_TUNE?.ahead===false||walk.manual||walk.elapsed>36||window.LIGHT_TUNE?.landing===false)return
  const queue=new Set()
  const horizon=index.sizes&&course.rate<1_250_000?17:10
  for(const step of index.times.slice(0,horizon)){
    for(const i of step)if(!cache.has(index.names[i]))queue.add(index.names[i])
  }
  if(!queue.size)return
  const delay=course.rate?Math.min(36000,Math.max(6200,14e9/course.rate)):6200
  const until=performance.now()+delay
  if(index.sizes&&course.rate){
    // Account for the 3.93 MB of cabin art requested alongside the first
    // room. Reach each turn after the packets for that floor are ready.
    const expected=new Map(),beats=[]
    for(let i=0;i<horizon;i++){
      for(const id of index.times[i]){
        const key=index.names[id]
        expected.set(key,index.sizes.get(key))
      }
      if(i!==5&&i!==9&&i!==16)continue
      const need=Math.max(0,[...expected.values()].reduce((s,n)=>s+n,0)-course.bytes)
      beats.push({by:i===5?4.6:i===9?8.1:14.2,seconds:.48+(need+3_930_000)/course.rate})
    }
    course.pace={beats,since:performance.now(),speed:null}
  }
  const jobs=queue.values()
  async function next(){
    while(valid()&&course.index===index&&!walk.manual&&walk.elapsed<=horizon*index.stride&&performance.now()<until){
      const {value:key,done}=jobs.next()
      if(done)return
      try{await packet(course,key)}catch{}
    }
  }
  course.front=true
  let timer
  try{
    await Promise.race([
      Promise.all(Array.from({length:7},next)),
      new Promise(resolve=>{timer=setTimeout(resolve,delay)})
    ])
  }finally{
    clearTimeout(timer)
    course.front=false
    ahead(course)
  }
}

export async function visitCabin(stage){
  if(!use(stage)){
    stage.course=null
    return stage.refreshPlane()
  }
  const course=stage.course?.valid()?stage.course:makeCourse(stage)
  if(offRail(stage))leaveRail(stage)
  ahead(course)
  if(stage.initial)return stage.refreshPlane()
  if(course.busy){course.again=true;return}
  course.busy=true
  try{
    do{
      course.again=false
      await stage.refreshPlane()
    }while(course.again&&course.valid())
  }finally{course.busy=false}
}

// A manual jump or brand-new lighting rig still needs a first image.
// Reuse only the live appearance of this same walk for a moving camera.
export function movingCabin(stage){
  return use(stage)&&stage.course?.valid()&&!stage.initial&&
    stage.radiance.current?.id===stage.activeShot.scene
}
export function walkLight(stage,state,load){
  if(!movingCabin(stage))return load()
  const course=stage.course
  // When entering from a fixed eye, keep its existing lighting in place.
  // Give the surrounding geometry priority over the full lighting pages.
  course.warming??=stage.walk.firstRegion||firstSteps(course)
  const ticket=stage.ticket
  state.walkLight=course.warming.then(()=>{
    if(course.valid()&&stage.ticket===ticket)return load()
  })
  state.walkLight.catch(()=>{})
  return stage.radiance.current
}
export function lit(stage,state,preview,stamp){
  if(!state.walkLight){
    if(preview||stage.canvas.dataset.stream!=='complete'||!stage.walk)painted(stage,preview)
    return
  }
  const course=stage.course
  state.walkLight.then(data=>{
    if(!course.valid()||stage.ticket!==stamp)return
    if(data?.profile)stage.radiance.assign(data,state)
    stage.request()
    if(stage.canvas.dataset.stream!=='complete')painted(stage,false)
  }).catch(error=>{if(course.valid()&&stage.ticket===stamp)stage.failure(error)})
}

// The regular selector refreshes every 71 cm. If a reader has reached
// unbuffered space, keep their last good frame until the next zone exists.
// The map and navigation stay live so they can scrub or leave immediately.
function gap(stage,limit){
  return movingCabin(stage)&&stage.walkSurveyOrigin&&
    stage.walkSurveyOrigin.distanceToSquared(stage.live.position)>limit*limit
}
function hold(stage){
  const c=stage.course
  if(!c.hold){
    c.hold=true
    stage.notify('loading',0)
  }
  if(!c.busy)stage.refresh().catch(stage.failure)
}
// Ease the automatic camera on the first flight of stairs if the data
// would arrive behind it. Manual walking and the stair controls stay 1:1.
export function stepTime(stage,dt){
  const c=stage.course,m=stage.walk,pace=c?.pace
  if(!m?.playing||!pace||!c.valid()||c.free||window.LIGHT_TUNE?.walkPace===false)return dt
  const t=m.elapsed/m.route.fps
  const age=(performance.now()-pace.since)*.001
  let target=1
  if(c.front&&t<15)for(const {by,seconds} of pace.beats){
    if(t<by&&seconds>age)target=Math.min(target,(by-t)/(seconds-age))
  }
  target=Math.max(.2,target)
  pace.speed=pace.speed==null?target:pace.speed+(target-pace.speed)*(1-Math.exp(-dt*3))
  return dt*pace.speed
}

export function readyToStep(stage){
  if(!movingCabin(stage))return true
  ahead(stage.course)
  if(offRail(stage)&&!stage.course.foot||gap(stage,stage.walk.manual?1.48:2.55)){
    hold(stage)
    return false
  }
  return true
}
export function waitToPaint(stage){
  // A map jump during the final preset handoff still needs a new survey.
  if(stage.relight&&stage.walkSurveyOrigin?.distanceToSquared(stage.live.position)>2.81*2.81)return true
  if(!movingCabin(stage))return false
  if(offRail(stage)&&!stage.course.foot||gap(stage,stage.walk.manual?1.76:2.81)){
    hold(stage)
    return true
  }
  stage.course.hold=false
  return false
}
