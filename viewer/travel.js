// Every truck, stay and leaf uses the transform sampled in the installed
// aircraft. Interpolate between film frames at the screen's own refresh rate.
import { Matrix4, Quaternion, Vector3 } from 'three'
import { A } from './library.js'

export class Travel {
  constructor(stage,f){
    this.stage=stage
    this.parts=[]
    this.frame=f
    this.prev=0
    this.running=false
    this.sign=f>=A.travel.frames?-1:1
    this.q=new Quaternion()
    this.r=new Quaternion()
    this.p=new Vector3()
    this.t=new Vector3()
    this.s=new Vector3()
    this.b=new Vector3()
    this.matrices=new Map()
    this.moved=true
  }
  bind(children){
    this.parts.length=0
    this.matrices.clear()
    for(const obj of children){
      const ids=obj.userData.ids
      const k=A.items[ids[0]].props?.travel
      if(k==null)continue
      if(!this.matrices.has(k))this.matrices.set(k,new Matrix4())
      obj.frustumCulled=false
      this.parts.push({obj,mat:this.matrices.get(k)})
    }
    this.prev=0
    this.moved=true
  }
  update(){
    const t=performance.now()
    const n=A.travel.frames
    if(this.running&&this.prev){
      this.frame+=this.sign*A.travel.fps*Math.min(.16,(t-this.prev)/1000)
      if(this.frame>=n){this.frame=2*n-this.frame;this.sign=-1}
      if(this.frame<=1){this.frame=2-this.frame;this.sign=1}
      this.moved=true
    }
    this.prev=t
    if(this.moved){
      const {p,t:next,s,b,q,r}=this
      for(const [k,matrix] of this.matrices){
        const tr=A.travel.tracks[k]
        const last=tr.length/10-1
        const local=(this.frame-1)*last/(n-1)
        const at=Math.min(last-1,Math.floor(local))
        const u=local-at,i=10*at,j=i+10
        p.fromArray(tr,i).lerp(next.fromArray(tr,j),u)
        q.fromArray(tr,i+3).slerp(r.fromArray(tr,j+3),u)
        s.fromArray(tr,i+7).lerp(b.fromArray(tr,j+7),u)
        matrix.compose(p,q,s)
      }
      for(const {obj,mat} of this.parts){
        obj.matrix.copy(mat)
        obj.matrixWorldNeedsUpdate=true
      }
      const f=this.frame
      this.stage.canvas.dataset.gear=f.toFixed(5)
      const range=document.getElementById('legPosition')
      range.value=Math.round(f)
      const label=f<1.01?'Down':f>240.99?'Up':f<=41?'Opening':f<=201?'Folding':'Closing'
      const output=document.getElementById('legPhase')
      const phase=this.sign<0&&f>1.01&&f<240.99?(f<=41?'Closing':f<=201?'Extending':'Opening'):label
      if(output.textContent!==phase)output.textContent=phase
      range.setAttribute('aria-valuetext',phase+', frame '+Math.round(f))
      this.stage.renderer.shadowMap.needsUpdate=this.stage.sun.castShadow
      this.moved=false
    }
    if(this.running)this.stage.request()
  }
  seek(f){
    this.frame=Math.max(1,Math.min(f,A.travel.frames))
    this.sign=f>=A.travel.frames?-1:1
    this.moved=true
    this.start(false)
  }
  start(active){
    this.running=active
    this.prev=0
    this.stage.request()
  }
}
