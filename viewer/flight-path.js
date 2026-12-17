// Coordinates are in the same aircraft frame as the Blender installation.
import { Matrix4, Quaternion, Vector3 } from 'three'
import { unbase64 } from './decode.js'

export class Rail {
  constructor(track) {
    this.track=track
    this.matrix=new Matrix4()
    this.p=new Vector3()
    this.q=new Quaternion()
    this.s=new Vector3()
  }
  sample(t) {
    const {track,p,q,s,matrix}=this
    const end=track.length/10-1
    const at=end*Math.max(0,Math.min(1,t))
    const a=Math.min(end-1,Math.floor(at)),u=at-a
    const i=10*a,j=i+10
    p.fromArray(track,i).lerp(position.fromArray(track,j),u)
    q.fromArray(track,i+3).normalize().slerp(rotation.fromArray(track,j+3).normalize(),u)
    s.fromArray(track,i+7).lerp(scale.fromArray(track,j+7),u)
    matrix.compose(p,q,s)
  }
}
const position=new Vector3(),rotation=new Quaternion(),scale=new Vector3()

export class FlightPath {
  constructor(data) {
    this.data=data
    const study=this.study=data.departure
    if(!study.samples){
      const array=unbase64(study.values)
      study.samples=new Float32Array(array.buffer,array.byteOffset,array.byteLength/4)
      study.values=null
    }
    this.pods=study.rails.map(track=>new Rail(track))
    this.legs=new Map()
    this.links=[]
    this.surfaces=[]
    this.gates=[]
  }
  bind(children) {
    const {items,travel}=this.data
    const {drives}=this.study
    this.links.length=this.surfaces.length=this.gates.length=0
    this.legs.clear()
    for(const obj of children){
      const id=obj.userData.ids[0]
      const p=items[id].props||{}
      const link=drives[id]
      if(p.travel==null&&!link&&!p.departure)continue
      obj.frustumCulled=false
      if(link){
        this.links.push([obj,this.pods[link[0]].matrix,new Matrix4().fromArray(link[1])])
      }else if(p.travel!=null){
        const index=p.travel
        if(!this.legs.has(index))this.legs.set(index,new Rail(travel.tracks[index]))
        this.links.push([obj,this.legs.get(index).matrix,null])
      }
      if(p.gate)this.gates.push([obj,...p.gate])
      if(p.shapes&&obj.morphTargetInfluences)this.surfaces.push([obj.morphTargetInfluences,...p.shapes])
    }
  }
  pose(frame) {
    const {study}=this
    const f=Math.max(0,Math.min(study.frames-1,frame-1))
    const index=Math.min(study.frames-2,Math.floor(f)),dt=f-index
    const at=key=>study.controls[key][index]*(1-dt)+study.controls[key][index+1]*dt
    const u=f/(study.frames-1)
    for(const rail of this.pods)rail.sample(u)
    const gear=at('Gear travel')
    for(const rail of this.legs.values())rail.sample(gear)
    for(const [obj,pose,local] of this.links){
      if(local)obj.matrix.multiplyMatrices(pose,local)
      else obj.matrix.copy(pose)
      obj.matrixWorldNeedsUpdate=true
    }
    for(const [obj,key,on] of this.gates)obj.visible=(at(key)>=.0001)===on
    const n=study.samples,stride=study.width
    for(const [weights,start,size] of this.surfaces){
      const row=index*stride+start
      for(let j=0;j<size;j++)weights[j]=n[row+j]*(1-dt)+n[row+stride+j]*dt
    }
    return {gear,load:at('Wing load'),lift:at('High lift')}
  }
}
