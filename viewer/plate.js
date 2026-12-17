// Orthographic plate with a separate, lossless geometry index for picking.
// The small preview is replaced progressively as individual tiles arrive.
import { A, shots, tidy } from './library.js'
import { inflate, unbase64 } from './decode.js'

const $=id=>document.getElementById(id)
const clamp=(v,l,h)=>Math.max(l,Math.min(v,h))
const root='Atlas/Cutaway/'
const overview=[
  [2,153,377],[7,356,297],[10,812,287],[14,1000,259],
  [36,1447,290],[16,422,775],[26,1148,808],[32,819,846]
]
const compact=[[2,.195,-.11],[10,.545,-.095],[36,.834,.03],[16,.242,1.14],[31,.716,1.17]]
const pretty=n=>String(n).padStart(2,'0')
const distance=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y)
const svg='http://www.w3.org/2000/svg'
const controls=['platePicture','plateRules','plateStops','plateTip','plateName','plateType','plateNote','plateInfo','plateIndexText','plateAction','plateIsolate','plateVisit','plateZoom','plateList','plateIndex','plateLabels','plateLocations']
const localName=id=>tidy(A.items[id].title||A.items[id].name).replace(/^P41 E(\d) [LR] +/,'Engine $1 · ').replace(/^EQ (LH|RH) \d+ • /,'')
function hash(value){try{history.replaceState(null,'',value||location.href.split('#')[0])}catch{}}
function button(label,activate){
  const node=document.createElement('button')
  node.type='button'
  node.setAttribute('aria-label',label)
  node.addEventListener('click',activate)
  return node
}
function span(title,tag=''){
  const node=document.createElement('span')
  node.className=tag
  node.textContent=title
  return node
}

export class Plate {
  constructor(actions){
    this.actions=actions
    this.dialog=$('atlasPlate')
    for(const id of controls)this[id.slice(5)]= $(id)
    const p=this.meta=window.a380Plate
    this.allowed=new Set(p.image)
    this.solid=new Set(p.pick)
    this.tiles=new Map()
    this.hits=new Map()
    this.wait=new Map()
    this.parts=A.scenes['41'].items
    this.points=new Map()
    this.showTag=true
    this.life=0;this.hoverId=0
    this.ctx=this.Picture.getContext('2d',{alpha:false})
    this.preview=new Image()
    this.preview.onload=()=>this.draw()
    this.preview.src=shots['41-01'].file
    this.station=-1
    this.zoom=1
    this.nodes=[]
    this.entries=[]
    this.selected=null
    let group=''
    p.markers.forEach((s,j)=>{
      const num=pretty(j+1)
      if(s.group!==group){
        const header=document.createElement('h3')
        header.textContent=group=s.group
        this.Locations.append(header)
      }
      const entry=button(s.label,()=>{this.list(false);this.go(j)})
      entry.append(span(num),document.createTextNode(s.label))
      this.entries.push(entry)
      this.Locations.append(entry)
      const tag=button(s.label,()=>this.go(j))
      tag.hidden=true
      tag.dataset.index=j+1
      tag.append(span(num,'tagNo'),span(s.label,'tagTitle'))
      this.Stops.append(tag)
      const path=document.createElementNS(svg,'path'),dot=document.createElementNS(svg,'circle')
      const g=document.createElementNS(svg,'g')
      dot.setAttribute('r',3.65)
      g.append(path,dot);this.Rules.append(g)
      this.nodes[j]={tag,g,path,dot}
    })
    window.a380Pick=(key,value)=>{
      const raw=inflate(unbase64(value))
      const code=new Uint16Array(raw.buffer,raw.byteOffset,raw.byteLength/2)
      this.hits.set(key,code)
      if(this.hits.size>18)this.hits.delete(this.hits.keys().next().value)
      this.wait.get(key)?.(code)
      this.wait.delete(key)
    }
    const bind=(id,fn)=>$('plate'+id).addEventListener('click',fn)
    bind('Leave',()=>this.close())
    bind('Labels',()=>this.labels())
    bind('Index',()=>this.list(this.List.hidden))
    bind('Less',()=>this.zoomTo(this.zoom/1.52))
    bind('More',()=>this.zoomTo(this.zoom*1.52))
    bind('Fit',()=>this.reset())
    bind('Prev',()=>this.step(-1))
    bind('Next',()=>this.step(1))
    bind('Visit',()=>this.jump())
    bind('Isolate',()=>this.jump(true))
    $('listExit').onclick=()=>this.list(false)
    this.dialog.addEventListener('cancel',e=>{e.preventDefault();this.back()})
    this.dialog.addEventListener('keydown',e=>this.keyboard(e))
    addEventListener('resize',()=>{if(this.dialog.open)this.resize()})
    this.pointers()
  }
  open(ref='',previous){
    if(!this.dialog.open){
      this.restore=previous??location.hash
      this.dialog.showModal()
      this.Picture.focus({preventScroll:true})
      this.list(false)
    }
    this.resize()
    this.labels(true)
    if(/^\d+$/.test(ref)&&+ref>=1&&+ref<=this.nodes.length)this.go(+ref-1,false)
    else if(/^p\d+,\d+$/.test(ref)){
      const [x,y]=ref.slice(1).split(',').map(Number)
      this.reset()
      this.select(x,y,true)
    }else this.reset()
  }
  close(restore=true){
    this.life++
    this.glide=null;this.points.clear()
    this.dialog.close()
    if(restore)hash(this.restore)
    this.tiles.clear();this.hits.clear()
    this.Picture.width=1;this.Picture.height=1;this.Tip.hidden=true
  }
  back(){
    if(!this.List.hidden)this.list(false)
    else this.close()
  }
  keyboard(e){
    if(e.ctrlKey||e.altKey||e.metaKey)return
    if(e.key==='Escape'){e.preventDefault();this.back();return}
    const fn={arrowleft:()=>this.step(-1),arrowright:()=>this.step(1),
      '=':()=>this.zoomTo(this.zoom*1.4),'+':()=>this.zoomTo(this.zoom*1.4),'-':()=>this.zoomTo(this.zoom/1.4),
      '0':()=>this.reset(),home:()=>this.reset(),l:()=>this.labels(),i:()=>this.list(this.List.hidden),
      a:()=>this.close(),enter:()=>this.jump()}
    if(e.key==='Enter'&&e.target.closest('button'))return
    const action=fn[e.key.toLowerCase()]
    if(action){e.preventDefault();e.stopPropagation();action()}
  }
  list(active){
    this.List.hidden=!active
    this.Index.setAttribute('aria-expanded',String(active))
    if(active){
      this.entries.forEach((b,i)=>b.setAttribute('aria-current',String(i===this.station)))
      const entry=this.entries[Math.max(0,this.station)]
      entry.scrollIntoView({block:'nearest'});entry.focus({preventScroll:true})
    }else if(this.List.contains(document.activeElement))this.Index.focus()
  }
  labels(value=!this.showTag){
    this.showTag=value
    this.Labels.setAttribute('aria-pressed',String(value))
    this.Stops.hidden=!value
    this.Rules.style.display=value?'':'none'
    this.draw()
  }
  reset(){
    this.life++
    this.station=-1;this.selected=null;this.glide=null
    this.zoom=1;this.cx=this.meta.width/2;this.cy=this.meta.height/2
    this.info();this.draw()
    this.Tip.hidden=true
    hash('#atlas')
  }
  resize(){
    this.glide=null
    const w=this.w=this.dialog.clientWidth,h=this.h=this.dialog.clientHeight
    const density=this.ratio=Math.min(devicePixelRatio||1,2.25)
    this.Picture.width=Math.round(w*density);this.Picture.height=Math.round(h*density)
    this.mobile=w<=780
    this.mid=w*.5
    this.base=Math.min(w/(this.meta.width*.96),h*.87/this.meta.height)
    this.half=this.mobile?h*.447:h*.476
    this.draw()
  }
  info(){
    const pos=this.station,m=pos>=0?this.meta.markers[pos]:null
    const selected=this.selected!=null
    this.Info.classList.toggle('empty',!selected)
    this.IndexText.textContent=m?pretty(pos+1)+' / '+this.nodes.length:this.nodes.length+' stops'
    this.Type.textContent=m?m.group:selected?'Selected part':this.meta.visible.toLocaleString('en-US')+' visible parts'
    this.Name.textContent=m?m.label:selected?localName(this.selected):'Explore the cutaway'
    this.Note.textContent=m?m.note:selected?A.items[this.selected].path.map(tidy).filter(Boolean).join('  ·  '):
      (this.mobile?'Pinch to zoom. Tap a label or a part of the aircraft.':'Scroll to zoom. Select a label or click any part of the aircraft.')
    this.Note.hidden=!this.Note.textContent
    this.Action.hidden=!selected
    this.Isolate.hidden=!m||!this.actions.available()
    this.Visit.lastChild.nodeValue=this.actions.available()?(m?'Open in 3D':'Isolate in 3D'):'Open gallery'
    this.dialog.dataset.selected=selected?this.selected:''
    this.dialog.dataset.mark=m?pos+1:''
  }
  jump(isolate=false){
    if(this.selected==null)return
    const shot=this.meta.markers[this.station]?.view
    this.close(false)
    if(!this.actions.available())this.actions.photo(shot||'41-01')
    else if(isolate||!shot)this.actions.part(this.selected)
    else this.actions.camera(shot)
  }
  go(i,ease=true){
    this.life++;this.Tip.hidden=true
    const m=this.meta.markers[i]
    this.station=i;this.selected=this.parts[m.index-1]
    this.info()
    const target=Math.min(this.max,this.mobile?m.zoom*1.34:m.zoom*.79)
    const from={x:this.cx,y:this.cy,z:this.zoom}
    const hop=Math.hypot(this.cx-m.x,this.cy-m.y)*this.base
    const through=Math.min(this.zoom,target,Math.max(1,this.w/(1.55*Math.max(1,hop))))
    if(ease&&this.cx!=null&&!matchMedia('(prefers-reduced-motion: reduce)').matches){
      this.glide={from,x:m.x,y:m.y,z:target,v:through,t:performance.now(),duration:clamp(355+hop*.35,350,770)}
    }else{
      this.glide=null;this.zoom=target;this.cx=m.x;this.cy=m.y
    }
    hash('#atlas/'+pretty(i+1))
    this.draw()
  }
  step(by){
    if(!this.List.hidden)this.list(false)
    this.go(this.station<0?(by>0?0:this.nodes.length-1):(this.station+by+this.nodes.length)%this.nodes.length)
  }
  get max(){return 2.8/this.base}
  get scale(){return this.zoom*this.base}
  pos(x,y){return {x:this.cx+(x-this.mid)/this.scale,y:this.cy+(y-this.half)/this.scale}}
  project(x,y){return {x:this.mid+(x-this.cx)*this.scale,y:this.half+(y-this.cy)*this.scale}}
  zoomTo(value,x=this.mid,y=this.half){
    this.glide=null;this.Tip.hidden=true
    const point=this.pos(x,y)
    this.zoom=clamp(value,1,this.max)
    if(this.zoom<=1.00001){this.reset();return}
    this.cx=point.x-(x-this.mid)/this.scale;this.cy=point.y-(y-this.half)/this.scale
    this.draw()
  }
  limit(){
    const halfX=Math.min(this.meta.width/2,this.w*.37/this.scale)
    const halfY=Math.min(this.meta.height/2,this.h*.28/this.scale)
    const margin=clamp((this.zoom-1)*1.8,0,1)
    const lowX=this.meta.width*.5*(1-margin)+halfX*margin
    const lowY=this.meta.height*.5*(1-margin)+halfY*margin
    this.cx=clamp(this.cx,lowX,this.meta.width-lowX)
    this.cy=clamp(this.cy,lowY,this.meta.height-lowY)
  }
  pointers(){
    const canvas=this.Picture
    canvas.addEventListener('wheel',e=>{
      if(!this.dialog.open)return
      e.preventDefault()
      this.zoomTo(this.zoom*Math.exp(-clamp(e.deltaY*(e.deltaMode?15:1),-200,200)*.0037),e.clientX,e.clientY)
    },{passive:false})
    canvas.addEventListener('pointerdown',e=>{
      if(e.button!==0)return
      if(!this.List.hidden){this.list(false);return}
      this.glide=null;this.life++;this.hoverId++;this.Tip.hidden=true
      this.points.set(e.pointerId,{x:e.clientX,y:e.clientY})
      this.start=this.points.size===1?{x:e.clientX,y:e.clientY}:null
      canvas.setPointerCapture(e.pointerId)
      canvas.classList.add('moving')
    })
    canvas.addEventListener('pointermove',e=>{
      const id=e.pointerId,from=this.points.get(id),to={x:e.clientX,y:e.clientY}
      if(!from){if(!this.points.size&&e.pointerType==='mouse')this.hover(to);return}
      this.points.set(id,to)
      if(this.start&&distance(this.start,to)>4)this.start=null
      if(this.points.size===1){
        this.cx-=(to.x-from.x)/this.scale;this.cy-=(to.y-from.y)/this.scale
      }else if(this.points.size===2){
        const second=Array.from(this.points.keys()).find(k=>k!==id),b=this.points.get(second)
        const point=this.pos((from.x+b.x)*.5,(from.y+b.y)*.5)
        this.zoom=clamp(this.zoom*distance(to,b)/Math.max(1,distance(from,b)),1,this.max)
        this.cx=point.x-((to.x+b.x)*.5-this.mid)/this.scale
        this.cy=point.y-((to.y+b.y)*.5-this.half)/this.scale
      }
      this.draw()
    })
    const release=e=>{
      if(!this.points.has(e.pointerId))return
      this.points.delete(e.pointerId)
      if(!this.points.size)canvas.classList.remove('moving')
      const tap=e.type==='pointerup'&&this.start&&distance(this.start,{x:e.clientX,y:e.clientY})<=4
      this.start=null
      if(tap){const p=this.pos(e.clientX,e.clientY);this.select(p.x,p.y)}
    }
    for(const k of ['pointerup','pointercancel','lostpointercapture'])canvas.addEventListener(k,release)
    canvas.addEventListener('pointerleave',()=>{this.hoverId++;this.Tip.hidden=true})
  }
  async hit(x,y){
    x=Math.floor(x);y=Math.floor(y)
    const {width:w,height:h,unit}=this.meta
    if(x<0||y<0||x>=w||y>=h)return null
    const i=Math.floor(x/unit),j=Math.floor(y/unit),key=i+'_'+j
    if(!this.solid.has(key))return null
    let tile=this.hits.get(key)
    if(!tile){
      const loading=this.wait.get(key)
      if(loading)tile=await loading.promise
      else tile=await new Promise(resolve=>{
        const script=document.createElement('script')
        const listeners=[resolve]
        const done=b=>listeners.forEach(f=>f(b))
        done.promise=new Promise(f=>listeners.push(f))
        this.wait.set(key,done)
        script.src=root+'H'+key+'.js'
        script.onload=()=>script.remove()
        script.onerror=()=>{done(null);this.wait.delete(key);script.remove()}
        document.head.append(script)
      })
    }
    const k=tile?.[(y%unit)*Math.min(unit,w-i*unit)+(x%unit)]
    return k?this.parts[k-1]:null
  }
  async select(px,py,focus=false){
    const x=Math.floor(px),y=Math.floor(py)
    this.Tip.hidden=true
    const guard=++this.life
    const id=await this.hit(x,y)
    if(guard!==this.life||!this.dialog.open)return
    if(id==null){
      this.station=-1;this.selected=null;this.chosen=null;this.info();this.draw()
      hash('#atlas')
      return
    }
    this.station=-1;this.selected=id;this.info()
    if(focus||this.zoom<2.2){
      this.cx=x;this.cy=y;this.zoom=this.mobile?10:5.25
    }
    this.chosen={x,y};this.draw()
    hash('#atlas/p'+x+','+y)
  }
  async hover(pt){
    const point=this.pos(pt.x,pt.y),guard=++this.hoverId
    const id=await this.hit(point.x,point.y)
    if(guard!==this.hoverId||!this.dialog.open||this.points.size)return
    this.Tip.hidden=id==null
    this.Picture.style.cursor=id!=null?'pointer':''
    if(id!=null){
      this.Tip.textContent=localName(id)
      this.Tip.style.left=clamp(pt.x+14,4,this.w-this.Tip.offsetWidth-5)+'px'
      this.Tip.style.top=clamp(pt.y+18,5,this.h-this.Tip.offsetHeight-8)+'px'
    }
  }
  draw(){
    if(!this.dialog.open||this.request)return
    this.request=requestAnimationFrame(t=>{
      this.request=0
      if(!this.dialog.open||!Number.isFinite(this.cx+this.cy))return
      this.render(t)
    })
  }
  load(key){
    let frame=this.tiles.get(key)
    if(!frame){
      const im=new Image()
      im.decoding='async'
      frame={im,ready:false,seen:this.tick}
      im.onload=()=>{frame.ready=true;this.draw()}
      im.src=root+key+'.jpg'
      this.tiles.set(key,frame)
    }
    frame.seen=this.tick
    return frame.ready?frame.im:null
  }
  paintLevel(level){
    const {unit,pad,width,height}=this.meta
    const scale=2**level
    const tw=unit*scale
    const a=this.pos(0,0),b=this.pos(this.w,this.h)
    const flat=this.ctx
    const d=this.ratio
    const L=Math.floor(a.x/tw),T=Math.floor(a.y/tw)
    const R=Math.min(Math.floor(b.x/tw),Math.ceil(width/tw)-1)
    const B=Math.min(Math.floor(b.y/tw),Math.ceil(height/tw)-1)
    let possible=0,painted=0
    for(let i=Math.max(0,L);i<=R;i++){
      for(let j=Math.max(0,T);j<=B;j++){
        const key=level+'_'+i+'_'+j
        if(!this.allowed.has(key))continue
        possible++
        const bitmap=this.load(key)
        if(!bitmap)continue
        const p=this.project(tw*i,tw*j)
        const x=Math.round(p.x*d),y=Math.round(p.y*d)
        const dx=Math.min(unit,Math.ceil(width/scale)-i*unit),dy=Math.min(unit,Math.ceil(height/scale)-j*unit)
        const px=Math.round((p.x+dx*scale*this.scale)*d)-x
        const py=Math.round((p.y+dy*scale*this.scale)*d)-y
        flat.drawImage(bitmap,i?pad:0,j?pad:0,dx,dy,x,y,px,py)
        painted++
      }
    }
    return painted===possible
  }
  render(time){
    const g=this.glide
    if(g){
      const p=clamp((time-g.t)/g.duration,0,1)
      const u=p*p*(3-2*p),v=1-u
      this.cx=g.from.x*v+g.x*u;this.cy=g.from.y*v+g.y*u
      this.zoom=Math.exp((v*v*Math.log(g.from.z)+2*u*v*Math.log(g.v)+u*u*Math.log(g.z)))
      if(p<1)this.draw()
      else this.glide=null
    }
    this.tick=(this.tick||0)+1
    this.limit()
    const ctx=this.ctx,d=this.ratio
    ctx.setTransform(1,0,0,1,0,0)
    ctx.fillStyle='#263c4f'
    ctx.fillRect(0,0,this.Picture.width,this.Picture.height)
    ctx.imageSmoothingEnabled=true
    ctx.imageSmoothingQuality='high'
    if(this.preview.complete&&this.preview.naturalWidth){
      const p=this.project(0,0)
      ctx.drawImage(this.preview,p.x*d,p.y*d,this.meta.width*this.scale*d,this.meta.height*this.scale*d)
    }
    const level=clamp(Math.floor(Math.log2(1/(this.scale*d))+.26),this.meta.finest,4)
    if(level<4)this.paintLevel(level+1)
    const ready=this.paintLevel(level)
    this.Picture.dataset.level=String(level)
    this.Picture.dataset.settled=String(ready&&!this.glide)
    this.Picture.dataset.transform=[this.cx,this.cy,this.mid,this.half,this.scale].join(',')
    if(this.tiles.size>46){
      for(const [key,entry] of this.tiles){
        if(entry.seen<this.tick-1)this.tiles.delete(key)
      }
    }
    this.Zoom.textContent=this.zoom.toFixed(this.zoom>9.96||this.zoom===1?0:1)+'×'
    if(this.selected!=null&&this.station<0&&this.chosen){
      const p=this.project(this.chosen.x,this.chosen.y)
      ctx.strokeStyle='#081928dd';ctx.lineWidth=4*d;ctx.beginPath()
      ctx.arc(p.x*d,p.y*d,10*d,0,Math.PI*2);ctx.stroke()
      ctx.lineWidth=2*d;ctx.strokeStyle='#ffda75';ctx.stroke()
    }
    this.leaders()
  }
  leaders(){
    if(!this.showTag)return
    const seen=new Set(),boxes=[]
    const foot=$('plateBottom').getBoundingClientRect(),cap=$('plateHead').getBoundingClientRect()
    const left=10,right=this.w-10,top=cap.bottom+8
    const bottom=this.mobile?foot.top-6:this.h-19
    const avoid=this.Info.getBoundingClientRect()
    boxes.push([avoid.left-14,avoid.top-12,avoid.right+18,this.h])
    const lower=$('plateControls').getBoundingClientRect()
    boxes.push([lower.left-16,lower.top-12,lower.right+12,this.h])
    function fits(box){
      if(box[0]<left||box[1]<top||box[2]>right||box[3]>bottom)return false
      return boxes.every(r=>box[2]+6<r[0]||r[2]+6<box[0]||box[3]+7<r[1]||r[3]+7<box[1])
    }
    const place=(i,poss,small=false)=>{
      const m=this.meta.markers[i],p=this.project(m.x,m.y)
      if(p.x<1||p.x>this.w-1||p.y<top-12||p.y>bottom+14)return
      const {g,dot,tag,path}=this.nodes[i]
      tag.classList.toggle('tiny',small);tag.classList.toggle('current',i===this.station)
      tag.hidden=false
      const a=tag.offsetWidth/2,h=tag.offsetHeight/2
      for(const slot of poss){
        const x=clamp(slot.x,left+a,right-a),y=clamp(slot.y,top+h,bottom-h)
        const box=[x-a,y-h,x+a,y+h]
        if(!fits(box))continue
        seen.add(i);boxes.push(box)
        tag.style.left=x+'px';tag.style.top=y+'px'
        g.style.display=''
        const endX=clamp(p.x,box[0]+12,box[2]-12)
        const tx=(endX-p.x)*.5+p.x
        const ty=(y-p.y)*.45+p.y
        path.setAttribute('d','M'+p.x+' '+p.y+' L'+tx+' '+ty+' L'+endX+' '+y)
        dot.setAttribute('cx',p.x);dot.setAttribute('cy',p.y)
        return true
      }
      return false
    }
    if(this.zoom<1.53&&this.station<0){
      const tiny=this.mobile&&this.w<590
      for(const [idx,x,y] of tiny?compact:overview){
        const pos=tiny?{x:this.w*x,y:this.half+(y-.5)*this.meta.height*this.scale}:this.project(x*15,y*15)
        place(idx,[pos])
      }
    }else{
      const priority=this.meta.markers.map((m,i)=>{
        const p=this.project(m.x,m.y)
        const dist=Math.hypot((p.x-this.mid)*.86,p.y-this.half)
        return {p,i,dist:i===this.station?-1:dist}
      }).sort((a,b)=>a.dist-b.dist)
      const spaced=[]
      for(const {p,i} of priority){
        if(p.x<0||p.y<top||p.x>right||p.y>bottom||spaced.some(x=>distance(p,x)<(this.mobile?49:66)))continue
        const dy=p.y<this.half+15?-1:1,dx=p.x<this.mid?-1:1
        const slots=[[52*dx,82*dy],[54*dx,-91*dy],[-52*dx,96*dy],[-60*dx,-77*dy],[120*dx,26*dy]]
          .map(([x,y])=>({x:p.x+x,y:p.y+y}))
        if(place(i,slots)||place(i,slots,true))spaced.push(p)
        if(spaced.length>=(this.mobile?5:12))break
      }
    }
    this.nodes.forEach(({tag,g},i)=>{if(!seen.has(i)){tag.hidden=true;g.style.display='none'}})
  }
}
