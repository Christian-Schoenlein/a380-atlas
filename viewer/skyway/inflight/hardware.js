// The glass is a four-vertex quad. Bulkheads share a six-panel submesh.
// Work in actual UV order so the panel can open in perspective, even when
// the passenger has turned their head or selected a seat across the aisle.
import * as T from 'three'
import {A} from '../../library.js'
import {screenFinish} from '../../entertainment.js'
import {onGlass} from './occlusion.js'

const finish=screenFinish(A.finishes)
const bulkhead=A.finishes.findIndex(f=>f[11]>.5&&Math.abs(f[8]-.49)<1e-5&&Math.abs(f[4]-.38)<1e-5)
const vertex=new T.Vector3(),normal=new T.Vector3(),instance=new T.Matrix4()

// Upright business seats carry a monitor for the passenger *behind*.
// In bed mode the same monitor belongs to the sleeper's assembly.
// Bulkhead cabinets interrupt the run twice, including after row 20.
function businessDisplays(){
  const walls=new Set(A.items.flatMap(o=>o.props?.['Facing seat']||[]))
  const behind=new Map(),ahead=new Map()
  for(const [code] of Object.entries(A.eyes).filter(([,v])=>v.cabin==='Business')
    .sort((a,b)=>a[1].eye[0]-b[1].eye[0])){
    const bank=code.at(-1),prev=ahead.get(bank)
    if(prev&&!walls.has(code))behind.set(prev,code)
    ahead.set(bank,code)
  }
  return behind
}
let business
function displayKey({name,props={}}){
  if(props.travel_class==='Business'){
    business??=businessDisplays()
    return business.get(props.seat_id)||'rear/'+props.seat_id
  }
  return props.restFor||props['Facing seat']||props.seat_id||name
}

function panels(model){
  const found=[]
  for(const part of model.children){
    const a=part.geometry?.attributes
    if(!a?.uv||!a.finish)continue
    const wall=a.finish.getX(0)===bulkhead
    if(!wall&&(a.position.count!==4||a.finish.getX(0)!==finish))continue
    part.updateWorldMatrix(true,false)
    for(const [index,id] of (part.userData.ids||[]).entries()){
      const matrix=part.matrixWorld.clone()
      if(part.isInstancedMesh){
        part.getMatrixAt(index,instance)
        matrix.multiply(instance)
      }
      for(let first=0;first+3<a.position.count;first+=4){
        const points=[]
        for(let j=first;j<first+4;j++){
          const u=Math.round(a.uv.getX(j)),v=Math.round(a.uv.getY(j))
          points[v?3-u:u]=new T.Vector3().fromBufferAttribute(a.position,j).applyMatrix4(matrix)
        }
        if(points.filter(Boolean).length!==4)continue
        const front=normal.fromBufferAttribute(a.normal,first).transformDirection(matrix).clone()
        const center=points[0].clone().lerp(points[2],.5)
        const key=wall?'wall/'+Math.round(center.x)+(center.y<0?'L':'R'):displayKey(A.items[id])
        found.push({id,key,matrix,points,front,center,part,wall,first})
      }
    }
  }
  return found
}

// Choose the passenger's own display even when looking across the aisle.
// As on the aircraft, a main-deck bulkhead display may serve a whole bank.
function personal(list,seat){
  const pose=A.eyes[seat]
  if(pose.cabin==='Business'||pose.cabin==='First')return list.find(p=>p.key===seat)
  const [x,y,z]=pose.eye
  let best,score=Infinity
  for(const p of list){
    const dx=x-p.center.x,dy=Math.abs(y-p.center.y)
    if(dx<.08||dx>1.15||dy>(p.wall?.7:.37)||Math.abs(z-p.center.z)>.65)continue
    const d=dx+dy+(p.key.at(-1)===seat.at(-1)?0:.1)
    if(d<score){score=d;best=p}
  }
  return best
}

function visible(panel,camera,width,height){
  const offset=vertex.subVectors(camera.position,panel.center)
  if(offset.lengthSq()>27||panel.front.dot(offset)<.025)return
  const corners=[]
  for(const point of panel.points){
    vertex.copy(point).project(camera)
    if(vertex.z<=-1||vertex.z>=1)return
    corners.push([(vertex.x+1)*.5,(1-vertex.y)*.5])
  }
  if(Math.abs(area(corners))<520/(width*height))return
  return corners
}

function area(points){
  return points.reduce((sum,[x,y],i)=>{
    const [u,v]=points[(i+1)%4]
    return sum+x*v-y*u
  },0)/2
}
function inside(points,x,y){
  let side=0
  for(let i=0;i<4;i++){
    const [u,v]=points[i],[r,s]=points[(i+1)%4]
    const cross=(x-u)*(s-v)-(y-v)*(r-u)
    if(cross*side<0)return false
    side=cross
  }
  return true
}

// Paint a single physical monitor, leaving the shared instanced upholstery
// and every other passenger's screen alone. Use the same lighting shader
// as its real glass. The override follows changes of cabin, time and LOD.
function display(panel,state,night){
  const src=panel.part.material,mat=src.clone()
  mat.map=state.texture||null
  mat.polygonOffset=true
  mat.polygonOffsetFactor=-2
  mat.polygonOffsetUnits=-2
  const light=night?'.28':'.76'
  const mode=mat.map?'on'+light:'off'
  mat.customProgramCacheKey=()=>src.customProgramCacheKey()+'-display-'+mode
  mat.onBeforeCompile=(shader,renderer)=>{
    src.onBeforeCompile(shader,renderer)
    shader.vertexShader=shader.vertexShader.replace('vLamp=texelFetch(coatings,ivec2(2,p),0);',
      mat.map?'vPigment=vec4(1.0); vLamp=vec4(vec3('+light+'),1.); vFinish.rg=vec2(.24,0.);':
        'vPigment=vec4(.004025,.006512,.014444,1.); vFinish.rg=vec2(.21,.06); vLamp=vec4(0.);')
  }
  const g=panel.wall?panel.part.geometry.clone():panel.part.geometry
  if(panel.wall)g.setDrawRange(panel.first/4*6,6)
  const screen=new T.Mesh(g,mat)
  screen.userData.uniqueGlass=panel.wall
  screen.name='Passenger display '+panel.key
  screen.renderOrder=2
  screen.matrixAutoUpdate=false
  screen.matrix.copy(panel.matrix)
  screen.receiveShadow=true
  return screen
}

export function seatScreens(canvas,getStage,open){
  let painted,dirty=true,overrides=[],press,hover,hoverTimer
  const inventory=new WeakMap()
  const states=new Map()
  const limit=10,eye=new T.Vector3(),look=new T.Quaternion()
  let resident=new Set(),crowded=false,night
  const redraw=()=>{dirty=true;getStage()?.request()}
  function scan(stage){
    stage.passengerScreens??={refresh}
    const model=stage.model
    if(!inventory.has(model))inventory.set(model,panels(model))
    return inventory.get(model)
  }
  function refresh(stage){
    if(!states.size)return
    const model=getStage()===stage?stage.model.id:null
    const camera=stage.live
    const changed=dirty||painted!==model||night!==stage.night
    if(!changed&&(!crowded||eye.distanceToSquared(camera.position)<.04&&Math.abs(look.dot(camera.quaternion))>.998))return
    const nearby=model===null?[]:scan(stage).filter(p=>states.has(p.key))
    // Keep an encoded still for each used screen, but decode only the ten
    // closest displays in view. Walking away must not erase a passenger's
    // page or switch a blanked screen back on.
    crowded=nearby.length>limit
    if(crowded){
      eye.copy(camera.position)
      look.copy(camera.quaternion)
      camera.updateMatrixWorld()
      for(const p of nearby){
        const facing=p.front.dot(vertex.subVectors(eye,p.center))>0
        const {x,y,z}=vertex.copy(p.center).project(camera)
        const visible=facing&&z>=-1&&z<=1&&Math.abs(x)<1.25&&Math.abs(y)<1.25
        p.priority=eye.distanceToSquared(p.center)+(visible?0:1e5)
      }
      nearby.sort((a,b)=>a.priority-b.priority)
      nearby.length=limit
    }
    const next=new Set(nearby.map(p=>states.get(p.key)))
    if(!changed&&next.size===resident.size&&[...next].every(s=>resident.has(s)))return
    for(const mesh of overrides){
      mesh.removeFromParent()
      if(mesh.userData.uniqueGlass)mesh.geometry.dispose()
      mesh.material.dispose()
    }
    overrides=[]
    for(const state of resident)if(!next.has(state)){
      state.texture?.dispose()
      state.texture=state.loading=null
    }
    resident=next
    for(const panel of nearby){
      const state=states.get(panel.key)
      if(state.image&&!state.texture){warm(state);continue}
      const mesh=display(panel,state,stage.night)
      stage.scene.add(mesh)
      overrides.push(mesh)
    }
    painted=model
    night=stage.night
    dirty=false
  }
  function apply({key,image}){
    if(!key||states.has(key)&&states.get(key).image===image)return
    states.set(key,{image})
    redraw()
  }
  function warm(state){
    if(state.loading)return
    const art=state.loading=new Image()
    art.onload=()=>{
      if(state.loading!==art)return
      state.loading=null
      const texture=new T.Texture(art)
      texture.colorSpace=T.SRGBColorSpace
      texture.anisotropy=4
      texture.flipY=false
      texture.needsUpdate=true
      state.texture=texture
      redraw()
    }
    art.onerror=()=>{
      if(state.loading!==art)return
      state.image=state.loading=null
      redraw()
    }
    art.src=state.image
  }
  function hit(x,y,fromTools=false){
    const stage=getStage()
    if(!stage||!stage.enabled||!stage.live?.isPerspectiveCamera)return
    const {left,top,width,height}=canvas.getBoundingClientRect()
    const seat=stage.pickInfo?.seated&&A.items[stage.pickInfo.id]?.props?.seat_id
    const list=scan(stage)
    const own=x==null&&seat?personal(list,seat):null
    const nearby=[]
    for(const panel of list){
      if(fromTools&&seat&&panel!==own)continue
      const corners=visible(panel,stage.live,width,height)
      if(!corners)continue
      const p=vertex.copy(panel.center).project(stage.live)
      const u=(p.x+1)/2,v=(1-p.y)/2
      if(x==null?(u<=0||v<=0||u>=1||v>=1):!inside(corners,(x-left)/width,(y-top)/height))continue
      const d=panel.center.distanceToSquared(stage.live.position)
      nearby.push({panel,corners,u,v,d:panel===own?-1:d+(x==null?p.x**2+p.y**2:0)})
    }
    // A monitor behind a privacy wall or another seat is not a target.
    for(const {panel,corners,u,v} of nearby.sort((a,b)=>a.d-b.d)){
      if(!onGlass(stage,panel,x==null?u:(x-left)/width,y==null?v:(y-top)/height))continue
      const key=panel.key
      const asleep=states.has(key)?!states.get(key).image:stage.night&&A.night?.screens[A.items[panel.id].name]==='asleep'
      return {corners,key,seat:seat||key,asleep,night:stage.night}
    }
    if(fromTools&&seat){
      // The window, an exit or the aisle may be in front of this eye point.
      // Keep software access without putting an imaginary panel on the wall.
      const key=own?.key||'console/'+seat
      return {key,seat,asleep:true,night:stage.night,
        corners:[[.405,1.01],[.595,1.01],[.63,1.08],[.37,1.08]]}
    }
  }
  const clear=()=>{
    clearTimeout(hoverTimer)
    if(!hover)return
    canvas.style.removeProperty('cursor')
    canvas.removeAttribute('title')
    hover=null
  }
  canvas.addEventListener('pointerdown',e=>{
    clear()
    press=e.isPrimary&&e.button===0&&!e.shiftKey?{x:e.clientX,y:e.clientY,id:e.pointerId}:null
  },true)
  canvas.addEventListener('pointercancel',()=>{press=null;clear()},true)
  canvas.addEventListener('pointerleave',clear)
  canvas.addEventListener('wheel',clear,{passive:true})
  canvas.addEventListener('pointermove',e=>{
    if(e.buttons){
      if(press&&Math.hypot(e.clientX-press.x,e.clientY-press.y)>(e.pointerType==='touch'?10:5))press=null
      clear()
    }else if(e.pointerType==='mouse'){
      if(hover&&inside(hover.corners,e.clientX/innerWidth,e.clientY/innerHeight))return
      clear()
      hoverTimer=setTimeout(()=>{
        hover=hit(e.clientX,e.clientY)
        if(hover){
          canvas.style.cursor='pointer'
          canvas.title=hover.asleep?'Turn screen on':'Seat screen'
        }
      },90)
    }
  },true)
  canvas.addEventListener('click',e=>{
    const tap=press
    press=null
    if(!tap||e.shiftKey||e.button!==0||Math.hypot(e.clientX-tap.x,e.clientY-tap.y)>11)return
    const panel=hit(e.clientX,e.clientY)
    if(!panel)return
    e.preventDefault()
    e.stopImmediatePropagation()
    clear()
    open(panel)
  },true)
  canvas.addEventListener('dblclick',e=>{
    if(!e.shiftKey&&hit(e.clientX,e.clientY))e.stopImmediatePropagation()
  },true)
  return {hit,forSeat:()=>hit(null,null,true),refresh,apply}
}
