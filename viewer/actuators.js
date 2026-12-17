// Read the actual nested linkages sampled in the assembled Blender aircraft.
// Each local transform has one input. Child parts inherit the motion of the
// hinge above them, even on a two-axis gimbal.
import { Matrix4, Quaternion, Vector3 } from 'three'

export class Mechanisms {
  constructor(study){
    this.study=study
    this.values=new Float64Array(study.channels.length).fill(1)
    this.matrices=study.nodes.map(n=>n.local?new Matrix4().fromArray(n.local):new Matrix4())
    this.world=study.nodes.map(()=>new Matrix4())
    this.visible=new Uint8Array(study.nodes.length).fill(1)
    this.p=new Vector3()
    this.x=new Vector3()
    this.q=new Quaternion()
    this.r=new Quaternion()
    this.s=new Vector3()
    this.y=new Vector3()
  }
  pose(){
    const {p,x,q,r,s,y}=this
    for(let k=0;k<this.world.length;k++){
      const n=this.study.nodes[k],out=this.world[k],matrix=this.matrices[k]
      let hidden=n.off||false
      if(n.track){
        const u=this.values[n.key]
        const tr=n.track
        let a=0,b=tr.length/11-1
        while(b-a>1){
          const j=(a+b)>>1
          if(tr[j*11]<=u)a=j
          else b=j
        }
        const i=11*a,j=11*b
        const t=(u-tr[i])/(tr[j]-tr[i])
        p.fromArray(tr,i+1).lerp(x.fromArray(tr,j+1),t)
        // Decimal key storage can push the dot of two nearly identical
        // orientations above 1. Renormalise before slerp or the interval
        // collapses to the first sample, visible at the end of long levers.
        q.fromArray(tr,i+4).normalize().slerp(r.fromArray(tr,j+4).normalize(),t)
        s.fromArray(tr,i+8).lerp(y.fromArray(tr,j+8),t)
        matrix.compose(p,q,s)
        if(n.switches)for(const step of n.switches)if(u>=step[0]-1e-10)hidden=!!step[1]
      }
      this.visible[k]=+!hidden
      if(n.parent>=0)out.multiplyMatrices(this.world[n.parent],matrix)
      else out.copy(matrix)
    }
  }
}
