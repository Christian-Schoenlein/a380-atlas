import {MathUtils,Vector3,Quaternion,Euler} from 'three'

const {smootherstep:ease}=MathUtils
const {sin,PI}=Math
const r=PI/180
const pivot=new Vector3(),rotation=new Quaternion(),angles=new Euler(),offset=new Vector3()
const fuselageAxis=new Vector3(1,0,0)
// All positions are in the same aircraft frame, in metres. The wing
// joint carries the pylon, engine and cowl through its rotation as well
// as its translation. Fan spin is local to the rotor mesh underneath.
const centres={
  skin:[35,0,2.4],trim:[31,0,3],body:[31,0,3],keel:[29,0,4],
  wing:[30,3,4],cap:[35,20,6],tail:[63,1.3,8.5],fin:[61,0,10],
  flight:[4,0,7],pilot:[5,0,7],stairs:[9,0,7],spiral:[56,0,7],
  rad:[.6,0,5],av:[4,0,4],exh:[68,0,8],power:[63,0,7],bulk:[57,0,7],
  main:[31,0,6],upper:[31,0,9],Uroof:[31,0,10],Mroof:[31,0,7],
  Uduct:[31,0,10],Mduct:[31,0,7.5],aerial:[31,0,11],
  hold:[30,0,4],crew:[20,0,4],cool:[27,0,3],water:[42,0,4],box:[28,0,4],
  CCroof:[20,0,5],LDroof:[30,0,5],LDpanels:[30,0,4],
  nose:[4,0,2],wb:[33,5.6,3],wt:[33,5.6,1],bb:[37,2.7,3],bt:[37,2.7,1]
}
const layers={skin:0,trim:1,body:2}
const floors={Uduct:0,Uroof:1,upper:2,Mduct:3,Mroof:4,main:5,
  LDroof:6,hold:7,CCroof:8,crew:9,LDpanels:10,box:11}
const branches={wing:0,cap:1,pylon:1,engine:2,cowl:3}

// Store only rigid transforms. Seek, replay, and swapping two takes in the
// comparison use the same path as an uninterrupted pass in the tour.
export function joint(code,type){
  const n=Number(code.at(-1))||0
  const side=n?n<3?-1:1:code.endsWith('L')?-1:code.endsWith('R')?1:0
  const inner=n===2||n===3
  const [x,y,z]=n?[inner?26:34,inner?14.7:25.8,inner?3.3:5.3]:centres[type]
  return {type,n,side,inner,x,y:side*y,z,branch:branches[type],layer:layers[type],floor:floors[type]}
}

// A single spring-like release. Both end derivatives vanish (including
// acceleration), and there is no integration history to lose during a seek.
function kick(t,start,length,amount=70){
  if(t<=start)return 0
  if(t>=start+length)return 1
  const u=(t-start)/length
  return 1-(1-u)**5*(1+u*(5+u*(15-amount*u)))
}
const arch=(t,start,peak,finish)=>ease(t,start,peak)*(1-ease(t,peak,finish))

function place(obj,delta,motion,t,take){
  const {joint:j,socket,parent}=motion
  const {type:k,n,side:s,inner,x,y,z,branch:b,layer:l,floor:f}=j
  const wing=k==='wing',tail=k==='tail',fin=k==='fin',engine=k==='engine'
  const gear=k==='nose'||k==='wb'||k==='wt'||k==='bb'||k==='bt'
  const roof=f!==undefined&&f<=5
  const outside=l!==undefined
  const fore=x<12
  const wait=b!==undefined?b*.104+(inner?.068:0):outside?.097*l:
    f!==undefined?.31+f*.039:k==='keel'?.12:gear?.17:.08
  let d=0,dx=0,dy=0,dz=0,rx=0,ry=0,rz=0
  switch(take){
    case 1:{ // Burst. A sharp outward kick gives way to a long coast.
      const a=6.88+wait*.51
      d=.77*kick(t,a,.88,83)+.23*ease(t,a,9.24)
      const thrust=arch(t,a,a+.43,9.03)
      if(wing){dz=3*thrust;rx=s*4*thrust}
      if(outside){dz=-3*thrust;rz=-s*(7-2*l)*thrust}
      if(fin||tail){dz=(fin?5:-5)*thrust;ry=-12*thrust}
      if(engine){dz=-7*thrust;dx=-4*thrust}
      if(gear){dx=-4*thrust;dz=3*thrust}
      if(roof)dz=2*thrust
      break
    }
    case 2:{ // Zipper. The sections peel from the front seam and trail aft.
      const a=outside?6.62+.185*l:fore?6.76+.04*x:gear?7.63:
        6.07+.03*x+(roof?.79+.083*f:b!==undefined?wait:0)
      const peel=arch(t,a,a+.45,a+1.165)
      d=kick(t,a,1.12,66)
      if(outside){
        const lift=arch(t,6.12+l*.1,6.84+l*.1,7.63+l*.1)
        rz=-s*(16-l*4)*lift;ry=-2*lift
        dy=s*(6-l*2)*lift
      }
      if(roof){ry=10*peel;dz=4*peel}
      if(wing){rz=-s*15*peel;rx=s*1.5*peel}
      if(fore){dz=(k==='rad'?-4:k==='av'?-7:7)*peel;ry=19*peel}
      if(fin||tail){dz=(fin?4:-6)*peel;ry=15*peel}
      break
    }
    case 3:{ // Butterfly. An upward fold, then a quick pull away at the root.
      const fold=arch(t,6.08,6.91,7.83)
      const a=wing?7.12:b!==undefined?7.46+.19*b+(inner?.09:0):
        fin||tail?6.47:outside?7.2+.22*l:roof?7.78+.1*f:7.2+wait
      d=kick(t,a,1.01,62)
      if(wing){
        rx=s*43*fold;rz=s*14*fold
        dz=1.5*fold;dy=s*3*fold
      }
      if(tail){rx=s*35*fold;dz=6*fold}
      if(fin)ry=-23*fold
      if(outside){rx=-s*(27-6*l)*arch(t,a,a+.45,a+1)}
      if(engine)dz=-4*arch(t,a,a+.4,a+1)
      break
    }
    case 4:{ // Engine drop. Wing stations stay fixed during the first dive.
      const a=engine?6.04+(inner?.23:0):k==='cowl'?7.52+(inner?.19:0):
        k==='pylon'?6.65:wing?7.23:k==='cap'?7.64:gear?7.55:k==='keel'?6.82:
        tail||fin?7.19:outside?7.6+.15*l:7.64+wait
      d=kick(t,a,.97)
      if(engine){
        const plunge=arch(t,a,a+.65,8.35)
        dz=-6.1*plunge;dx=-6*plunge;dy=-s*4*plunge;ry=-16*plunge
      }
      if(wing){const q=arch(t,a,a+.45,8.63);dz=3*q;rx=s*3*q}
      if(gear)dx=7*arch(t,a,a+.43,8.38)
      if(fin||tail)dz=3*arch(t,a,a+.45,8.6)
      break
    }
    case 5:{ // Helix. Twist first around the common fuselage axis.
      const a=6.59+wait+(outside?.37:roof?.59:0)
      d=.55*kick(t,a,1.16,60)+.45*ease(t,a,9.2)
      const twist=arch(t,6.04,6.97,8.76)
      const cork=arch(t,6.73,7.58,9.13)
      rx=28*twist-12*cork
      dx=(fore?-6:x>55?6:0)*cork
      break
    }
    case 6:{ // Crosswind. A lateral wave sweeps through the centreline.
      const a=wing?(s<0?6.51:7.64):b!==undefined?(s<0?6.59:7.7)+.21*b:
        tail||fin?6.48+.38*(1+s):outside?7.28+.28*s+.13*l:
        gear?7.55+.24*s:7.29+wait
      d=kick(t,a,.91,72)
      const gust=arch(t,a,a+.5,a+1.02)
      if(wing||tail){rx=s*6*gust;rz=12*gust;dz=2*gust}
      if(outside){rx=-44*s*gust;dz=-6*gust}
      if(roof){dy=6*gust;rx=18*gust}
      break
    }
    case 7:{ // Open book. Roll the skin halves down like two hard covers.
      const a=wing?6.87:b!==undefined?7.23+wait:
        outside?6.96+.19*l:roof?7.57+.146*f:fin||tail?6.46:7.1+wait
      d=kick(t,a,1.02,61)
      if(outside){
        const page=arch(t,6.48+.18*l,7.48+.18*l,8.61+.17*l)
        rx=-s*106*page;dz=-7*page
        dy=s*(3-l)*page
      }
      if(wing){const q=arch(t,6.18,7.12,7.99);dz=7*q;rx=-s*6*q}
      if(roof){const q=arch(t,a,a+.38,a+1.02);dz=(5-f*.9)*q;ry=4*q}
      if(fin)ry=-26*arch(t,a,a+.42,a+1.2)
      break
    }
    case 8:{ // Three beats. Synchronous stops at two intermediate detents.
      const delay=wait*.21
      d=.22*kick(t,6.31+delay,.65,83)+.34*kick(t,7.04+delay,.68,83)
        +.44*kick(t,7.84+delay,.97,83)
      if(wing||tail||outside){
        const rock=arch(t,6.31,6.62,7.08)-arch(t,7.05,7.41,7.96)+arch(t,7.9,8.3,8.96)
        rx=s*(outside?-9:4)*rock
      }
      break
    }
    case 9:{ // Slingshot. Sweep both spars towards the nose, then cast off.
      const a=wing?6.65:b!==undefined?7.26+wait*1.94:
        outside?7.43+.16*l:fin||tail?6.46:7.49+wait
      d=kick(t,a,1.14,61)
      if(wing){
        const swing=arch(t,6.24,7.14,8.06)
        rz=s*(46*swing-12*arch(t,7.43,8.07,8.87))
        dz=5*swing;dy=2*s*swing;dx=-3*swing
      }
      if(engine){dx=-8*arch(t,a,a+.46,a+1.12)}
      if(tail||fin){const q=arch(t,a,a+.52,7.96);rz=-s*29*q;dz=(fin?-4:7)*q}
      if(outside){rz=14*s*arch(t,a,a+.39,a+1.21)}
      break
    }
    case 10:{ // Zero G. Separate slowly, with independent pitch and roll.
      const phase=.5+.5*sin(.33*x+.79*z+2.6*s+n*1.4)
      const a=5.89+.44*phase+wait*1.35+(fore?.46:outside?.36:0)
      const end=8.91+.43*phase
      const float=arch(t,a,a+.44*(end-a),end)
      d=.42*kick(t,a,1.4,53)+.58*ease(t,a,end)
      if(wing){rx=s*(s>0?13:-12)*float;rz=-s*19*float;dz=3*float}
      if(engine){rx=31*s*float;dz=-9*float;ry=-23*float}
      if(tail||fin){rx=s*33*float;ry=-21*float;dz=5*float}
      if(outside){rx=-s*56*float;ry=(s>0?-12:5)*float;dz=-4*float}
      if(roof){ry=8*float;dz=4*float}
      if(fore){ry=22*float;dz=(z>5?6:-4)*float}
      if(gear){dx=6*float;dy=4*s*float}
      break
    }
  }
  const pos=obj.position
  if(take===5&&!parent){
    // Whole ladders of parts share the screw axis. Apply it AFTER the
    // linear stroke, so each nacelle remains on its own wing's spiral.
    pivot.set(0,0,6)
    pos.addScaledVector(delta,d)
    rotation.setFromAxisAngle(fuselageAxis,rx*r)
    pos.sub(pivot).applyQuaternion(rotation).add(pivot)
    obj.quaternion.premultiply(rotation)
    pos.x+=dx
    return d
  }
  if(take!==5&&(rx||ry||rz)){
    pivot.set(x,y,z)
    rotation.setFromEuler(angles.set(rx*r,ry*r,rz*r,'ZYX'))
    pos.sub(pivot).applyQuaternion(rotation).add(pivot)
    obj.quaternion.premultiply(rotation)
  }
  offset.copy(delta)
  if(parent)offset.sub(socket)
  pos.addScaledVector(offset,d)
  pos.x+=dx;pos.y+=dy;pos.z+=dz
  if(parent)place(obj,socket,parent,t,take)
  return d
}

export function perform({obj,delta,motion},t,take){
  obj.quaternion.identity()
  obj.position.setScalar(0)
  return place(obj,delta,motion,t,take)
}
