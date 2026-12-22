import * as T from 'three'
import atlas from '../../../assets/cockpit/avionics.json'
import {glare,main,overhead,readoutFaces} from '../cockpit/layout.js'
import {selectorFace,labelSelector} from '../cockpit/selector.js'
import {digits,utc} from '../cockpit/avionics-paint.js'
import {course} from '../cockpit/avionics-flight.js'
import {initialState} from '../cockpit/systems.js'
import {renderDisplay} from '../cockpit/displays.js'

// A short, steady cruise insert. Freeze the same simulated flight on all
// twelve faces so a seek, pause or pipeline warm-up can never change a tape.
function cruise(){
  const s=initialState()
  s.time=3300
  // Place the eye of both maps on the same leg as the flight plan.
  // The illustrative clock is 06:37:16, between NELSA and NORKU.
  const seconds=t=>t.split(':').reduce((total,part)=>60*total+Number(part),0)
  const now=seconds(utc(s)),at=leg=>seconds(leg[3]+':00')
  const from=course.findIndex(leg=>at(leg)>now)-1
  const [x,y]=course[from],next=course[from+1]
  const fraction=(now-at(course[from]))/(at(next)-at(course[from]))
  const east=x+fraction*(next[0]-x),along=y+fraction*(next[1]-y)
  const legs=course.slice(from+1).map(([a,b,...rest])=>[a-east,b-along,...rest])
  Object.assign(s,{
    power:true,boot:1,autoThrust:true,park:false,nav:true,beacon:true,strobe:true,
    alt:33000,spd:300,fuel:99400,page:'ENG',bagPage:0,qnh:1013,
    range:160,layers:{WX:true,WPT:true},
    cruise:{from,along,legs:[[0,0],...legs],blockFuel:s.fuel}
  })
  for(const [i,e] of s.engines.entries()){
    const n=[.1,-.2,.3,0][i]
    Object.assign(e,{master:true,phase:'run',n1:84+n,n2:89+n,n3:93+n,egt:684+n*10,ff:2380+n*40,oil:108+n*10})
  }
  return s
}

export async function flightDeck(signal){
  const s=cruise()
  const canvas=await sheet(s,signal)
  const strip=readouts(s)
  const map=new T.CanvasTexture(canvas)
  map.flipY=false
  map.anisotropy=4
  return {
    map,
    mount(group){
      for(const mesh of group.children)if(mesh.material.uniforms.ink.value<0)gear(mesh)
      group.add(strip)
    },
    dispose(){
      strip.geometry.dispose()
      strip.material.map.dispose()
      strip.material.dispose()
      map.dispose()
    }
  }
}

async function sheet(s,signal){
  // Keep the baked UVs and draw calls. Each LCD uses its own inset within
  // a single mipmapped sheet. Blender's atlas measures v from the bottom.
  const canvas=document.createElement('canvas')
  canvas.width=4*384
  canvas.height=3*492
  const ctx=canvas.getContext('2d',{alpha:false})
  for(const [face,[u0,v0,u1,v1]] of Object.entries(atlas)){
    // Let the moving exterior render between font setup, radar and
    // synoptics while the second cockpit texture is downloading.
    if(face==='ND'||face==='OANS'){
      await new Promise(resolve=>requestAnimationFrame(resolve))
      signal?.throwIfAborted()
    }
    const tile=[u0*canvas.width,(1-v1)*canvas.height,(u1-u0)*canvas.width,(v1-v0)*canvas.height]
    if(face==='OANS'){
      // Replace the parked aircraft's airport diagram with a track-up rose.
      renderDisplay(ctx,'ND',{...s,ndMode:2,layers:{WPT:true},range:320},tile)
    }else renderDisplay(ctx,face,s,tile)
  }
  return canvas
}

// The packed model combines hardware into a single draw. Move the three
// components of the lever up its existing slot and extinguish the five
// down-lock triangles and RTO lamp. Work in main-panel millimetres.
function gear(mesh){
  const {lo,range}=mesh.material.uniforms
  const {position,grain}=mesh.geometry.attributes
  const origin=lo.value,span=range.value
  const point=new T.Vector3(),local=main.matrix.clone().invert()
  const offset=main.v.clone().multiplyScalar(.060).divide(span)
  const data=grain.data.array
  for(let i=0;i<grain.count;i++){
    const id=data[i*grain.data.stride+grain.offset+3]
    if(id!==96&&id!==101&&id!==93&&id!==99)continue
    point.fromBufferAttribute(position,i).multiply(span).add(origin).applyMatrix4(local).multiplyScalar(1000)
    const {x,y,z}=point
    if(id===99){
      if(x>110&&x<220&&y>10&&y<116&&z<10)grain.setXYZ(i,.12,.17,.19)
    }else if(Math.abs(x-146)<10&&y>-136&&y<-95&&z>5&&z<69){
      position.setX(i,position.getX(i)+offset.x)
      position.setZ(i,position.getZ(i)+offset.z)
    }
  }
}

// Match the interactive FCU's recessed glass planes and segment pitch.
// Batch the small faces and annunciators into one strip and one draw.
function readouts(s){
  const canvas=document.createElement('canvas')
  canvas.width=512;canvas.height=8*96
  const ctx=canvas.getContext('2d')
  const xyz=[],uv=[],index=[]
  function face([p,x,y,z,w,h],top,left=0,width=w*6,height=96){
    const base=xyz.length/3
    for(const [a,b] of [[0,0],[1,0],[1,1],[0,1]]){
      xyz.push(...p(x+w*(a-.5),y+h*(b-.5),z).toArray())
      uv.push((left+a*width)/canvas.width,(top+(1-b)*height)/canvas.height)
    }
    for(const k of [0,1,2,0,2,3])index.push(base+k)
  }
  // Managed guidance and standard pressure at cruise. The transponder
  // fits beside the annunciators on the last row of the existing sheet.
  const values=['---','---',String(s.alt),'-----','Std','Std','2000']
  ctx.fillStyle='#0a101d'
  ctx.fillRect(0,0,canvas.width,canvas.height)
  readoutFaces.forEach((plane,row)=>{
    const str=values[row],top=row===6?7*96:row*96,left=row===6?112:0
    face(plane,top,left)
    const x=left+plane[4]*3,y=top+48
    digits(ctx,x,y,'8'.repeat(str.length),65,false)
    digits(ctx,x,y,str,65,true)
  })
  face([main,240,-75,9.97,71,16],6*96)
  renderDisplay(ctx,'CLOCK',s,[0,6*96,71*6,96])
  ctx.fillStyle='#5aff9d'
  ctx.fillRect(0,7*96,96,96)
  for(const [x,y] of [[-12,-14],[0,14],[0,-41]])face([glare,x,y+5,6.12,13,2],7*96)
  // Use the unoccupied space to the right of the FCU digits. The plate
  // and grip are part of the overhead geometry, only the ink goes here.
  const {x,y,z,offset,w,h}=selectorFace
  const scale=1.75
  ctx.save()
  ctx.translate(310,16)
  ctx.scale(scale,scale)
  ctx.clearRect(-2,-2,w+4,h+4)
  labelSelector(ctx)
  ctx.restore()
  face([overhead,x,y+offset,z,w,h],16,310,scale*w,scale*h)
  const g=new T.BufferGeometry()
  g.setAttribute('position',new T.Float32BufferAttribute(xyz,3))
  g.setAttribute('uv',new T.Float32BufferAttribute(uv,2))
  g.setIndex(index)
  const map=new T.CanvasTexture(canvas)
  map.flipY=false
  map.colorSpace=T.SRGBColorSpace
  map.anisotropy=4
  const mat=new T.MeshBasicMaterial({map,alphaTest:.16,toneMapped:false})
  return new T.Mesh(g,mat)
}
