import * as T from 'three'
import atlas from '../../../assets/cockpit/avionics.json'
import {renderDisplay} from './displays.js'
import {overhead,glare,pedestal,main,controls,controlValue} from './layout.js'

// Keep the actual LCD quads and UV orientation exported from Blender, including
// the two standby instruments sharing a part. Give each a small independent
// texture so that changing an engine doesn't re-upload the entire atlas.
const sizes={ISIS:[192,192],DDR:[192,192],BRAKE:[160,160],EFB:[666,450],RMP:[480,237],CLOCK:[224,84]}
const dimensions=Object.entries(atlas)
function screenKind(uv,i){
  const u=uv.getX(i),v=1-uv.getY(i)
  for(const [name,[a,b,c,d]] of dimensions){
    if(Math.min(Math.abs(a-u),Math.abs(c-u))<.0002&&Math.min(Math.abs(b-v),Math.abs(d-v))<.0002)return name
  }
}
function glass(w,h){
  const el=document.createElement('canvas')
  el.width=w;el.height=h
  const map=new T.CanvasTexture(el)
  map.colorSpace=T.SRGBColorSpace
  map.anisotropy=4
  const material=new T.MeshBasicMaterial({map,toneMapped:false})
  return {ctx:el.getContext('2d',{alpha:false}),material,map}
}

function patchLCDs(stage,items,get){
  const previous=[]
  for(const mesh of stage.model.children){
    const original=mesh.geometry
    if(!original.attributes.uv||!original.index||!items[mesh.userData.ids[0]].name.startsWith('FD · '))continue
    const uv=original.attributes.uv
    const names=Array.from({length:uv.count},(_,i)=>screenKind(uv,i))
    if(names.some(k=>!k))continue
    const changed=original.clone()
    const replacements=[]
    changed.clearGroups()
    for(let i=0;i<names.length;i++){
      const [a,b,c,d]=atlas[names[i]]
      changed.attributes.uv.setXY(i,Math.round((uv.getX(i)-a)/(c-a)),Math.round((1-uv.getY(i)-b)/(d-b)))
    }
    for(let i=0;i<changed.index.count;i+=6){
      const kind=names[changed.index.getX(i)]
      changed.addGroup(i,6,replacements.length)
      replacements.push(get(kind).material)
    }
    previous.push({mesh,original,material:mesh.material})
    mesh.geometry=changed
    mesh.material=replacements.length===1?replacements[0]:replacements
  }
  return ()=>{
    for(const {mesh,original,material} of previous){
      mesh.geometry.dispose()
      mesh.geometry=original
      mesh.material=material
    }
  }
}

function plane(group,p,x,y,z,width,height,material){
  const m=new T.Mesh(new T.PlaneGeometry(width/1000,height/1000),material)
  m.position.copy(p(x,y,z))
  m.quaternion.setFromRotationMatrix(p.matrix)
  group.add(m)
  return m
}

const segments={'0':'abcdef','1':'bc','2':'abdeg','3':'abcdg','4':'bcfg','5':'acdfg','6':'acdefg','7':'abc','8':'abcdefg','9':'abcdfg','-':'g','+':'gh'}
function digits(ctx,x,y,str,h){
  const cell=.859*h
  ctx.fillStyle='#ffbd60'
  for(let i=0;i<str.length;i++){
    ctx.save()
    ctx.translate(x+(i-(str.length-1)/2)*cell,y)
    ctx.scale(h,h)
    for(const [k,a,b,vertical] of [['a',0,-.47],['b',.293,-.235,1],['c',.293,.235,1],['d',0,.47],['e',-.293,.235,1],['f',-.293,-.235,1],['g',0,0],['h',0,0,1]]){
      if(!segments[str[i]]?.includes(k))continue
      ctx.save()
      ctx.translate(a,b)
      if(vertical)ctx.rotate(Math.PI*.5)
      const r=vertical?.205:.27
      ctx.beginPath()
      for(const [u,v] of [[-r,0],[-r+.054,-.057],[r-.054,-.057],[r,0],[r-.054,.057],[-r+.054,.057]])ctx.lineTo(u,v)
      ctx.fill()
      ctx.restore()
    }
    ctx.restore()
  }
}

const annunciators=controls.filter(c=>c.led||c.id.startsWith('sd:'))
function buttons(group){
  const w=104,h=88,cols=8,rows=Math.ceil(annunciators.length/cols)
  const {ctx,map,material}=glass(w*cols,h*rows)
  const position=[],uv=[],index=[]
  for(const [i,c] of annunciators.entries()){
    const x=i%cols,y=Math.floor(i/cols)
    const key=c.id.startsWith('sd:')
    for(const [u,v] of [[0,0],[1,0],[1,1],[0,1]]){
      const a=c.p(c.x+(u-.5)*(key?18:c.p===glare?17:18.7),
        c.y+(key?5.8:0)+(v-.5)*(key?1.8:c.height-1.6),6.12)
      position.push(...a.toArray())
      uv.push((x+(u?.976:.024))/cols,1-(y+(v?.024:.976))/rows)
    }
    for(const k of [0,1,2,0,2,3])index.push(i*4+k)
  }
  const geo=new T.BufferGeometry()
  geo.setAttribute('position',new T.Float32BufferAttribute(position,3))
  geo.setAttribute('uv',new T.Float32BufferAttribute(uv,2))
  geo.setIndex(index)
  group.add(new T.Mesh(geo,material))
  const caps=geo.attributes.position
  const lastStroke=annunciators.map(()=>0)
  function move(){
    for(let i=0;i<annunciators.length;i++){
      const {stroke,p}=annunciators[i]
      if(lastStroke[i]===stroke)continue
      lastStroke[i]=stroke
      for(let j=i*4;j<i*4+4;j++){
        caps.setXYZ(j,position[j*3]-p.w.x*stroke,position[j*3+1]-p.w.y*stroke,position[j*3+2]-p.w.z*stroke)
      }
      caps.needsUpdate=true
    }
  }
  function update(s){
    ctx.textAlign='center'
    ctx.textBaseline='middle'
    for(const [i,c] of annunciators.entries()){
      const {id}=c,active=controlValue(s,id)
      const label=id==='fd'?'FD':id==='autoThrust'?'A/THR':''
      const available=id==='start'&&s.apu.available||id.startsWith('ext')&&!active
      const dark=!s.power&&!available
      const selected=id.startsWith('sd:')
      const auto=/^(bat|apuBat|gen|apuGen|pack|air|main)/.test(id)
      ctx.save()
      ctx.translate(i%cols*w,Math.floor(i/cols)*h)
      const bg=ctx.createLinearGradient(0,0,0,h)
      bg.addColorStop(0,'#3c4755');bg.addColorStop(.24,'#252d37');bg.addColorStop(1,'#141a23')
      ctx.fillStyle=selected?(active&&!dark?'#4cff94':'#161d25'):bg
      ctx.fillRect(0,0,w,h)
      if(!selected){
        const lit=(auto?!active:active)||available
        const hue=available||label?'#58ff9b':auto?'#fdfdff':'#55cfff'
        ctx.fillStyle=dark||!lit?'#131a21':hue
        ctx.fillRect(18,13,w-36,7)
        ctx.font=label?'bold 26px Arial':'bold 27px Arial'
        ctx.fillStyle=label?'#e1e9fa':dark||!lit?'#37404b':hue
        const read=available?'AVAIL':label||(auto?'OFF':'ON')
        ctx.fillText(read,w/2,h*.61,w-15)
      }
      ctx.restore()
    }
    map.needsUpdate=true
  }
  return {material,update,map,move}
}

// A small rotary selector on the spare face of the overhead dome panel.
// The parked exhibit condenses the engine start panel into this one control.
function selector(group){
  const p=overhead
  const {ctx:c,map,material}=glass(472,410)
  plane(group,p,128,353,1.1,118,102.5,material)
  c.fillStyle='#778b9c';c.fillRect(0,0,472,410)
  c.fillStyle='#52667b';c.beginPath();c.roundRect(4,4,464,402,12);c.fill()
  c.strokeStyle='#acc1d4';c.lineWidth=1.6
  c.beginPath();c.roundRect(14,14,444,382,7);c.stroke()
  c.textAlign='center';c.fillStyle='#f0f5ff';c.font='bold 24px Arial'
  c.fillText('ENG START',236,57)
  c.font='bold 20px Arial'
  c.fillText('NORM',236,109);c.fillText('IGN',370,164);c.fillText('START',370,188)
  c.fillStyle='#c8d6e5';c.fillText('CRANK',99,177)
  for(const a of [-1,0,1]){
    c.save();c.translate(236,237);c.rotate(a)
    c.fillRect(-3,-111,6,26);c.restore()
  }
  for(const x of [36,436])for(const y of [36,374]){
    c.fillStyle='#1f2c3a';c.beginPath();c.arc(x,y,11,0,Math.PI*2);c.fill()
    c.fillStyle='#b8c2ca';c.beginPath();c.arc(x,y,9,0,Math.PI*2);c.fill()
    c.fillStyle='#445062';c.fillRect(x-7,y-1.8,14,3.6)
  }
  map.needsUpdate=true
  const pivot=new T.Group()
  pivot.quaternion.setFromRotationMatrix(p.matrix)
  pivot.position.copy(p(128,345,0))
  group.add(pivot)
  const knob=new T.Group()
  pivot.add(knob)
  const part=(parent,geometry,z,colour)=>{
    const m=new T.Mesh(geometry,new T.MeshStandardMaterial({color:colour,roughness:.43}))
    m.position.z=z/1000
    parent.add(m)
    return m
  }
  for(const [r,R,h,z,col] of [[23,23,4,3,0x263344],[21,22,3,6,0x85909b],[16,18,16,15,0xc0cbd7],[14,16,2,24,0xe2e4e6]]){
    const o=part(pivot,new T.CylinderGeometry(r*.001,R*.001,h*.001,48),z,col)
    o.rotation.x=Math.PI/2
  }
  part(knob,new T.BoxGeometry(.012,.036,.01),26,0xd3d9dd)
  part(knob,new T.BoxGeometry(.0025,.015,.001),31.4,0x13202b).position.y=.009
  const diffuser=part(group,new T.SphereGeometry(1,36,19),0,0x8293a0)
  diffuser.position.copy(p(0,353,13))
  diffuser.scale.set(.0225,.0225,.0136)
  diffuser.quaternion.setFromRotationMatrix(p.matrix)
  return {knob,material,map,diffuser}
}

export function glassware(stage,items,group){
  const lcd=new Map()
  function get(kind){
    if(!lcd.has(kind))lcd.set(kind,glass(...(sizes[kind]||[576,738])))
    return lcd.get(kind)
  }
  const restore=patchLCDs(stage,items,get)
  plane(group,main,240,-75,9.97,71,16,get('CLOCK').material)
  const readouts=[]
  function numbers(p,x,y,w,h,write){
    const {ctx,map,material}=glass(w*6,h*6)
    plane(group,p,x,y,(p===glare?(y===18?4.8:6.03):6.72),w,h,material)
    readouts.push({material,map,update(s){
      ctx.fillStyle='#101931';ctx.fillRect(0,0,w*6,h*6)
      if(s.power)digits(ctx,w*3,h*3,write(s),h*4.05)
      map.needsUpdate=true
    }})
  }
  const pad=(n,l)=>String(Math.abs(n)).padStart(l,'0')
  numbers(glare,-144,15.8,38,16,s=>pad(s.spd,3))
  numbers(glare,-68,15.8,40,16,s=>pad(s.hdg,3))
  numbers(glare,65,15.8,50,16,s=>pad(s.alt,5))
  numbers(glare,140,15.8,50,16,s=>(s.vs<0?'-':'+')+pad(s.vs,4))
  for(const side of [-1,1])numbers(glare,side*367,18,49,17,s=>pad(s.qnh,4))
  numbers(pedestal,0,-304,63,18,()=>'2000')
  const keys=buttons(group),rotary=selector(group)
  let second=-1,ready=false,apuReady=false,waking=false
  function update(s,force=false){
    const wake=s.power&&s.boot<1,sec=Math.floor(s.time)
    const refreshing=force||wake||waking||ready!==s.power||apuReady!==s.apu.available
    if(refreshing){
      for(const r of readouts)r.update(s)
      rotary.diffuser.material.emissive.set(s.power&&s.dome?0xffdda3:0x000000)
      rotary.diffuser.material.emissiveIntensity=5
      keys.update(s)
    }
    for(const [kind,d] of lcd){
      if(!refreshing&&(!s.power||sec===second&&kind!=='EWD'&&kind!=='SD'))continue
      renderDisplay(d.ctx,kind,s)
      d.map.needsUpdate=true
      d.material.color.setScalar(s.power?1.12*s.brightness:.27)
    }
    apuReady=s.apu.available
    waking=wake
    ready=s.power
    second=sec
  }
  return {update,keys:keys.move,knob:rotary.knob,count:lcd.size,dispose(){
    restore()
    for(const d of [...lcd.values(),...readouts,keys,rotary])d.map.dispose()
    for(const d of lcd.values())d.material.dispose()
    group.traverse(o=>{if(o.isMesh){o.geometry.dispose();o.material.dispose()}})
  }}
}
