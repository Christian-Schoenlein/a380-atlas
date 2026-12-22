import * as T from 'three'
import {overhead,pedestal} from './layout.js'

// Match the flight deck's own catalogue finishes and two-channel occlusion.
// All dimensions below are millimetres. Batch fixed fittings separately from
// the moving handle so turning it changes only the transform.
const slate=89,edge=90,black=91,nickel=93,pale=94,ink=95,rubber=96,steel=101,alloy=102
export function machining(material){
  const pos=[],nrm=[],paint=[],light=[],index=[]
  function point(x,y,z,nx,ny,nz,coating,ao){
    pos.push(x*.001,y*.001,z*.001)
    nrm.push(nx,ny,nz)
    light.push(Math.round(ao*255),Math.round(ao*244))
    return paint.push(coating)-1
  }
  function join(a,b){
    for(let i=0;i<a.length;i++){
      const j=(i+1)%a.length
      index.push(a[i],a[j],b[j],a[i],b[j],b[i])
    }
  }
  function cap(ring){
    for(let i=2;i<ring.length;i++)index.push(ring[0],ring[i-1],ring[i])
  }
  // Continuous trim defined at the same stations as the underlying loft.
  function sweep(rows,finish){
    const along=new T.Vector3(),across=new T.Vector3(),a=new T.Vector3()
    let last
    for(let i=0;i<rows.length;i++){
      const row=rows[i],n=row.length
      const ring=row.map(([x,y,z,ao],j)=>{
        along.fromArray(rows[Math.min(i+1,rows.length-1)][j]).sub(a.fromArray(rows[Math.max(i-1,0)][j]))
        across.fromArray(row[(j+1)%n]).sub(a.fromArray(row[(j+n-1)%n]))
        across.cross(along).normalize()
        return point(x,y,z,across.x,across.y,across.z,finish,ao)
      })
      if(last)join(last,ring)
      else cap(ring.slice().reverse())
      last=ring
    }
    cap(last)
  }
  function block(x,y,z,w,h,depth,r,bevel,finish,ao=1,a=0){
    // A continuous quarter-round lip, including the painted top edge.
    const C=Math.cos(a),S=Math.sin(a)
    let last
    for(const theta of [-1,0,.39,.79,1.18,Math.PI/2]){
      const c=Math.cos(Math.max(theta,0)),s=Math.sin(Math.max(theta,0))
      const face=theta===-1?z:z+depth-bevel+bevel*s
      const ring=[]
      for(let j=0;j<4;j++)for(let i=0;i<=5;i++){
        const angle=(j+i*.2)*Math.PI*.5
        const u=(j===0||j===3?1:-1)*(w/2-r)+(r-bevel*(1-c))*Math.cos(angle)
        const v=(j<2?1:-1)*(h/2-r)+(r-bevel*(1-c))*Math.sin(angle)
        ring.push(point(x+C*u-S*v,y+S*u+C*v,face,
          c*Math.cos(a+angle),c*Math.sin(a+angle),s,finish,ao*(theta<0?.48:1)))
      }
      if(last)join(last,ring)
      last=ring
    }
    cap(last)
  }
  function turn(x,y,profile,finish,count=48,flute=0){
    let last
    for(let i=0;i<profile.length;i++){
      const [radius,z,ao=1]=profile[i]
      const [r0,z0]=profile[Math.max(0,i-1)], [r1,z1]=profile[Math.min(i+1,profile.length-1)]
      const tilt=i===profile.length-1?Math.PI/2:Math.atan2(r0-r1,z1-z0)
      const ring=[]
      for(let j=0;j<count;j++){
        const a=2*Math.PI*j/count,g=a*count/4
        const r=radius-flute*(1-Math.cos(g))*.5
        const b=a+Math.atan(flute*count*Math.sin(g)/(8*radius))
        ring.push(point(x+r*Math.cos(a),y+r*Math.sin(a),z,
          Math.cos(tilt)*Math.cos(b),Math.cos(tilt)*Math.sin(b),Math.sin(tilt),finish,ao))
      }
      if(last)join(last,ring)
      last=ring
    }
    cap(last)
  }
  function mesh(){
    const geo=new T.BufferGeometry()
    geo.setIndex(index)
    geo.setAttribute('position',new T.Float32BufferAttribute(pos,3))
    geo.setAttribute('normal',new T.Float32BufferAttribute(nrm,3))
    geo.setAttribute('finish',new T.Uint16BufferAttribute(paint,1))
    geo.setAttribute('access',new T.Uint8BufferAttribute(light,2,true))
    return new T.Mesh(geo,material)
  }
  return {block,turn,sweep,mesh}
}

export const selectorFace={x:128,y:345,w:112,h:96,offset:8,z:2.24}
export function labelSelector(c){
  const {w,h,offset}=selectorFace
  c.translate(w*.5,h*.5+offset)
  c.textAlign='center'
  c.textBaseline='middle'
  c.fillStyle=c.strokeStyle='#fff4df'
  c.lineWidth=.42
  c.beginPath()
  c.roundRect(-55,-55,110,94,2)
  c.stroke()
  function label(x,y,word,size){
    c.font='bold '+size+'px Arial'
    c.fillText(word,x,y)
  }
  label(0,-45.5,'ENG START',5.55)
  label(0,-32,'NORM',4.4)
  label(-38.3,-20.4,'CRANK',4.2)
  label(37.8,-23.3,'IGN',4.2)
  label(37.8,-17.5,'START',4.2)
  for(const a of [-1,0,1]){
    c.save()
    c.rotate(a)
    c.fillRect(-.72,-27.5,1.44,6.8)
    c.restore()
  }
}

function face(){
  const el=document.createElement('canvas'),s=8
  const {w,h,offset,z}=selectorFace
  el.width=w*s;el.height=h*s
  const c=el.getContext('2d')
  c.scale(s,s)
  labelSelector(c)
  const map=new T.CanvasTexture(el)
  map.colorSpace=T.SRGBColorSpace
  map.anisotropy=4
  const material=new T.MeshBasicMaterial({map,transparent:true,depthWrite:false,toneMapped:false})
  const m=new T.Mesh(new T.PlaneGeometry(w*.001,h*.001),material)
  m.position.y=offset*.001
  m.position.z=z*.001
  return m
}

export function selector(material){
  const group=new T.Group(),pivot=new T.Group()
  group.name='Start selector and ECAM legends'
  pivot.position.copy(overhead(selectorFace.x,selectorFace.y,0))
  pivot.quaternion.setFromRotationMatrix(overhead.matrix)
  group.add(pivot)
  const plate=machining(material)
  const grip=machining(material)
  plate.block(0,8,.01,118,102.5,.87,3.8,.4,rubber,.52)
  plate.block(0,8,.72,116.8,101.4,1.39,3.2,.91,slate,.97)
  for(const x of [-50.7,50.7])for(const y of [-35,51]){
    plate.turn(x,y,[[3.48,2.1,.3],[3.48,2.35,.61],[3.26,2.66,.83],[2.98,2.67]],black,24)
    plate.turn(x,y,[[2.71,2.6,.59],[2.69,2.98],[2.36,3.23],[1.84,3.33]],alloy,24)
    plate.block(x,y,3.27,4.32,.68,.17,.23,.05,black,.55,(x*.53+y*1.73)%Math.PI)
  }
  plate.turn(0,0,[[23,2.1,.27],[23,3.2,.58],[22.4,4,.78],[19,4,.65]],black)
  plate.turn(0,0,[[21.8,4,.72],[21.5,5],[21,5.6],[19,5.6,.54]],steel,80)
  plate.turn(0,0,[[19.9,5.55,.47],[19.9,6.1,.56],[19.45,7,.64],[18,7.2,.62]],nickel,80)
  plate.turn(0,0,[[18.8,7.18,.49],[18.8,8.17,.54],[18.4,8.5,.71],[16,8.5,.64]],edge,80)
  grip.turn(0,0,[[16.64,7.51,.46],[17.04,8.3,.57],[16.92,9.3,.78],[16.32,21],
    [15.52,22.26],[14.5,22.65],[13.2,22.66]],pale,112,1.02)
  grip.turn(0,0,[[13.26,22.53,.85],[13,22.98,.93],[12.68,23.12]],pale,64)
  grip.block(0,0,20.85,10.43,36.4,9.53,2.18,1.41,pale)
  grip.block(0,8.83,30.28,2.42,15.46,.3,.43,.13,black)
  const knob=grip.mesh(),fixed=plate.mesh()
  pivot.add(knob,fixed)

  const keys=machining(material)
  for(const x of [-15.5,15.5]){
    keys.block(x-2.23,-87.04,5.44,3.92,1.16,.22,.21,.08,ink,1,-.77)
    keys.block(x+1.23,-85.87,5.45,7.23,1.16,.22,.21,.08,ink,1,.86)
  }
  const checks=keys.mesh()
  checks.position.copy(pedestal())
  checks.quaternion.setFromRotationMatrix(pedestal.matrix)
  group.add(checks)
  return {group,pivot,knob,fixed,checks}
}

export function domeLight(group){
  const diffuser=new T.Mesh(new T.SphereGeometry(1,36,19),new T.MeshStandardMaterial({color:0x8293a0,roughness:.43}))
  diffuser.position.copy(overhead(0,353,13))
  diffuser.scale.set(.0225,.0225,.0136)
  diffuser.quaternion.setFromRotationMatrix(overhead.matrix)
  group.add(diffuser)
  return diffuser
}

export function fittings(stage,items){
  const stock=stage.model.children.find(m=>!m.geometry.attributes.uv&&items[m.userData.ids[0]].name.includes('FD · OVHD • INT LT'))
  const {group,pivot,knob,fixed,checks}=selector(stock.material)
  const legends=face()
  pivot.add(legends)
  stage.scene.add(group)
  return {knob,dispose(){
    group.removeFromParent()
    for(const piece of [fixed,knob,checks,legends])piece.geometry.dispose()
    legends.material.map.dispose()
    legends.material.dispose()
  }}
}
