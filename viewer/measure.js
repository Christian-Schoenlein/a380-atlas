// World-space dimensions, using a fresh intersection with the full mesh.
import {Vector3} from 'three'
import {A,tidy} from './library.js'
const $=id=>document.getElementById(id)
const show=(n,active)=>n.setAttribute('aria-pressed',String(!!active))
const text=(id,value)=>{$(id).textContent=value}
const line=(a,b)=>'M'+a.join(' ')+'L'+b.join(' ')
const axis=['X','Y','Z']
const tag=p=>p.name||tidy(A.items[p.id].name)
const short=(v,imperial)=>{
  if(imperial){
    const units=Math.round(10*v/.0254),ft=Math.floor(units/120)
    return (ft?ft+'′ ':'')+((units%120)/10).toFixed(1)+'″'
  }
  return v<.01?(v*1000).toFixed(1)+' mm':v<1?(100*v).toFixed(1)+' cm':v.toFixed(v<15?3:2)+' m'
}

export class Measure {
  constructor(report){
    this.points=[]
    this.report=report
    this.generation=0
    this.feet=false
    const canvas=$('aircraft')
    const down=new Set()
    canvas.addEventListener('pointerdown',e=>{
      if(!this.plane)return
      down.add(e.pointerId)
      this.pressed=down.size===1&&e.button===0?[e.clientX,e.clientY]:null
    })
    canvas.addEventListener('pointermove',e=>{
      if(this.pressed&&Math.hypot(e.clientX-this.pressed[0],e.clientY-this.pressed[1])>5)this.pressed=null
    })
    const release=e=>{
      down.delete(e.pointerId)
      const tap=this.pressed
      this.pressed=null
      if(!this.plane||!tap||down.size||e.type==='pointercancel')return
      this.mark(e.clientX,e.clientY)
    }
    canvas.addEventListener('pointerup',release)
    canvas.addEventListener('pointercancel',release)
    $('clearPoints').onclick=()=>this.reset()
    $('units').onclick=()=>{this.feet=!this.feet;this.redraw()}
    $('undoPoint').onclick=()=>{this.points.pop();this.preset='';this.generation++;this.redraw()}
    for(const b of $('intervals').children)b.onclick=()=>this.standard(b.dataset.dim)
  }
  open(plane){
    this.plane=plane
    document.body.classList.add('measuring')
    $('tape').hidden=$('marks').hidden=false
    show($('measure'),true)
    const s=plane.activeShot
    $('intervals').hidden=!A.dimensions||!!plane.pickInfo||plane.frameWidth<55||!['01','02'].includes(s.scene)
    plane.drawMeasures=cam=>this.draw(cam)
    this.reset()
  }
  close(){
    if(!this.plane)return
    this.plane.drawMeasures=null
    this.plane=null
    this.generation++
    this.pressed=null
    document.body.classList.remove('measuring')
    $('tape').hidden=$('marks').hidden=true
    show($('measure'),false)
  }
  reset(){
    this.points=[]
    this.preset=''
    this.generation++
    this.redraw()
  }
  standard(key){
    const dim=A.dimensions[key]
    this.generation++
    this.preset=key
    this.points=[dim.minimum,dim.maximum].map(o=>({name:o.name,point:new Vector3().fromArray(o.point)}))
    this.redraw()
  }
  async mark(x,y){
    if(this.resolving===this.generation)return
    const gen=++this.generation
    this.resolving=gen
    $('tape').setAttribute('aria-busy','true')
    try{
      const pick=await this.plane.pick(x,y,true)
      if(!this.plane||gen!==this.generation)return
      if(!pick){text('metricLabel','Pick a visible surface');return}
      if(this.points.length===2)this.points=[]
      this.preset=''
      this.points.push(pick)
    }catch(error){
      this.report('Could not resolve this surface. Zoom in and try again.')
    }finally{
      if(gen===this.resolving){this.resolving=null;$('tape').removeAttribute('aria-busy')}
    }
    if(this.plane&&gen===this.generation)this.redraw()
  }
  redraw(){
    const [a,b]=this.points,sel=this.preset
    const metres=sel?A.dimensions[sel].metres:b?a.point.distanceTo(b.point):0
    const label=short(metres,this.feet)
    text('metricLabel',sel?'Parked aircraft · '+sel:'Distance on model')
    text('readout',b?label:a?'Pick the second point':'Pick two points')
    text('units',this.feet?'Show metres':'Show feet')
    $('points').replaceChildren()
    const components=$('millimetres')
    components.hidden=!b||!!sel
    if(!b)delete $('tape').dataset.metres
    if(b){
      $('tape').dataset.metres=metres.toFixed(7)
      const d=b.point.clone().sub(a.point)
      components.textContent=axis.map((k,i)=>k+' '+short(Math.abs(d.getComponent(i)),this.feet)).join('  ·  ')
      text('callout',label)
    }
    for(const [i,p] of this.points.entries()){
      const row=document.createElement('span')
      const name=tag(p)
      row.title=name+'   '+p.point.toArray().map(t=>t.toFixed(4)).join(', ')+' m'
      row.textContent=(i?'B    ':'A    ')+name
      $('points').append(row)
    }
    for(const b of $('intervals').children)show(b,b.dataset.dim===sel)
    $('clearPoints').disabled=!a
    $('undoPoint').disabled=!a||!!sel
    this.draw(this.plane.live)
  }
  draw(cam){
    const {width:w,height:h}=this.plane.canvas.getBoundingClientRect()
    const project=p=>{
      const q=p.clone().project(cam)
      if(q.z< -1||q.z>1||!Number.isFinite(q.x+q.y))return null
      return [(q.x+1)*w/2,(1-q.y)*h/2]
    }
    const [a,b]=this.points.map(p=>project(p.point))
    const both=a&&b
    for(const [p,id] of [[a,'pointA'],[b,'pointB']]){
      const marker=$(id)
      marker.style.display=p?'':'none'
      if(p){marker.setAttribute('cx',p[0]);marker.setAttribute('cy',p[1])}
    }
    const label=$('callout')
    label.hidden=!both
    let guides='',solid=''
    if(both){
      let l=a,r=b
      if(this.preset==='Length'){
        l=project(new Vector3(0,0,.4))||a
        r=project(new Vector3(this.points[1].point.x,0,.4))||b
      }else if(this.preset==='Height'){
        const v=this.points[1].point
        l=project(new Vector3(v.x,v.y,0))||a
      }
      const dx=r[0]-l[0],dy=r[1]-l[1],size=Math.max(1,Math.hypot(dx,dy))
      const tx=-dy/size,ty=dx/size
      const lift=this.preset==='Length'?17:this.preset==='Height'?15:0
      const shift=(p,k)=>[p[0]+tx*k,p[1]+ty*k]
      const start=shift(l,lift),end=shift(r,lift)
      guides=line(a,start)+line(b,end)
      solid=line(start,end)
      if(lift)for(const p of [start,end])solid+=line(shift(p,-5),shift(p,5))
      const mid=[(start[0]+end[0])*.5,(start[1]+end[1])*.5]
      if(size<125)mid[1]-=27
      label.style.left=mid[0]+'px'
      label.style.top=mid[1]+'px'
    }
    $('guides').setAttribute('d',guides)
    $('leader').setAttribute('d',solid)
  }
}
