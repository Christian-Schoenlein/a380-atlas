// Metric coordinates shared with Blender. +X points aft, +Y to starboard.
import {inflate,unbase64} from './decode.js'

export const clamp=(v,l,h)=>Math.max(l,Math.min(v,h))
const turn=(from,to)=>Math.atan2(Math.sin(to-from),Math.cos(to-from))
const mix=(a,b,t)=>a+(b-a)*t
const q=(v)=>v*v*(3-2*v)
const tau=Math.PI*2
const dist=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1])
function sample(list,t){
  const at=clamp(t,0,list.length-1)
  const a=Math.floor(at),b=Math.min(a+1,list.length-1)
  return list[a].map((x,i)=>mix(x,list[b][i],at-a))
}

export class Decks {
  constructor(data) {
    Object.assign(this,data)
    this.grids=data.decks.map(g=>inflate(unbase64(g.clearance)))
    this.plans=data.decks.map(g=>inflate(unbase64(g.plan)))
    this.last=this.route.positions.length-1
    this.speed=1.28
    this.elapsed=0
    this.seek(0)
  }
  address(x,y) {
    const j=Math.floor((y-this.origin[1])/this.step)
    const i=Math.floor((x-this.origin[0])/this.step)
    return i<0||j<0||i>=this.width||j>=this.height?-1:j*this.width+i
  }
  clear(k,x,y){return this.grids[k][this.address(x,y)]||0}
  closest(k,x,y) {
    const w=this.width,[left,top]=this.origin,u=this.step
    x=clamp(x,k?11.02:5.76,55.06);y=clamp(y,-3.04,3.04)
    let d=Infinity,index=0
    const ix=(x-left)/u-.5,jx=(y-top)/u-.5
    // Prefer a usable part of the aisle to the very edge of a seat.
    for(let i=Math.max(0,Math.floor(ix)-137);i<Math.min(w,ix+138);i++) {
      const di=1.7*(ix-i)**2
      if(di>d)continue
      for(let j=0;j<this.height;j++){
        const pos=i+j*w, free=this.grids[k][pos]
        if(!free)continue
        const score=di+(jx-j)**2+150/(.22+free*.12)
        if(score<d){d=score;index=pos}
      }
    }
    if(!Number.isFinite(d))throw new Error('Location outside the decks')
    return [left+(index%w+.5)*u,top+(Math.floor(index/w)+.5)*u]
  }
  jump(k,x,y,az=k?0:Math.PI,pitch=-.13){
    this.riding=null
    this.playing=false
    this.manual=true
    this.deck=k
    this.pose=[...this.closest(k,x,y),this.eyes[k],az,pitch]
    this.seekNearest()
  }
  seekNearest(){
    let best=Infinity
    const {positions:p}=this.route
    for(let j=0;j<p.length;j++){
      const d=(p[j][0]-this.pose[0])**2+(p[j][1]-this.pose[1])**2+4*(p[j][2]-this.pose[2])**2
      if(d<best){best=d;this.elapsed=j}
    }
    return Math.sqrt(best)
  }
  seek(frame) {
    this.elapsed=clamp(frame,0,this.last)
    this.pose=sample(this.route.positions,this.elapsed)
    this.deck=Number(this.pose[2]>(this.eyes[0]+this.eyes[1])/2)
    this.manual=false
    this.riding=null
    if(this.elapsed>=this.last)this.playing=false
  }
  play(){
    if(this.playing){this.playing=false;return}
    if(this.manual)this.seekNearest()
    this.seek(this.elapsed>=this.last-1?0:this.elapsed)
    this.playing=true
  }
  get flight(){
    if(this.riding)return this.riding.index
    if(this.manual)return -1
    const i=this.route.sections[Math.round(this.elapsed)]
    return i===1?0:i===3?1:-1
  }
  steer(yaw,pitch){
    this.playing=false
    this.pose[3]+=yaw
    this.pose[4]=clamp(this.pose[4]+pitch,-1.47,1.47)
  }
  near(max=1.12){
    if(this.flight>=0)return this.flight
    return this.stairs.findIndex(steps=>dist(this.pose,steps[this.deck?steps.length-1:0])<=max)
  }
  board(index,reverse=false) {
    if(index<0)return
    this.playing=false
    let route=this.stairs[index], upper=!!this.deck
    if(this.flight>=0){
      let point=0,d=Infinity
      route.forEach(([x,y,z],i)=>{
        const k=Math.hypot(this.pose[0]-x,this.pose[1]-y,this.pose[2]-z)
        if(k<d){d=k;point=i}
      })
      const a=route[point][3]
      upper=(Math.cos(this.pose[3]-a)<0)!==reverse
      route=upper?route.slice(0,point+1):route.slice(point)
    }else if(dist(this.pose,route[upper?route.length-1:0])>.15){
      const p=route[upper?route.length-1:0]
      this.pose=[...p.slice(0,3),p[3]+(upper?Math.PI:0),-.13]
    }
    this.manual=true
    const from=this.pose.slice()
    if(upper)route=route.slice().reverse()
    this.riding={index,route,from,upper,age:0,duration:Math.max(1.05,5.55*route.length/199)}
  }
  update(dt,fwd=0,side=0,spin=0,brisk=false) {
    if(this.riding){
      const r=this.riding
      r.age+=dt
      const t=clamp(r.age/r.duration,0,1)
      const [x,y,z,az]=sample(r.route,(r.route.length-1)*t)
      // Aim ahead around the handrail so the next treads stay in view.
      const bend=r.index?q(Math.min(1,t*6))*q(Math.min(1,(1-t)*3.6)):0
      const yaw=az+(r.upper?Math.PI:0)+bend*(r.upper?-.59:.45)
      const fade=q(Math.min(1,t*5.2))
      const [px,py,pz,pa,pp]=r.from
      const pitch=-.14+(r.upper?-.393:.41)*Math.min(1,(1-t)*5)-(r.upper?.388:.056)*bend
      this.pose=[mix(px,x,fade),mix(py,y,fade),mix(pz,z,fade),pa+turn(pa,yaw)*fade,mix(pp,pitch,fade)]
      this.deck=Number(z>(this.eyes[0]+this.eyes[1])/2)
      if(t>=1){
        this.riding=null
        this.deck=r.upper?0:1
        this.seekNearest()
      }
      return true
    }
    if(this.playing){
      this.seek(this.elapsed+dt*this.route.fps)
      return true
    }
    if(!fwd&&!side&&!spin)return false
    this.pose[3]+=spin*dt*1.72
    if(!fwd&&!side)return true
    if(this.flight>=0){
      this.board(this.flight,fwd<0)
      return true
    }
    this.manual=true
    let [x,y,,a]=this.pose
    const scale=dt*this.speed*(brisk?1.86:1)/Math.max(1,Math.hypot(fwd,side))
    const dx=(Math.cos(a)*fwd+Math.sin(a)*side)*scale
    const dy=(Math.sin(a)*fwd-Math.cos(a)*side)*scale
    const count=Math.ceil(Math.hypot(dx,dy)/(.456*this.step))||1
    for(let i=0;i<count;i++){
      const j=this.near(.315)
      if(j>=0&&fwd>.3){
        const s=this.stairs[j][this.deck?this.stairs[j].length-1:0]
        if(Math.cos(a-s[3])*(this.deck?-1:1)>.72&&dist([x,y],s)<.198){
          this.pose[0]=x;this.pose[1]=y
          this.board(j)
          return true
        }
      }
      const xx=x+dx/count,yy=y+dy/count
      const canX=this.clear(this.deck,xx,y),canY=this.clear(this.deck,x,yy)
      if(canX&&canY&&this.clear(this.deck,xx,yy)){x=xx;y=yy}
      else if(canX&&(!canY||Math.abs(dx)>Math.abs(dy)))x=xx
      else if(canY)y=yy
    }
    this.pose[0]=x;this.pose[1]=y
    return true
  }
  bearing(){
    return (this.pose[3]%tau+tau)%tau
  }
}
