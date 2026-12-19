import * as T from 'three'
import atlas from '../../../assets/cockpit/avionics.json'
import {fittings} from './selector.js'
import {cover,retainedFaces} from './cover.js'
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
function glass(w,h,stage,kind){
  const el=document.createElement('canvas')
  el.width=w;el.height=h
  const map=new T.CanvasTexture(el)
  map.colorSpace=T.SRGBColorSpace
  map.anisotropy=4
  const material=cover(stage,map,kind)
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
function digits(ctx,x,y,str,h,lit){
  const cell=.859*h
  ctx.fillStyle=lit?'#ffbf68':'#232122'
  ctx.shadowColor=lit?'#ff8b3180':'transparent'
  ctx.shadowBlur=lit?4:0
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
  ctx.shadowBlur=0
  ctx.shadowColor='transparent'
}

const annunciators=controls.filter(c=>c.led||c.id.startsWith('sd:'))
function buttons(stage,group){
  const w=104,h=88,cols=8,rows=Math.ceil(annunciators.length/cols)
  const {ctx,map,material}=glass(w*cols,h*rows,stage,'keys')
  const position=[],uv=[],index=[]
  for(const [i,c] of annunciators.entries()){
    const x=i%cols,y=Math.floor(i/cols)
    const key=c.id.startsWith('sd:')
    for(const [u,v] of [[0,0],[1,0],[1,1],[0,1]]){
      const a=c.p(c.x+(u-.5)*(c.strip?14.1:key?18:c.p===glare?17:18.7),
        c.y+(c.strip?3.2:key?5.8:0)+(v-.5)*(c.strip||key?1.8:c.height-1.6),6.12)
      position.push(...a.toArray())
      uv.push((x+(u?.976:.024))/cols,1-(y+(v?.024:.976))/rows)
    }
    for(const k of [0,1,2,0,2,3])index.push(i*4+k)
  }
  const geo=new T.BufferGeometry()
  geo.setAttribute('position',new T.Float32BufferAttribute(position,3))
  geo.setAttribute('uv',new T.Float32BufferAttribute(uv,2))
  geo.setIndex(index)
  geo.computeVertexNormals()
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
  const lastLight=[]
  function update(s){
    ctx.textAlign='center'
    ctx.textBaseline='middle'
    let redraw=false
    for(const [i,c] of annunciators.entries()){
      const {id}=c,active=controlValue(s,id)
      const label=id==='fd'?'FD':id==='autoThrust'?'A/THR':''
      const available=id==='start'&&s.apu.available||id.startsWith('ext')&&!active
      const state=+active+2*available+4*s.power+8*s.lampTest
      if(lastLight[i]===state)continue
      lastLight[i]=state
      redraw=true
      const selected=c.strip||id.startsWith('sd:')
      const auto=/^(bat|apuBat|gen|apuGen|pack|air|main)/.test(id)
      const lit=available||s.power&&(s.lampTest||(auto?!active:active))
      ctx.save()
      ctx.translate(i%cols*w,Math.floor(i/cols)*h)
      const bg=ctx.createLinearGradient(3,0,17,h)
      bg.addColorStop(0,'#444a54');bg.addColorStop(.16,'#2c323b')
      bg.addColorStop(.45,'#242931');bg.addColorStop(1,'#141921')
      ctx.fillStyle=selected?(lit?'#4cff94':'#161d25'):bg
      ctx.fillRect(0,0,w,h)
      if(!selected){
        const hue=available||label?'#69ffad':auto?'#fdfdff':'#6ad5ff'
        ctx.strokeStyle='#10141a';ctx.lineWidth=2
        ctx.strokeRect(4,4,w-8,h-8)
        ctx.fillStyle='#060b0f';ctx.fillRect(16,12,w-32,11)
        ctx.fillStyle=lit?hue:'#222931'
        ctx.shadowBlur=lit?5:0
        ctx.shadowColor=hue+'95'
        ctx.fillRect(18,13,w-36,8)
        ctx.font=label?'bold 26px Arial':'bold 28px Arial'
        ctx.fillStyle=label?'#e1e9fa':lit?hue:'#39404b'
        if(label)ctx.shadowBlur=0
        const read=available?'AVAIL':label||(auto?'OFF':'ON')
        ctx.fillText(read,w/2,h*.61,w-15)
      }
      ctx.restore()
    }
    if(redraw)map.needsUpdate=true
  }
  return {material,update,map,move}
}

function domeLight(group){
  const diffuser=new T.Mesh(new T.SphereGeometry(1,36,19),new T.MeshStandardMaterial({color:0x8293a0,roughness:.43}))
  diffuser.position.copy(overhead(0,353,13))
  diffuser.scale.set(.0225,.0225,.0136)
  diffuser.quaternion.setFromRotationMatrix(overhead.matrix)
  group.add(diffuser)
  return diffuser
}

export function glassware(stage,items,group){
  const lcd=new Map(),pending=new Set(),faces=retainedFaces(stage)
  function get(kind){
    if(!lcd.has(kind)){
      const d=glass(...(sizes[kind]||[576,738]),stage,kind)
      faces.watch(d.material,()=>{
        if(!d.request)return
        renderDisplay(d.ctx,kind,d.request)
        d.map.needsUpdate=true
        d.request=null
      })
      lcd.set(kind,d)
    }
    return lcd.get(kind)
  }
  const restore=patchLCDs(stage,items,get)
  plane(group,main,240,-75,9.97,71,16,get('CLOCK').material)
  const readouts=[]
  function numbers(p,x,y,w,h,write){
    const {ctx,map,material}=glass(w*6,h*6,stage,'digits')
    plane(group,p,x,y,(p===glare?(y===18?4.8:6.03):6.72),w,h,material)
    let last
    readouts.push({material,map,update(s){
      const v=write(s),str=!s.power?'':s.lampTest?'8'.repeat(v.length):v
      material.uniforms.power.value=s.power?(p===glare?s.glare:s.consoleLevel):.42
      if(str===last)return
      last=str
      ctx.fillStyle='#0a101d';ctx.fillRect(0,0,w*6,h*6)
      digits(ctx,w*3,h*3,'8'.repeat(v.length),h*4.05,false)
      if(str)digits(ctx,w*3,h*3,str,h*4.05,true)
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
  const keys=buttons(stage,group),rotary=fittings(stage,items),diffuser=domeLight(group)
  let second=-1,ready=false,apuReady=false,waking=false,remaining=-1
  function update(s,force=false){
    const wake=s.power&&s.boot<1,sec=Math.floor(s.time)
    const fixtures=force||ready!==s.power||apuReady!==s.apu.available
    const refreshing=fixtures||wake||waking
    if(fixtures){
      for(const r of readouts)r.update(s)
      diffuser.material.emissive.set(s.power&&(s.dome||s.storm)?0xffdda3:0x000000)
      diffuser.material.emissiveIntensity=s.storm?8:5*s.domeLevel
      keys.update(s)
    }
    const fuel=Math.round(s.fuel/10)
    pending.clear()
    for(const [kind,d] of lcd){
      if(d.request)pending.add(d.material)
      if(!refreshing){
        if(!s.power)continue
        if(kind==='CLOCK'){if(second===sec)continue}
        else if(kind==='EFB'){if(second===sec&&fuel===remaining)continue}
        else if(kind==='INIT'||kind==='FPLN'){if(fuel===remaining)continue}
        else if(kind!=='EWD'&&kind!=='SD'&&kind!=='BRAKE')continue
      }
      d.request=s
      pending.add(d.material)
      const level=kind==='RMP'?s.consoleLevel:kind==='EFB'?s.brightness*s.bagLight:s.brightness
      if(kind==='EFB')d.material.uniforms.contrast.value=s.contrast
      d.material.uniforms.power.value=s.power?1.12*level:.27
    }
    apuReady=s.apu.available
    waking=wake
    ready=s.power
    second=sec
    remaining=fuel
    return refreshing
  }
  return {update,refresh:()=>faces.present(pending),reset:faces.reset,keys:keys.move,knob:rotary.knob,count:lcd.size,dispose(){
    restore()
    rotary.dispose()
    for(const d of [...lcd.values(),...readouts,keys])d.map.dispose()
    for(const d of lcd.values())d.material.dispose()
    group.traverse(o=>{if(o.isMesh){o.geometry.dispose();o.material.dispose()}})
  }}
}
