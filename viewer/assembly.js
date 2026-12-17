// The same 4,250 placements back the assembled model and the exploded study.
// Only batch matrices translate. Mesh buffers stay shared while the slider moves.
import { Box3, Vector3, Matrix4 } from 'three'
import { A, shots } from './library.js'
const clamp=x=>Math.min(1,Math.max(0,x))
const v=a=>new Vector3().fromArray(a)
const byID=new Map()
if(A.assembly)A.scenes['45'].items.forEach((id,i)=>byID.set(id,A.assembly.membership[i]))
const at=(g,p)=>{
  const x=clamp((p-g.start)/(g.end-g.start))
  return x*x*(3-2*x)
}
const inSet=(g,scope)=>!scope||g.code===scope||scope==='@'+g.family
const bySet=scope=>A.scenes['45'].items.filter(id=>inSet(A.assembly.groups[byID.get(id)],scope))

// Fit a subset to the same physical datum. A whole system retains enough
// room for its motion at both ends of the stroke.
export function studyPose(id,scope,p){
  if(!scope)return shots[id]
  const ids=bySet(scope)
  const family=scope.startsWith('@')
  const direction=family&&['@4','@5','@7'].includes(scope)?[-1.85,-1,.91]:
    /^engine|pylon/.test(scope)?[-.94,-1,.36]:[-.56,-1,.38]
  let axis=v(direction).normalize()
  const m=new Matrix4().lookAt(axis,new Vector3(),new Vector3(0,0,1))
  const inverse=m.clone().transpose()
  const box=new Box3()
  for(const k of ids){
    const t=A.items[k],g=A.assembly.groups[byID.get(k)]
    const delta=v(g.delta)
    const b=t.box.clone().translate(delta).applyMatrix4(inverse)
    box.union(b)
    if(family)box.union(t.box.clone().applyMatrix4(inverse))
  }
  const size=box.getSize(new Vector3())
  const target=box.getCenter(new Vector3()).applyMatrix4(m)
  const span=Math.max(size.x,size.y/.575)*1.13
  m.setPosition(target.clone().addScaledVector(axis,Math.max(70,span*1.41)))
  return {...shots[id],world:m.toArray(),focus:target.toArray(),sx:0,sy:0,ortho:span,
          scope,spread:family?p:1}
}

export class Assembly {
  constructor(stage,shot){
    this.stage=stage
    this.scope=shot.scope||''
    this.ids=bySet(this.scope)
    this.parts=[]
    this.p=shot.spread??1
    this.sign=this.p>.5?-1:1
    this.running=false
    this.prev=0
    this.blocks=A.assembly.groups.map(g=>({g,d:v(g.delta),offset:new Vector3()}))
    this.views=new Map()
    for(const id of this.ids){
      const o=A.items[id]
      this.views.set(id,{...o,box:o.box.clone(),block:byID.get(id)})
    }
    this.position()
  }
  position(){
    for(const b of this.blocks)b.offset.copy(b.d).multiplyScalar(at(b.g,this.p))
    this.moved=true
  }
  item(id){
    const v=this.views.get(id)
    v.box.copy(A.items[id].box).translate(this.blocks[v.block].offset)
    return v
  }
  bounds(){
    if(!this.swept){
      const cover=new Box3(),tmp=new Box3()
      for(const id of this.ids){
        const o=A.items[id]
        cover.union(o.box)
        cover.union(tmp.copy(o.box).translate(this.blocks[byID.get(id)].d))
      }
      this.swept=cover
    }
    return this.swept
  }
  envelope(){
    const b=new Box3()
    for(const id of this.ids)b.union(this.item(id).box)
    return b
  }
  bind(children){
    this.parts=[]
    for(const obj of children){
      const ids=obj.userData.ids,k=byID.get(ids[0])
      const offset=this.blocks[k].offset
      const m=obj.matrix.elements
      this.parts.push({obj,offset,x:m[12],y:m[13],z:m[14]})
    }
    this.prev=0
    this.moved=true
  }
  update(){
    const now=performance.now()
    if(this.running&&this.prev){
      this.p+=this.sign*Math.min(140,now-this.prev)/6625
      if(this.p>=1){this.p=1;this.sign=-1;this.hold=now+720}
      if(this.p<=0){this.p=0;this.sign=1;this.hold=now+1050}
      this.position()
    }
    this.prev=this.hold>now?0:now
    if(this.moved){
      for(const {obj,offset,x,y,z} of this.parts){
        obj.matrix.setPosition(x+offset.x,y+offset.y,z+offset.z)
        obj.matrixWorldNeedsUpdate=true
      }
      const n=Math.round(this.p*100)
      this.stage.canvas.dataset.separation=this.p.toFixed(5)
      this.stage.canvas.dataset.blocks=String(this.ids.length)
      document.getElementById('splitRange').value=Math.round(this.p*1000)
      document.getElementById('splitAmount').textContent=n+'%'
      this.stage.renderer.shadowMap.needsUpdate=this.stage.sun.castShadow
      this.moved=false
    }
    if(this.running)this.stage.request()
  }
  seek(v){
    this.p=clamp(v)
    this.sign=this.p>=1?-1:1
    this.position()
    this.start(false)
  }
  start(play){
    this.running=play
    this.hold=0
    this.prev=0
    this.stage.request()
    if(!play)this.stage.afterMove(110)
  }
}
