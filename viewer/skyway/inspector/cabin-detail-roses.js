import {Quaternion,Vector3 as V} from 'three'
import {fitDetail} from './cabin-detail-mesh.js'

// All measurements are millimetres from the foot of the original vase.
// The upright and turned-down suites move the local origin, but the
// stem always emerges through the same silver collar in aircraft space.
const leaf=235,red=236,ruby=237
const {cos,sin,PI}=Math,tau=2*PI
const clamp=x=>Math.min(1,Math.max(0,x))
const cache=new Map()

function arrangement(bouquet,high){
  const position=[],normal=[],finish=[],access=[],index=[]
  const a=new V(),b=new V(),n=new V()
  // Normals follow the curved surface on both sides of each petal.
  // Keep the serrated edges open. Only a stem wraps around its seam.
  function patch(w,h,sample,closed=false){
    const base=finish.length,stride=closed?w:w+1,rows=[]
    for(let i=0;i<=h;i++){
      const row=[]
      for(let j=0;j<stride;j++){
        const [p,material,light]=sample(j/w,i/h)
        row.push(p)
        position.push(p.x*.001,p.y*.001,p.z*.001)
        finish.push(material)
        access.push(Math.round(255*clamp(light)),Math.round(206*clamp(light)))
        if(i&&j<w){
          const k=base+i*stride+j,l=base+i*stride+(j+1)%stride
          index.push(k-stride,l-stride,l,k-stride,l,k)
        }
      }
      rows.push(row)
    }
    for(let i=0;i<=h;i++)for(let j=0;j<stride;j++){
      const x=j?j-1:closed?w-1:0,y=j<stride-1?j+1:closed?0:j
      a.subVectors(rows[i][y],rows[i][x])
      b.subVectors(rows[Math.min(i+1,h)][j],rows[Math.max(i-1,0)][j])
      n.crossVectors(a,b).normalize()
      normal.push(Math.round(127*n.x),Math.round(127*n.y),Math.round(127*n.z))
    }
  }

  function bloom(base,direction,scale,phase){
    const tilt=new Quaternion().setFromUnitVectors(new V(0,0,1),direction.normalize())
    const polar=(r,angle,z)=>new V(r*cos(angle),r*sin(angle),z)
      .multiplyScalar(scale).applyQuaternion(tilt).add(base)
    // Spiral phyllotaxis. Narrow, interlocking central petals give way
    // to wider outer cups whose lips roll back past the rim.
    const count=high?23:11
    for(let i=0;i<count;i++){
      const f=i/(count-1),angle=phase+i*2.39996323
      const curl=.92+.13*sin(angle*1.7)
      patch(high?16:6,high?10:4,(u,t)=>{
        const s=u*2-1,edge=s*s
        const flare=t**4,lip=t**7
        const bearing=angle+s*(1.72-.65*f)*(.62+.43*sin(1.64*t))+.21*t+.22*(1-f)*s*t
        const rank=f+.045*s+.026*sin(angle)
        const cup=(.85+5.33*f+(1.42+15.13*rank)*sin(t*(2.49-.55*f)))
        const r=cup*(1-.13*edge)+(.38+8.64*f*f)*curl*lip*(.16+.84*(1-edge)**1.4)+
          .54*sin(4.67*s+angle)*flare+.48*f*sin(angle+.47*t)
        const height=40.8+2.75*sin(4.83*f)-3.18*f+1.86*sin(2.37*angle)-edge*(4.75+11.4*f)
        const ripple=1.23*sin(4.8*s+angle)+.58*sin(9.4*s-.77*angle)-.7*(1.-Math.abs(s))**6
        const z=height*t*(1.06-.06*t)-(2.1+4.3*f*f)*curl*lip*(1-edge)+ripple*flare
        const light=.13+.33*f+(.28+.09*f)*t**1.4+.12*lip-.1*edge
        return [polar(r,bearing,z),i%6===3?ruby:red,light]
      })
    }
    // A fluted calyx closes the underside of the bloom.
    patch(high?40:10,high?6:3,(u,t)=>{
      const phi=u*tau,tip=(.5+.5*cos(phi*5))**3*t*t
      return [polar(1.34+5.6*t*t+6.6*tip,phi,-8+9*t+11*tip),leaf,.62-.26*t]
    },true)
    if(high)for(let k=0;k<5;k++)patch(5,6,(u,t)=>{
      const phi=phase+k*tau/5+(2*u-1)*(.03+.32*sin(PI*t))
      return [polar(2.9+18*t**1.2,phi,-7+21*t-5*t**5),leaf,.36+.17*t]
    })
  }

  function branch(origin,head,direction,scale,phase,angles){
    const point=t=>origin.clone().lerp(head,t).add(new V(-4*sin(t*PI),0,0))
    patch(high?12:6,high?10:3,(u,t)=>{
      const r=2.3-.47*t,phi=u*tau
      return [point(t).add(new V(r*cos(phi),r*sin(phi),0)),leaf,.74-.19*t]
    },true)
    angles.forEach((angle,j)=>{
      const root=point(.20+j*(bouquet?.141:.119))
      const length=(bouquet?59:48)+4.8*sin(phase+j*4)
      // Each blade folds along a central rib and twists towards the tip.
      patch(high?10:4,high?22:5,(u,t)=>{
        const s=2*u-1,vein=sin(t*PI)
        const breadth=(.22+11.7*vein**.86)*(1-.046*cos(22*PI*t))
        const lateral=Math.abs(s)
        const rib=(.51+.49*cos((4.87*t-.49*lateral)*tau))**3
        const x=length*t,y=s*breadth,z=(16+11*cos(angle))*t+5.35*vein+
          (2.4*lateral+7.3*s*(t-.5)+.78*rib+.74*(s===0))*vein
        const p=root.clone().add(new V(x*cos(angle)-y*sin(angle),x*sin(angle)+y*cos(angle),z))
        return [p,leaf,.32+.33*t+.31*(s===0)+.16*rib+.09*s]
      })
    })
    bloom(head,direction,scale,phase)
  }
  if(bouquet){
    branch(new V(-4,0,155),new V(-51,4,335),new V(-.18,-.34,1),1.25,1.58,[-2.9,-1.47,-2.36])
    branch(new V(4,1,155),new V(33,11,358),new V(.32,-.24,1),1.16,.45,[-.27,-1.02,-.58])
    branch(new V(0,-5,155),new V(4,-27,302),new V(-.07,-.32,1),1.07,2.1,[-.6,-2.2,-1.28])
  }else{
    branch(new V(0,0,57),new V(-4,0,148),new V(.22,.03,1),1,.77,[.11,3.54,5.27,1.21])
  }
  return {
    position:new Float32Array(position),normal:new Int8Array(normal),
    finish:new Uint16Array(finish),access:new Uint8Array(access),index:new Uint16Array(index)
  }
}

export function roses(g,d,station){
  if(d.alpha||d.uv)return
  const bouquet=station==='bouquet'
  const {index,finish}=d
  // Keep contiguous runs of the original index. A bed can have 347,000
  // indices and a view packet may have no flower in it at all.
  const ranges=[]
  let start=0,kept=0
  for(let i=0;i<index.length;i+=3){
    const k=finish[index[i]]
    if(bouquet?k===leaf||k===red||k===ruby:k===147||k===155){
      if(start<i){ranges.push([start,i]);kept+=i-start}
      start=i+3
    }
  }
  if(!start)return
  if(start<index.length){ranges.push([start,index.length]);kept+=index.length-start}
  const high=g.userData.prism>=64
  const key=2*Number(bouquet)+Number(high)
  if(!cache.has(key))cache.set(key,arrangement(bouquet,high))
  const shape=cache.get(key)
  const bed=station.startsWith('Bed')
  const side=/[AG]$/.test(station)?-1:1
  const offset=bouquet?[-.39,-.146,.885]:[
    bed?(station.at(-2)==='1'?.241:.188):-1.151,side*(bed?.478:.411),.714]
  fitDetail(g,d,shape,offset,ranges,kept)
}

// Light falls off faster in the folds of a petal than at the rolled
// edge. Encode openness per vertex in the existing visibility stream.
// Use the original finish table, with a much softer cuticle on the petals.
export const roseTone=`
  if(p>=${leaf}&&p<=${ruby}){
    float open=smoothstep(.12,1.,access.r);
    vPigment.rgb*=p==${leaf}
      ?mix(vec3(.12,.28,.15),vec3(.85,.96,.62),open)
      :mix(vec3(.09,.04,.16),vec3(1.32,.81,.97),open);
    vFinish.x=.63;
    if(p!=${leaf})vLobes.w=.008+.006*open;
  }
`
