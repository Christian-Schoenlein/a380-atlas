// Independent driver tracks sampled in Blender. All interpolation happens
// locally, including door stays, paired cowls and the cockpit input surfaces.
import * as T from 'three'
import { A, shots } from './library.js'
import { Airframe } from './airframe.js'
const M=T.Matrix4,V=T.Vector3,Q=T.Quaternion
const clamp=(x,l=0,h=1)=>Math.min(h,Math.max(l,x))
const rig=A.motion
const serial=new Map()
if(rig)for(const d of rig.items)serial.set(d.index,d)
const left=new V(),right=new V(),size=new V()
const qa=new Q(),qb=new Q()
const refl=new M().makeScale(-1,1,1), zero=new M().makeScale(0,0,0), temp=new M()
const fan=/^Fan \d$/
const entry=/^[MU][1-5][LR]$/
const freight=/^C[1-3]$/
const sideName=v=>v==='L'?'left':'right'

export const motionShots=(rig?.shots||[]).map((shot,n)=>{
  const item={...shot,id:'motion-'+String(n+1).padStart(2,'0'),scene:'01',ortho:0,sx:shot.dx,sy:shot.dy}
  item.label=shot.name
  return item
})
const rotated = (shot,engine) => {
  const anchors=[[29.94,-25.43,4.504],[22.23,-14.625,3.231],[22.23,14.625,3.231],[29.94,25.43,4.504]]
  const src=shot.name==='Exhaust cowls'?anchors[0]:anchors[1]
  const dst=anchors[engine-1],s=engine>2?-1:1
  const p=arr=>[arr[0]+dst[0]-src[0],(arr[1]-src[1])*s+dst[1],arr[2]-src[2]+dst[2]]
  const t={...shot,focus:p(shot.focus),world:shot.world.slice()}
  t.world.splice(12,3,...p(shot.world.slice(12,15)))
  return t
}
const boarding=(shot,d)=>{
  const i=rig.items.find(e=>e.joint===d&&e.base!==undefined&&A.items[e.base].props?.leaf_id)
  if(!i)return shot
  const o=A.items[i.base]
  const main=entry.test(d)
  const rh=d.endsWith('R')||!main
  const center=o.mid
  const x=center.x,z=center.z,y=rh?1:-1
  const t={...shot,world:shot.world.slice(),focus:[x-(main?.44:0),y*(Math.abs(center.y)+(main?.34:.95)),z+(main?.08:.36)]}
  const camera=main?[x+2.35,y*(Math.abs(center.y)+6.04),z+.12]:[x-4.25,y*10.56,z-1.304]
  t.world.splice(12,3,...camera)
  return t
}

export const hasMotion=!!rig
export const gearNames=n=>['Left outboard','Left inboard','Right inboard','Right outboard'][n-1]
export const doorNames=d=>entry.test(d)?(d[0]==='M'?'Main ':'Upper ')+d[1]+' '+sideName(d[2]):({C1:'Forward hold',C2:'Aft hold',C3:'Bulk hold'})[d]
export const doors=rig?Object.keys(rig.keys).filter(k=>freight.test(k)||entry.test(k)):[]
export class Mechanisms {
  constructor(plane,onChange) {
    this.plane=plane;this.onChange=onChange
    this.airframe=rig.complete?new Airframe(A):null
    this.values={};this.joints=[];this.index=14;this.engine=2;this.door='M1L'
    this.running=false;this.sample=1;this.zero()
    this.controls=new Map()
    for(const d of rig.items){
      const ids=[d.joint,d.show?.[0],d.upright,...d.drivers||[]].filter(Boolean)
      for(const k of ids) {
        if(!this.controls.has(k))this.controls.set(k,new Set())
        this.controls.get(k).add(d.index)
      }
    }
  }
  zero(){
    for(const k of Object.keys(rig.keys))this.values[k]=k.endsWith(' speed')?1:0
    this.airframe?.setTurns(()=>0)
    this.update()
  }
  frame(shot){
    this.shot=shot
    this.plane.setShot(shot.id,null,shot)
  }
  move(index,auto=false,custom=false) {
    if(!auto)this.stop()
    const n=motionShots.length
    this.index=(index+n)%n
    const base=motionShots[this.index]
    let shot=base
    if([6,14,15,16,17,18].includes(this.index)) {
      if(!custom)this.engine=this.index===17?1:2
      shot=rotated(base,this.engine)
    }
    if([1,2,3].includes(this.index)){
      if(!custom)this.door=['M1L','C1','C3'][this.index-1]
      else if(this.door!=='M1L'&&this.door!=='C3')shot=boarding(base,this.door)
    }
    if(!auto&&!custom&&[24,25,26].includes(this.index)) {
      this.values['Cabin service']=1
      this.values['First beds']=0
    }else if(!auto&&!custom&&([21,23].includes(this.index)||this.index>=27))this.values['Cabin service']=0
    if(!auto&&!custom&&this.airframe&&this.index>=29){
      // A close camera can be inside the closed cover. Start from the
      // photographed open pose and leave the other mechanisms as they were.
      const k=this.index
      if(k<=31)this.values.Radome=1
      if(k===31){this.values['Weather antenna']=.75;this.values['Weather tilt']=.75}
      if(k>=32&&k<=34)this.values[['Nose gear doors','Wing gear doors','Body gear doors'][k-32]]=1
      if(k===35||k===36)this.values['APU doors']=1
      if(k===37)this.values['APU intake']=1
    }
    this.onChange(true)
    this.frame(shot)
  }
  /** Bind only visible resolution levels. Batches can mix several engine
   * instances, each with a separate cam or a hinge path. */
  bind(children) {
    this.airframe?.bind(children)
    this.joints=[]
    for(const mesh of children){
      const records=mesh.userData.ids.map(id=>serial.get(id))
      if(!records.some(o=>o))continue
      const refs=records.map((d,i)=>({d,base:A.items[mesh.userData.ids[i]].xf,now:new M()}))
      mesh.frustumCulled=false
      // Individual meshes keep weights in their shader uniform. Instanced
      // meshes read one row per seat from a morph texture.
      const count=mesh.geometry.morphAttributes.position?.length
      const pose=mesh.isInstancedMesh&&count?{morphTargetInfluences:new Float32Array(count)}:mesh
      this.joints.push({mesh,refs,pose,negative:mesh.isInstancedMesh&&mesh.matrix.determinant()<0})
    }
    this.update(false)
  }
  parameter(k) {
    let v=this.values[k]||0
    if(k==='Economy trays'||k==='Premium trays')v=Math.max(v,this.values['Cabin service']*1.04)
    const [l,h]=rig.keys[k]
    const fraction=fan.test(k)?v-Math.floor(v):clamp((v-l)/(h-l))
    const knots=rig.knots
    if(!knots)return rig.steps*fraction
    let a=0,b=rig.steps
    while(a+1<b){
      const mid=(a+b)>>1
      if(knots[mid]>fraction)b=mid
      else a=mid
    }
    return a+(fraction-knots[a])/(knots[b]-knots[a])
  }
  update(redraw=true,affected=null) {
    this.airframe?.pose(this.values)
    for(const {mesh,refs,pose,negative} of this.joints){
      if(affected&&!mesh.userData.ids.some(id=>affected.has(id)))continue
      let visible=false
      for(let j=0;j<refs.length;j++){
        const {d,base,now}=refs[j]
        let xf=base
        if(d?.show){
          const [k,amount,above]=d.show
          if((this.values[k]>=amount)!==above||(d.upright&&this.values[d.upright]>.0001)){
            if(mesh.isInstancedMesh)mesh.setMatrixAt(j,zero)
            continue
          }
        }
        visible=true
        if(d?.samples!=null) {
          const key=this.parameter(d.joint),lo=Math.floor(key),r=key-lo
          const track=rig.tracks[d.samples]
          const a=track[lo],b=track[Math.min(lo+1,rig.steps)]
          const pos=left.fromArray(a,0).lerp(right.fromArray(b,0),r)
          const q=qa.fromArray(a,3).slerp(qb.fromArray(b,3),r).normalize()
          size.fromArray(a,7).lerp(right.fromArray(b,7),r)
          xf=now.compose(pos,q,size)
        }
        if(d?.weights!=null) {
          const w=rig.tracks[d.weights]
          for(let n=0;n<d.drivers.length;n++){
            const t=this.parameter(d.drivers[n]),lo=Math.floor(t),r=t-lo
            pose.morphTargetInfluences[n]=w[lo][n]*(1-r)+w[Math.min(lo+1,rig.steps)][n]*r
          }
          if(mesh.isInstancedMesh)mesh.setMorphAt(j,pose)
        }
        if(mesh.isInstancedMesh)mesh.setMatrixAt(j,negative?temp.multiplyMatrices(refl,xf):xf)
        else mesh.matrix.copy(xf)
      }
      mesh.visible=visible
      mesh.matrixWorldNeedsUpdate=true
      if(mesh.isInstancedMesh){
        if(mesh.morphTexture)mesh.morphTexture.needsUpdate=true
        mesh.instanceMatrix.needsUpdate=true
        mesh.boundingSphere=null
      }
    }
    if(redraw&&this.plane.motion===this){
      this.plane.renderer.shadowMap.needsUpdate=this.plane.sun.castShadow
      this.plane.request()
    }
  }
  adjust(keys,v){
    this.stop()
    const affected=new Set()
    for(const k of keys){
      this.values[k]=clamp(v,...rig.keys[k])
      for(const id of this.controls.get(k)||[])affected.add(id)
    }
    if(keys.includes('Cabin service')){
      for(const ctrl of ['Economy trays','Premium trays'])for(const id of this.controls.get(ctrl)||[])affected.add(id)
    }
    this.airframe?.adjust(keys,this.values)
    this.update(true,affected)
    this.onChange(false)
  }
  stop(){
    if(!this.running)return
    this.running=false
    cancelAnimationFrame(this.tick)
    this.onChange(false)
  }
  sampleAt(f){
    const t=clamp(f,1,rig.frames)-1,a=Math.floor(t),q=t-a
    const read=k=>{
      const curve=rig.animation[k]
      return curve?(1-q)*curve[a]+q*curve[Math.min(curve.length-1,a+1)]:0
    }
    this.airframe?.setTurns(read)
    for(const k of Object.keys(rig.keys)){
      const v=k.endsWith(' speed')?1:read(k)
      this.values[k]=fan.test(k)?(v+read('Fan turns'))%1:entry.test(k)?clamp(v+read('Passenger doors')):
                    freight.test(k)?clamp(v+read('Freight doors')):v
    }
    let i=0
    for(const [j,c] of motionShots.entries())if(c.frame<=f)i=j
    this.sample=f
    if(this.index!==i)this.move(i,true)
    this.update();this.onChange(false)
  }
  play(){
    if(this.running){this.stop();return}
    if(this.sample>=rig.frames)this.sample=1
    this.running=true
    let then=performance.now()
    const tick=now=>{
      if(!this.running)return
      if(!this.plane.initial&&!document.hidden) {
        const f=Math.min(rig.frames,this.sample+Math.min(110,Math.max(0,now-then))*rig.fps/1000)
        this.sampleAt(f)
        if(f===rig.frames){this.stop();return}
      }
      then=now
      this.tick=requestAnimationFrame(tick)
    }
    this.sampleAt(this.sample)
    this.tick=requestAnimationFrame(tick)
  }
}
