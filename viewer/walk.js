import {Decks,clamp} from './walk-engine.js'
import {A} from './library.js'
import {icon} from './icons.js'

const el=id=>document.getElementById(id)
const text=(id,t)=>{const a=el(id);if(a.textContent!==t)a.textContent=t}
const clock=v=>Math.floor(v/60)+':'+String(Math.floor(v%60)).padStart(2,'0')
const keyboard=new Set(['a','d','w','s','arrowleft','arrowup','arrowright','arrowdown','shift'])
const cache=[]
function planImage(m,k) {
  if(cache[k])return cache[k]
  const canvas=document.createElement('canvas')
  canvas.width=m.width;canvas.height=m.height
  const p=canvas.getContext('2d')
  const im=p.createImageData(m.width,m.height)
  const palette=[[0,0,0,0],[104,133,156,135],[134,163,187,190],[210,227,239,250],[58,92,118,255]]
  const grid=m.plans[k]
  for(let i=0;i<grid.length;i++)im.data.set(palette[grid[i]],4*i)
  p.putImageData(im,0,0)
  p.strokeStyle='#e6b64e';p.lineWidth=7;p.lineCap='round'
  for(const path of m.stairs){
    p.beginPath()
    for(const [x,y] of path)p.lineTo((x-m.origin[0])/m.step,(y-m.origin[1])/m.step)
    p.stroke()
  }
  return cache[k]=canvas
}
const seatRows=Object.entries(A.eyes).filter(([id])=>id.endsWith('A')||id.endsWith('D')).map(([id,v])=>{
  const [x,y,z]=v.eye
  return {x,row:parseInt(id),k:Number(z>7.9),c:v.cabin}
})
function position(m){
  if(m.flight>=0)return m.flight===0?'Forward staircase':'Rear staircase'
  const [x]=m.pose
  if(x>53.12)return 'Aft lobby'
  if(x<7.64)return 'Boarding door'
  if(m.deck){
    if(x<11.62)return 'Forward landing'
    if(x>16.68&&x<20.47)return 'Forward galley'
    if(x>=20.47&&x<23.93)return 'Forward lobby'
    if(x>38.51&&x<42.1)return 'Mid-cabin lobby'
    if(x>48.48&&x<49.68)return 'Aft doors'
  }else{
    if(x>15.48&&x<18.22)return 'Forward cross aisle'
    if(x>=18.22&&x<19.72)return 'Crew rest entrance'
    if(x>31.8&&x<33.36)return 'Overwing doors'
    if(x>43.7&&x<46.86)return 'Aft cross aisle'
  }
  let d=99,key
  for(const s of seatRows)if(s.k===m.deck&&Math.abs(x-s.x)<d){d=Math.abs(x-s.x);key=s}
  const name=m.deck?(x<17?'First':x<49?'Business':'Economy'):x<16?'Premium Economy':'Economy'
  return d<1.38?name+' · Row '+key.row:name
}

export class Walker {
  constructor(plane,{seat,end,point,frame=0,source=''}){
    this.plane=plane
    this.end=end;this.seat=seat
    const m=this.model=new Decks(A.walk)
    this.keys=new Set()
    this.stick=[0,0]
    this.lifetime=new AbortController()
    this.paintDeck=-1
    this.raf=null
    this.pressed=false
    this.mark=0
    this.lastTime=0
    this.startTime=0
    this.listen()
    if(point){
      const [x,y,z,a,p]=point
      m.jump(Number(z>7.9),x,y,a,p)
    }else m.seek(frame)
    plane.walk=m
    this.source=A.flight?.skies[source.slice(0,2)]?source:''
    plane.setShot('01-15',null,{id:'walk',scene:this.source.slice(0,2)||'01',focus:[8,0,6.6],ortho:0,lens:16.7,sx:0,sy:0,world:[1,0,0,0,0,1,0,0,0,0,1,0,6.7,-2.324,6.696,1]})
    el('walker').hidden=false
    el('walkSeek').max=m.last
    this.initial=m.pose.slice()
    this.sync()
  }
  bind(target,type,f,opts={}){
    ;(typeof target==='string'?el(target):target).addEventListener(type,f,{...opts,signal:this.lifetime.signal})
  }
  idle(){
    this.keys.clear()
    this.stick=[0,0]
    el('padKnob').style.transform=''
    this.down=null
    this.dragID=null
    this.model.playing=false
    this.updateLabel()
  }
  dispose(){
    cancelAnimationFrame(this.raf)
    this.raf=null
    this.idle()
    this.lifetime.abort()
    el('walker').hidden=true
    el('walkHelp').classList.remove('fade')
    this.plane.walk=null
    this.plane.canvas.removeAttribute('data-position')
  }
  locate(k,x,y,yaw){
    this.idle()
    this.model.jump(k,x,y,yaw)
    this.plane.live.zoom=1
    this.sync(true)
  }
  manual(){
    this.model.playing=false
    el('walkHelp').classList.add('fade')
  }
  reset(){
    this.idle()
    this.plane.live.zoom=1
    this.model.seek(0)
    this.sync(true)
  }
  play(){
    this.keys.clear()
    this.model.play()
    el('walkHelp').classList.add('fade')
    this.updateLabel()
    this.pump()
  }
  stairs(){
    const m=this.model,j=m.near()
    if(m.riding)return
    this.idle()
    if(j>=0){
      this.manual()
      m.board(j)
      this.sync()
      this.pump()
    }else{
      const k=m.pose[0]<32?0:1
      const step=m.stairs[k].at(m.deck?-1:0)
      this.locate(m.deck,step[0],step[1],step[3]+(m.deck?Math.PI:0))
    }
  }
  updateLabel(){
    const m=this.model
    const running=!!m.playing
    if(this.lastRunning!==running){
      this.lastRunning=running
      const b=el('walkPlay'),label=running?'Pause':'Play walk'
      b.replaceChildren(icon(running?'pause':'play'),document.createTextNode(label))
      b.setAttribute('aria-label',running?'Pause cabin tour':'Play cabin tour')
      b.setAttribute('aria-pressed',String(running))
    }
    const upstairs=m.deck===1
    text('walkingDeck',upstairs?'Upper deck':'Main deck')
    text('walkingPlace',position(m))
    const label=m.riding?'On stairs':m.near()<0?(m.pose[0]<32?'Front stairs':'Rear stairs'):(upstairs?'Go down':'Go up')
    const b=el('stairs')
    if(b.lastElementChild.textContent!==label)b.lastElementChild.textContent=label
    b.disabled=!!m.riding
    if(document.activeElement!==el('walkSeek')||running)el('walkSeek').value=Math.round(m.elapsed)
    text('walkTime',clock(m.elapsed/m.route.fps)+' / '+clock(m.last/m.route.fps))
  }
  sync(jump=false){
    const m=this.model
    const [x,y,z,a]=m.pose
    this.plane.walkTo(m.pose,jump)
    this.plane.canvas.dataset.position=m.pose.map(q=>q.toFixed(4)).join(',')
    this.updateLabel()
    if(this.paintDeck!==m.deck){
      const canvas=el('walkDrawing')
      const ctx=canvas.getContext('2d')
      ctx.clearRect(0,0,canvas.width,canvas.height)
      ctx.imageSmoothingQuality='high'
      ctx.drawImage(planImage(m,m.deck),0,0,canvas.width,canvas.height)
      this.paintDeck=m.deck
      el('walkMain').setAttribute('aria-pressed',String(m.deck===0))
      el('walkUpper').setAttribute('aria-pressed',String(m.deck===1))
    }
    const ix=(x-m.origin[0])/(m.step*m.width)*100
    const iy=(y-m.origin[1])/(m.step*m.height)*100
    el('walkPlan').setAttribute('aria-valuenow',String(Math.round(ix)))
    el('walkPlan').setAttribute('aria-valuetext',position(m))
    const p=el('walkPointer')
    p.style.left=ix+'%';p.style.top=iy+'%'
    p.style.transform='translate(-50%,-50%) rotate('+a+'rad)'
    const now=performance.now()
    if(jump||now-this.mark>400){
      const loc=m.manual?'#walk/'+(m.deck?'u':'m')+x.toFixed(2)+','+y.toFixed(2)+','+m.bearing().toFixed(3):'#walk/'+Math.round(m.elapsed)
      const id=this.source?loc+'/'+this.source:loc
      if(location.hash!==id)try{history.replaceState(null,'',id)}catch{}
      this.mark=now
    }
  }
  pump(){
    if(this.raf||this.lifetime.signal.aborted)return
    const run=now=>{
      this.raf=null
      const m=this.model
      const dt=this.lastTime?Math.min(.091,(now-this.lastTime)*.001):.023
      this.lastTime=now
      if(el('panel').open||document.hidden){this.lastTime=0;return}
      const held=(...keys)=>Number(keys.some(k=>this.keys.has(k)))
      const forward=held('w','arrowup')-held('s','arrowdown')+this.stick[1]
      const side=held('d')-held('a')+this.stick[0]
      const spin=held('arrowleft')-held('arrowright')
      const changed=m.update(dt,forward,side,spin,this.keys.has('shift'))
      if(changed)this.sync()
      if(m.playing||m.riding||spin||side||forward)this.raf=requestAnimationFrame(run)
      else{
        this.lastTime=0
        if(m.manual){m.seekNearest();this.updateLabel()}
      }
    }
    this.raf=requestAnimationFrame(run)
  }
  handle(e) {
    const k=e.key.toLowerCase(),m=this.model
    if(e.target===el('walkSeek')&&k.startsWith('arrow'))return false
    if(k==='escape'){this.end();return true}
    if(k===' '){if(!e.repeat&&!m.riding)this.play();return true}
    if(k==='r'){this.reset();return true}
    if(k==='e'){if(!e.repeat)this.stairs();return true}
    if(k==='m'||k==='c')return true
    if(k==='enter'&&e.target===el('walkPlan')){this.seat();return true}
    if(keyboard.has(k)){
      this.manual()
      this.keys.add(k)
      this.pump()
      return true
    }
    return false
  }
  listen(){
    const m=this.model,p=this.plane
    this.bind('leaveWalk','click',()=>this.end())
    this.bind('walkSeat','click',()=>this.seat())
    this.bind('stairs','click',()=>this.stairs())
    this.bind('walkPlay','click',()=>this.play())
    this.bind('walkSeek','input',e=>{
      this.manual()
      m.seek(Number(e.target.value))
      this.sync(false)
    })
    this.bind('walkSeek','change',e=>{this.sync(true);e.target.blur()})
    for(const [k,id] of ['walkMain','walkUpper'].entries())this.bind(id,'click',()=>{
      if(k===m.deck)return
      const [x,y]=m.pose
      this.locate(k,clamp(x,k?11.27:6.78,54.89),Math.sign(y||1)*(k?1.12:1.32),k?0:Math.PI)
    })
    this.bind('walkPlan','click',e=>{
      const r=e.currentTarget.getBoundingClientRect()
      const x=m.origin[0]+m.step*m.width*(e.clientX-r.left)/r.width
      const y=m.origin[1]+m.step*m.height*(e.clientY-r.top)/r.height
      this.locate(m.deck,x,y,x<12?0:x>51?Math.PI:Math.cos(m.pose[3])<0?Math.PI:0)
    })
    this.bind('walkPlan','keydown',e=>{
      if(!['ArrowLeft','ArrowRight'].includes(e.key))return
      e.stopPropagation();e.preventDefault()
      this.locate(m.deck,m.pose[0]+(e.key==='ArrowLeft'?-1:1)*1.5,m.pose[1],m.pose[3])
    })
    this.bind(window,'keyup',e=>this.keys.delete(e.key.toLowerCase()))
    this.bind(window,'blur',()=>this.idle())
    this.bind(window,'visibilitychange',()=>{if(document.hidden)this.idle()})
    this.bind('panel','close',()=>{if(m.riding)this.pump()})
    this.bind(p.canvas,'pointerdown',e=>{
      if(m.riding||this.down||e.button!==0)return
      p.canvas.setPointerCapture(e.pointerId)
      this.down={x:e.clientX,y:e.clientY,id:e.pointerId}
    })
    this.bind(p.canvas,'pointermove',e=>{
      if(!this.down||this.down.id!==e.pointerId||m.riding)return
      const dx=e.clientX-this.down.x,dy=e.clientY-this.down.y
      this.down.x=e.clientX;this.down.y=e.clientY
      this.manual()
      const f=clamp(3./Math.min(innerWidth,innerHeight),.0025,.0067)/p.live.zoom
      m.steer(dx*f,dy*f)
      this.sync()
    })
    const move=e=>{
      if(this.dragID!==e.pointerId)return
      const b=el('walkPad').getBoundingClientRect(),r=b.width*.311
      const x=e.clientX-b.left-b.width*.5,y=e.clientY-b.top-b.height*.5
      const k=Math.max(r,Math.hypot(x,y))
      this.stick=[x/k,-y/k]
      el('padKnob').style.transform='translate('+r*x/k+'px,'+r*y/k+'px)'
      this.pump()
    }
    this.bind('walkPad','pointerdown',e=>{
      el('walkPad').setPointerCapture(e.pointerId)
      this.manual();this.dragID=e.pointerId
      move(e)
    })
    this.bind('walkPad','pointermove',move)
    for(const name of ['pointerup','pointercancel','lostpointercapture']){
      this.bind(p.canvas,name,e=>{if(this.down?.id===e.pointerId)this.down=null})
      this.bind('walkPad',name,e=>{
        if(this.dragID!==e.pointerId)return
        this.dragID=null;this.stick=[0,0]
        el('padKnob').style.transform=''
      })
    }
  }
}
