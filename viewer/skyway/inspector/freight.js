import {DoubleSide,Mesh,MeshBasicMaterial} from 'three'
import {inspectorText} from '../lang/inspector.js'

// The forward and aft loading bays do not connect through the centre wing
// box. The narrower T section opens into the aft bay at station 41.40.
// Positions are the roller decks and wall returns in the lower-deck mesh.
const forward='01-61',aft='01-62',bulk='01-63'
const holds=[
  {id:forward,name:'Forward',door:'C1',sections:/^FWD /,start:6.50,end:16.35},
  {id:aft,name:'Aft',door:'C2',sections:/^(T|AFT) /,start:31.70,end:49.60},
  {id:bulk,name:'Baggage',door:'C3',sections:/^BULK /,start:49.60,end:52.40}
]
// Enter the enclosed compartment from a loading door or lower-deck
// study. The two overview cameras start in the first hold. The crew
// cabin has its own entrance and is not a cargo bay.
const access={
  '07-01':forward,'07-02':forward,'07-03':forward,'07-05':bulk,
  '07-06':forward,'07-07':aft,'07-08':aft,
  '19-07':forward,'19-08':forward,'19-09':aft,'19-10':aft,'19-11':bulk,'19-12':bulk
}
export function holdFor(shot){
  const id=access[shot]||shot
  return holds.find(h=>h.id===id)
}

// A fixed-eye packet omits triangles hidden under cargo. Stream a closed
// compartment in full instead, so turning, walking and showing the rollers
// never expose holes and require no further mesh downloads.
export function holdPlan(shot,A){
  const bay=holds.find(h=>h.id===shot)
  if(!bay)return
  const room=new Set(),freight=new Set()
  for(const id of A.scenes['01'].items){
    const p=A.items[id]
    if(p.group===0&&p.name.startsWith(bay.door+' • ')||
       p.group===11&&p.name.startsWith('M • Carved floor plates')||
       p.group===1&&p.name==='One-piece cabin return • RH')room.add(id)
    // Both sides of the bulkhead at 49.60 are visible, one per bay.
    if(bay.id===bulk&&p.name==='AFT • bulkhead & corner rails')room.add(id)
    if(p.group!==19||!bay.sections.test(p.path[1]))continue
    room.add(id)
    if(p.path.at(-1).endsWith(' Freight'))freight.add(id)
  }
  return {room,freight}
}

export function activeHold(stage){
  const eye=stage.eyeline
  if(eye?.active&&!eye.pending&&!stage.clip)return eye.bay
}

// The articulated leaves need clearance at the jamb. Seen from inside,
// the compressed rubber behind that clearance follows the compound curve
// of the door. Reuse its profile for an overlapping, recessed backing.
let backing
export function sealHold(stage,model,A){
  if(!activeHold(stage))return 0
  for(const leaf of model.children){
    const id=leaf.userData.ids?.[0],item=A.items[id]
    if(!/^C[12] • (forward|aft) freight door/.test(item?.name))continue
    backing??=new MeshBasicMaterial({color:0x15181c,side:DoubleSide})
    const seal=new Mesh(leaf.geometry,backing)
    const {x,z}=item.mid
    seal.matrixAutoUpdate=false
    seal.matrix.makeScale(1.09,1,1.08).setPosition(-.09*x,.138,-.08*z).multiply(leaf.matrix)
    seal.userData.ids=[id]
    model.add(seal)
    return seal.geometry.index.count/3
  }
  return 0
}

const clamp=(v,lo,hi)=>Math.max(lo,Math.min(v,hi))
const inset=.235
export class HoldFloor {
  constructor(stage,bay,A,visit){
    this.cargo=true
    this.stage=stage
    this.bay=bay
    this.visit=visit
    const {x,y,z}=stage.live.position
    const aim=stage.live.getWorldDirection(stage.live.position.clone())
    this.start=[x,y,z,Math.atan2(aim.y,aim.x),Math.asin(clamp(aim.z,-1,1))]
    this.pose=this.start.slice()
    this.limit=[bay.start+inset,bay.end-inset]
    this.loaded=this.limit.slice()
    this.packed=bay.id!==bulk
    const {freight}=stage.eyeline.bay
    this.freight=freight
    // Each bay is loaded across the floor. Use the actual container
    // and pallet extents on either side of the photographed access lane.
    for(const id of freight){
      const {min,max}=A.items[id].box
      if(max.x<x)this.loaded[0]=Math.max(this.loaded[0],max.x+inset)
      if(min.x>x)this.loaded[1]=Math.min(this.loaded[1],min.x-inset)
    }
  }
  width(x){
    if(this.bay.id===forward)return 1.644+.047*Math.min(1,(x-6.50)/2)-inset
    if(this.bay.id===bulk)return 1.184-.037*(x-49.60)-inset
    if(x<41.40+inset)return 1.17-inset
    return 1.69-.443*Math.max(0,(x-47.77)/1.83)-inset
  }
  seek(){this.pose=this.start.slice()}
  steer(yaw,pitch){
    this.pose[3]+=yaw
    this.pose[4]=clamp(this.pose[4]+pitch,-1.47,1.47)
  }
  update(dt,fwd,side,spin,brisk){
    if(!fwd&&!side&&!spin)return false
    const p=this.pose,[prevX,prevY,prevZ]=p
    const a=p[3]+=spin*1.72*dt
    const stride=dt*(brisk?1.8:1.04)/Math.max(1,Math.hypot(fwd,side))
    const dx=(Math.cos(a)*fwd+Math.sin(a)*side)*stride
    const dy=(Math.sin(a)*fwd-Math.cos(a)*side)*stride
    // Slide along rails and the corner at the entrance to the T section.
    // Never snap sideways through a panel when entering the narrower run.
    const [lo,hi]=this.packed?this.loaded:this.limit
    const x=clamp(p[0]+dx,Math.min(p[0],lo),hi)
    if(this.bay.id!==aft||x>=41.40+inset||Math.abs(p[1])<=this.width(x))p[0]=x
    const w=this.width(p[0])
    p[1]=clamp(p[1]+dy,-w,w)
    if(this.bay.id===bulk){
      // The bag room is entirely filled by the retaining net. Its original
      // eye is just above that net. Ease down once the bags are out, then
      // follow the rising deck under the tail.
      const z=4.18+.172*(p[0]-49.60)
      p[2]+=clamp(z-p[2],-dt*.79,dt*.79)
    }
    return !!spin||p[0]!==prevX||p[1]!==prevY||p[2]!==prevZ
  }
  sync(){
    const stage=this.stage,[x,y,z,a,p]=this.pose
    const cam=stage.live
    cam.position.set(x,y,z)
    stage.orbit.target.copy(cam.position).addScaledVector(stage.gaze(a,p),this.distance)
    cam.lookAt(stage.orbit.target)
    cam.updateProjectionMatrix()
    stage.canvas.dataset.position=this.pose.map(v=>v.toFixed(4)).join(',')
    stage.request()
  }
  showLoad(loaded){
    // If a container would materialize around the visitor, restore the
    // original safe camera first. Only the current bay's freight is toggled.
    if(loaded&&(this.pose[0]<this.loaded[0]||this.pose[0]>this.loaded[1]))this.seek()
    this.packed=loaded
    this.stage.emptyBay.value=!loaded
    this.visibility()
    this.sync()
  }
  visibility(){
    for(const mesh of this.stage.model.children){
      if(this.freight.has(mesh.userData.ids?.[0]))mesh.visible=this.packed
    }
  }
  attach(walker){
    const stage=this.stage
    const compartment=stage.eyeline.bay
    compartment.walk=this
    stage.orbit.enabled=stage.orbit.enableDamping=false
    this.distance=stage.live.position.distanceTo(stage.orbit.target)
    const controls=document.getElementById('walker')
    const dock=document.createElement('div')
    dock.className='holdDock'
    const group=document.createElement('div')
    group.className='holdBays'
    group.setAttribute('role','group')
    group.setAttribute('aria-label',inspectorText('Cargo holds'))
    function button(text,fn){
      const b=document.createElement('button')
      b.type='button'
      b.textContent=inspectorText(text)
      b.addEventListener('click',fn)
      return b
    }
    for(const bay of holds){
      const b=button(bay.name,()=>{if(bay!==this.bay)this.visit(bay)})
      b.setAttribute('aria-pressed',String(bay===this.bay))
      group.append(b)
    }
    const action=button('',()=>{
      if(this.bay.id===bulk)return walker.end()
      walker.idle()
      this.showLoad(!this.packed)
      caption()
    })
    const caption=()=>{
      action.textContent=inspectorText(this.packed?'Unload':this.bay.id===bulk?'Show bags':'Load cargo')
    }
    caption()
    dock.append(group,action)
    controls.append(dock)
    const close=document.getElementById('leaveWalk')
    controls.setAttribute('aria-label',inspectorText('Cargo holds'))
    close.setAttribute('aria-label',inspectorText('Leave walk'))
    document.body.classList.add('inHold')
    controls.hidden=false
    this.showLoad(this.packed)
    walker.lifetime.signal.addEventListener('abort',()=>{
      stage.emptyBay.value=false
      compartment.walk=null
      dock.remove()
      controls.setAttribute('aria-label',inspectorText('Cabin walk'))
      close.setAttribute('aria-label',inspectorText('Leave cabin walk'))
      document.body.classList.remove('inHold')
    },{once:true})
  }
}
