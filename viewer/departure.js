import { A } from './library.js'
import { FlightPath } from './flight-path.js'

// Play in place so the current viewpoint remains under the user's control.
export class Departure {
  constructor(stage,shot) {
    this.stage=stage
    this.frame=shot.native
    this.flight=new FlightPath(A)
    this.moved=true
    this.running=false
    this.last=0
  }
  bind(children) {
    this.flight.bind(children)
    this.moved=true
    this.last=0
  }
  update(){
    const now=performance.now()
    const {frames,fps}=A.departure
    if(this.running&&this.last){
      this.frame+=fps*Math.min(.16,(now-this.last)/1000)
      if(this.frame>frames)this.frame=1+this.frame-frames
      this.moved=true
    }
    this.last=now
    if(this.moved){
      const {gear,load,lift}=this.flight.pose(this.frame)
      this.gear=gear
      const dataset=this.stage.canvas.dataset
      dataset.departure=[this.frame,gear,load,lift].map(v=>v.toFixed(5)).join(',')
      const time=((this.frame-1)/fps).toFixed(1)+' s'
      const range=document.getElementById('legPosition')
      range.value=Math.round(this.frame)
      document.getElementById('legPhase').textContent=time
      const state=gear<=0?'down':gear>=1?'stowed':'retracting'
      const description=time+', gear '+state+', wing load '+Math.round(load*100)+'%, high lift '+Math.round(lift*100)+'%'
      range.setAttribute('aria-valuetext',description)
      range.setAttribute('title',description)
      this.stage.renderer.shadowMap.needsUpdate=this.stage.sun.castShadow
      this.moved=false
    }
    if(this.running)this.stage.request()
  }
  seek(f) {
    this.frame=Math.max(1,Math.min(f,A.departure.frames))
    this.moved=true
    this.start(false)
  }
  start(play){
    if(play&&this.frame>=A.departure.frames)this.frame=1
    this.running=play
    this.last=0
    this.stage.request()
  }
}
