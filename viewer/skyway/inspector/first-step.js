import {Decks} from '../../walk-engine.js'
import {inflate,unbase64} from '../../decode.js'
import {doors} from './doorways.js'

// Fixed-eye rooms have already drawn and lit their complete panorama. Keep
// that camera and world while the surrounding walk geometry is decoded.
// Other entries (including seats, cutaways and the guided walk) retain
// their regular launch and collision handling.
function cabinEye(stage,id,walk){
  if(!walk||!stage?.enabled||stage.activeShot?.id!==id||stage.walk||stage.motion||stage.pickInfo||
     !stage.eyeline?.active||stage.eyeline.pending||stage.clip||!stage.live.isPerspectiveCamera||
     !['01','24','25','27'].includes(stage.activeShot.scene))return
  const {x,y,z}=stage.live.position
  return x>5.6&&x<56.8&&Math.abs(y)<3.54&&Math.abs(z-walk.eyes[Number(z>7.9)])<=.75
}

// A key can arrive while the drawing or first lighting pass is still up.
// Finish this same view and consume the tap once. A different shot owns
// a different eyeline, so changing location cannot start a stale walk.
export function waitForRoom(stage,id,walk,key){
  if(!cabinEye(stage,id,walk)||!stage.initial&&stage.canvas.dataset.stream==='complete')return false
  stage.eyeline.queued={key,held:!!key}
  return true
}

export function stepFrom(stage,id,walk){
  if(!cabinEye(stage,id,walk)||stage.initial||stage.canvas.dataset.stream!=='complete')return
  const camera=stage.live,{x,y,z}=camera.position
  const deck=Number(z>7.9)
  const m=stage.eyeline.approach?.model||new Decks(walk)
  const room=id==='01-25'||id==='01-26'?'U1R':id==='01-37'?'M3R':null
  if(room&&!m.room)openRoom(m,doors.find(d=>d.room===room))
  const floor=footing(m,deck,x,y,id==='01-19'?.52:.4)
  if(!floor)return
  const aim=camera.getWorldDirection(camera.position.clone())
  m.manual=true
  m.playing=false
  m.deck=deck
  m.pose=[...floor,m.eyes[deck],Math.atan2(aim.y,aim.x),Math.asin(Math.max(-1,Math.min(1,aim.z)))]
  m.seekNearest()
  m.entry={
    origin:[x,y,z],stance:m.pose.slice(0,3),last:m.pose.slice(0,3),travel:0,
    revision:stage.revision,compact:stage.eyeline.compact,id
  }
  m.meter=exposure(stage.activeShot.scene,stage.radiance.ev,camera.position.clone(),room)
  return m
}

// Each detailed camera has its own exposure. In particular the white,
// brightly lit washrooms are 1.59 stops below the aisle. Preserve that
// reading inside the room and adapt gradually across the threshold.
function exposure(scene,ev,origin,room){
  return stage=>{
    const light=stage.radiance
    if(light.current?.id!==scene)return
    const cabin=light.ev
    light.meter=position=>{
      const {x,y,z}=position
      const distance=room==='U1R'?Math.max(x-11.46,.86-y,Math.abs(z-9.446)-.4):
        room==='M3R'?Math.max(y-.94,32.76-x,x-34.29,Math.abs(z-6.696)-.4):position.distanceTo(origin)-.18
      const t=Math.max(0,Math.min(1,distance/1.26))
      return ev+(cabin-ev)*t*t*(3-2*t)
    }
  }
}

// Photographing a seat or a vanity can lean the eye past the shoulder
// limit. Find a foothold within reach, without jumping across a bulkhead.
function footing(m,k,x,y,reach){
  if(m.clear(k,x,y))return [x,y]
  const [left,top]=m.origin,u=m.step
  let nearest=reach**2,point
  for(let i=Math.floor((x-left-reach)/u);i<=(x-left+reach)/u;i++){
    const a=left+(i+.5)*u
    for(let j=Math.floor((y-top-reach)/u);j<=(y-top+reach)/u;j++){
      const b=top+(j+.5)*u,d=(a-x)**2+(b-y)**2
      if(d<nearest&&m.clear(k,a,b)){nearest=d;point=[a,b]}
    }
  }
  return point
}

function openRoom(m,d){
  const cells=inflate(unbase64(d.cells))
  for(let j=0;j<d.h;j++)for(let i=0;i<d.w;i++){
    if(cells[i+j*d.w])m.grids[d.deck][(j+d.y)*m.width+d.x+i]=4
  }
  // An entered room stays open for this walk, including when backing up.
  // Never alter the shared catalogue or another visitor's floor mask.
  m.room=d.room
}

// A walk link can start in a room that is normally closed. Restore only
// the matching doorway. Rounding the hash to centimetres may put the saved
// point one grid cell to the side.
export function restoreRoom(m,point,scene){
  const [x,y,z]=point,k=Number(z>7.9)
  const i=(x-m.origin[0])/m.step,j=(y-m.origin[1])/m.step
  for(const d of doors){
    if(k!==d.deck||i<d.x-1||i>d.x+d.w+1||j<d.y-1||j>d.y+d.h+1)continue
    const cells=inflate(unbase64(d.cells))
    for(let a=-1;a<=1;a++)for(let b=-1;b<=1;b++){
      const u=Math.floor(i)-d.x+a,v=Math.floor(j)-d.y+b
      if(u<0||u>=d.w||v<0||v>=d.h||!cells[u+v*d.w])continue
      openRoom(m,d)
      const floor=footing(m,k,x,y,.048)
      if(!floor)return false
      const shot=scene.cameras[d.room==='U1R'?24:36]
      m.meter=exposure('01',shot.ev+(window.LIGHT_TUNE?.ev??0),null,d.room)
      m.manual=true;m.deck=k;m.pose=[...floor,...point.slice(2)]
      m.seekNearest()
      return true
    }
  }
  return false
}

export function continueRoom(stage,signal){
  const m=stage.walk
  m.approach=stage.eyeline.approach
  if(m.approach)m.approach.model=null
  m.firstRegion=new Promise(resolve=>{
    const entered=m.entered=()=>{
      signal.removeEventListener('abort',entered)
      m.approach?.cancel()
      m.approach=m.entered=null
      resolve()
    }
    signal.addEventListener('abort',entered,{once:true})
  })
  clearTimeout(stage.hold)
  stage.finish?.cancel()
  stage.ticket++
  stage.epoch++
  stage.eyeline=null
  stage.orbit.enabled=stage.orbit.enableDamping=false
  stage.orbit.enableZoom=stage.orbit.enablePan=false
  stage.orbit.minDistance=stage.orbit.maxDistance=.001
  stage.seated=true
  stage.activeShot={...stage.activeShot,id:'walk'}
  stage.lastWalk=stage.live.position.clone()
  stage.walkSurveyOrigin=stage.lastWalk.clone()
  stage.refresh().finally(()=>m.entered?.()).catch(stage.failure)
}

// The first Walk input is already a direction. A press released before
// the next display frame should still move one small step.
export function takeStep(walker,event,held){
  if(held)walker.handle(event)
  else walker.manual()
  if(walker.model.cargo){
    walker.model.update(.018,1,0,0,event.shiftKey)
    return walker.sync()
  }
  if(advance(walker.plane,.018,1,0,0,event.shiftKey))walker.sync()
}

export function advance(stage,dt,forward,side,spin,brisk){
  const m=stage.walk,e=m.entry
  const c=stage.course
  if(c?.trimmed&&c.walk===m&&!m.playing){
    // The automatic route keeps a spherical reserve all along the aisle.
    // Take the first actual stride on that geometry while the full walk
    // replaces it. A deck jump has no such overlap and never sets foot.
    if(!m.manual&&!m.riding&&(forward||side))c.foot=m.pose.slice(0,3)
    if(c.foot){
      if(m.riding)return false
      const [x,y,z]=m.pose
      const distance=p=>Math.hypot(x-p[0],y-p[1],z-p[2])
      const near=Math.floor(m.elapsed),route=m.route.positions
      let offset=distance(c.foot)
      for(let j=Math.max(0,near-26);j<=Math.min(m.last,near+26);j++)offset=Math.min(offset,distance(route[j]))
      const remain=Math.min(.74-distance(c.foot),.12-offset)
      if(remain<.001)return m.update(dt,0,0,spin)
      dt=Math.min(dt,remain/(m.speed*(brisk?1.86:1)))
    }
  }
  if(e&&stage.revision===e.revision&&m.manual){
    // The survey covers a turn at this position, not a walk through the
    // next room. Keep free look responsive while repeated W is held.
    if(m.riding)return false
    const aft=e.id==='01-35'&&Math.cos(m.pose[3]-.26)>.945&&forward>0&&!side
    const range=aft?.83:m.room?.46:e.compact?.09:.38
    const remain=range-e.travel
    if(remain<=.0001)return m.update(dt,0,0,spin)
    const speed=m.speed*(brisk?1.86:1)
    dt=Math.min(dt,remain/speed)*(1-Math.exp(-4.2*remain/range))
    if(m.room){
      // The room packet still has its door. Stop before it until the
      // open threshold and the lobby on the far side have both arrived.
      const [x,y,,a]=m.pose,c=Math.cos(a),s=Math.sin(a)
      const first=m.room==='U1R'
      const toward=first?c*forward+s*side:s*forward-c*side
      if(toward>0)dt=Math.min(dt,Math.max(0,first?11.43-x:.93-y)/(speed*toward))
    }
  }
  return m.update(dt,forward,side,spin,brisk)
}

// Stand upright over the first stride, retaining the actual look direction,
// pitch and lens. A stationary visitor can keep looking from the exact eye.
export function eyePose(m,jump){
  const e=m.entry,p=m.pose
  if(!e)return p
  if(jump||!m.manual){m.entry=null;return p}
  const travel=Math.hypot(p[0]-e.last[0],p[1]-e.last[1],p[2]-e.last[2])
  e.travel+=travel
  e.last=p.slice(0,3)
  const t=Math.min(1,e.travel/.78)
  if(t===1){if(!m.entered)m.entry=null;return p}
  const factor=1-t*t*(3-2*t)
  const eye=p.slice()
  for(let j=0;j<3;j++)eye[j]+=(e.origin[j]-e.stance[j])*factor
  return eye
}
