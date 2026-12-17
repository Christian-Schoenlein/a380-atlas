import { A } from './library.js'
import { Mechanisms } from './actuators.js'

export class Workshop extends Mechanisms{
  constructor(stage){
    super(A.workshop)
    this.stage=stage
    this.slots=[]
    this.target=''
    this.running=false
    this.phase=0
    this.prev=0
    this.dirty=true
  }
  bind(children){
    this.slots.length=0
    for(const obj of children){
      const o=A.items[obj.userData.ids[0]]
      if(o.props?.swing){
        obj.frustumCulled=false
        this.slots.push([obj,o.props.node])
      }
    }
    this.dirty=true
  }
  indices(){
    const key=this.target
    if(!key)return this.study.channels.map((_,i)=>i)
    if(key.startsWith('@'))return this.study.groups[key.slice(1)].props.map(v=>this.study.channels.indexOf(v))
    return [+key]
  }
  position(){
    const keys=this.indices()
    return keys.reduce((q,i)=>q+this.values[i],0)/keys.length
  }
  change(key){
    this.running=false
    this.target=key
    this.dirty=true
    this.stage.request()
  }
  start(play){
    this.running=play
    this.phase=Math.acos(Math.max(-1,Math.min(1,this.position()*2-1)))
    this.prev=0
    this.stage.request()
  }
  seek(u){
    for(const k of this.indices())this.values[k]=u
    this.dirty=true
    this.stage.request()
  }
  update(){
    if(this.running){
      const t=performance.now()
      if(this.prev){
        this.phase+=Math.min(.125,(t-this.prev)/1000)*Math.PI*2*24/this.study.period
        this.seek(.5+.5*Math.cos(this.phase))
      }
      this.prev=t
      this.stage.request()
    }
    if(!this.dirty)return
    this.pose()
    for(const [obj,index] of this.slots){
      obj.matrix.copy(this.world[index])
      obj.matrixWorldNeedsUpdate=true
      obj.visible=Boolean(this.visible[index])
    }
    const position=this.position()
    const label=Math.round(position*100)+'%'
    const range=document.getElementById('accessRange')
    range.value=Math.round(position*1000)
    range.setAttribute('aria-valuetext',label)
    document.getElementById('accessLevel').textContent=label
    const data=this.stage.canvas.dataset
    data.blocks=String(this.stage.itemList().length)
    data.service=Array.from(this.values,v=>v.toFixed(5)).join(',')
    this.stage.renderer.shadowMap.needsUpdate=this.stage.sun.castShadow
    this.dirty=false
  }
}
