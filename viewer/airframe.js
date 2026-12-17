// The same nested joints used for the workshop, with twelve independent
// rotor frames. The original, aimed axes include toe-in and installation pitch.
import { Matrix4 } from 'three'
import { Mechanisms } from './actuators.js'

const spools=['LP','IP','HP']
const turn=2*Math.PI

export class Airframe {
  constructor(model){
    this.model=model
    this.gates=new Mechanisms(model.workshop)
    this.speed=model.motion.complete.speed
    this.axes={}
    this.fullTurns={}
    this.shafts=[]
    this.panels=[]
    for(const [j,array] of Object.entries(model.anatomy.axes)){
      const frame=new Matrix4().fromArray(array)
      this.axes[j]={frame,inverse:frame.clone().invert(),
                    basis:Object.fromEntries(spools.map(k=>[k,new Matrix4()]))}
      this.fullTurns[j]=0
    }
    this.spin=new Matrix4()
  }
  bind(children){
    this.shafts.length=0
    this.panels.length=0
    for(const obj of children){
      const ids=obj.userData.ids, part=this.model.items[ids[0]],p=part.props
      if(p?.swing){
        if(ids.length!==1)throw new Error('Batched moving cover')
        obj.frustumCulled=false
        this.panels.push([obj,p.node])
      }else if(p?.installation&&p.shaft&&p.shaft!=='Fixed'){
        obj.frustumCulled=false
        this.shafts.push([obj,this.axes[p.installation].basis[p.shaft],obj.matrix.clone()])
      }
    }
  }
  // The number of full turns matters when the other two shafts rotate at
  // different rates. Keep that count when a user pauses and adjusts the fan.
  adjust(keys,values){
    for(const j of Object.keys(this.axes)){
      const k='Fan '+j
      if(keys.includes(k))this.fullTurns[j]=Math.floor(this.fullTurns[j])+values[k]
    }
  }
  setTurns(read){
    for(const j of Object.keys(this.axes))this.fullTurns[j]=read('Fan '+j)+read('Fan turns')
  }
  opening(key,values){
    const value=values[key]||0
    const limit=this.model.motion.complete.limits[key]
    if(!limit)return value
    const [start,end,left]=limit
    const u=Math.min(1,Math.max(0,((values['High lift']||0)-start)/(end-start)))
    return Math.min(value,1-(1-left)*u)
  }
  pose(values){
    const g=this.gates
    for(const [i,key] of g.study.channels.entries())g.values[i]=this.opening(key,values)
    g.pose()
    for(const [j,{frame,inverse,basis}] of Object.entries(this.axes)){
      for(const tag of spools){
        const scale=values[tag+' speed']??1
        const dial=values[tag+' '+j]||0
        const phase=this.fullTurns[j]*this.speed[tag]*scale+dial
        this.spin.makeRotationX(phase*turn)
        basis[tag].multiplyMatrices(frame,this.spin).multiply(inverse)
      }
    }
    for(const [obj,axis,base] of this.shafts){
      obj.matrix.multiplyMatrices(axis,base)
      obj.matrixWorldNeedsUpdate=true
    }
    for(const [obj,node] of this.panels){
      obj.visible=!!g.visible[node]
      obj.matrix.copy(g.world[node])
      obj.matrixWorldNeedsUpdate=true
    }
  }
}
