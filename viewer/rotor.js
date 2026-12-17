// Rigid rotation around three horizontal axes. The separated exhibit uses
// the same drive rates as the running engine and different pivot heights.
import { Matrix4 } from 'three'
import { A } from './library.js'
const shafts=['LP','IP','HP']
export class Rotor {
  constructor(stage){
    this.stage=stage
    this.spin={LP:0,IP:0,HP:0}
    this.on=new Set(shafts)
    this.running=false
    this.rig=Object.fromEntries(shafts.map(s=>[s,new Matrix4()]))
    this.parts=[]
    this.mounted=stage.activeShot.scene==='42'
    if(this.mounted){
      this.drives={}
      for(const [id,matrix] of Object.entries(A.anatomy.axes)){
        const frame=new Matrix4().fromArray(matrix)
        this.drives[id]={frame,inverse:frame.clone().invert(),basis:Object.fromEntries(shafts.map(s=>[s,new Matrix4()]))}
      }
    }
    this.prev=0
  }
  bind(children){
    this.parts.length=0
    for(const obj of children){
      const ids=obj.userData.ids
      const props=A.items[ids[0]].props
      const tag=props?.shaft
      if(!tag||tag==='Fixed')continue
      const axis=this.mounted?this.drives[props.installation].basis[tag]:this.rig[tag]
      this.parts.push({obj,axis,base:obj.matrix.clone()})
    }
    this.prev=0
  }
  update(){
    const t=performance.now()
    const dt=this.running&&this.prev?Math.min(.08,(t-this.prev)/1000):0
    this.prev=t
    for(const shaft of shafts){
      if(this.on.has(shaft))this.spin[shaft]=(this.spin[shaft]+dt*A.rotor.rates[shaft]/A.rotor.period)%1
      const angle=Math.PI*2*this.spin[shaft]
      const mat=this.rig[shaft].makeRotationX(angle)
      const z=this.stage.activeShot.scene==='40'?A.rotor.height[shaft]:0
      mat.setPosition(0,z*Math.sin(angle),z*(1-Math.cos(angle)))
    }
    if(this.mounted){
      for(const {frame,inverse,basis} of Object.values(this.drives)){
        for(const tag of shafts)basis[tag].multiplyMatrices(frame,this.rig[tag]).multiply(inverse)
      }
    }
    for(const {obj,axis,base} of this.parts){
      obj.matrix.multiplyMatrices(axis,base)
      obj.matrixWorldNeedsUpdate=true
    }
    this.stage.canvas.dataset.shafts=shafts.map(s=>this.spin[s].toFixed(7)).join(',')
    if(this.running&&this.on.size)this.stage.request()
  }
  start(active){
    this.running=active
    this.prev=0
    this.stage.request()
  }
  toggle(key){
    if(this.on.has(key))this.on.delete(key)
    else this.on.add(key)
    this.prev=0
    this.stage.request()
    return this.on.has(key)
  }
}
