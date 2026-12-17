import coastline from './coast.js'

export const rad=Math.PI/180
const {sin,cos,atan2,asin,hypot}=Math
export const clamp=(n,lo,hi)=>Math.max(lo,Math.min(hi,n))
export const vector=(lon,lat)=>{
  const a=lon*rad,b=lat*rad
  return [cos(a)*cos(b),sin(a)*cos(b),sin(b)]
}
export const coordinates=([x,y,z])=>[atan2(y,x)/rad,asin(clamp(z,-1,1))/rad]
export const boston=vector(-71.006,42.364),munich=vector(11.786,48.354)
const arc=Math.acos(boston.reduce((n,x,i)=>n+x*munich[i],0))
// Match the overnight artwork at t=0. Integrate ground speed over
// the great circle, including an illustrative descent and rollout.
const cruise=921,touchdown=245,rollout=35,km=arc*6371
const descent=(2*(cruise*4920-.172*km*3600)-(2*cruise-touchdown)*rollout)/(cruise-touchdown)
export function telemetry(remaining){
  const t=clamp(remaining-rollout,0,descent)
  const brake=clamp(remaining/rollout,0,1)
  const speed=touchdown*brake+(cruise-touchdown)*t/descent
  const approach=t*(speed+touchdown)/2
  const distance=touchdown*rollout*brake*brake/2+approach+cruise*Math.max(0,remaining-rollout-descent)
  const height=approach/(descent*(cruise+touchdown)/2)
  return {progress:1-distance/(3600*km),speed:Math.round(speed),
    altitude:Math.round(15+335*height)*100,temperature:Math.round(9-61*height)}
}

export function route(t){
  const a=sin(arc*(1-t))/sin(arc),b=sin(arc*t)/sin(arc)
  return [a*boston[0]+b*munich[0],a*boston[1]+b*munich[1],a*boston[2]+b*munich[2]]
}

const rings=[]
const bytes=Uint8Array.from(atob(coastline),c=>c.charCodeAt(0))
const view=new DataView(bytes.buffer)
for(let i=0;i<bytes.length;){
  const count=view.getUint16(i,true),ring=[]
  i+=2
  for(let n=0;n<count;n++,i+=4){
    const lon=view.getInt16(i,true)/100,lat=view.getInt16(i+2,true)/100
    ring.push([...vector(lon,lat),lon,lat])
  }
  rings.push(ring)
}
const lines=[]
for(let x=-180;x<180;x+=10)lines.push(Array.from({length:91},(_,i)=>vector(x,2*i-90)))
for(let y=-80;y<=80;y+=10)lines.push(Array.from({length:181},(_,i)=>vector(2*i-180,y)))

export const itinerary={lon:-29,lat:53,zoom:1}
export function camera({lon,lat,zoom},w,h){
  const r=w*.739*zoom
  // At overview the camera is just above the horizon. Tip smoothly
  // towards a vertical chart as the passenger approaches the aircraft.
  const pitch=asin(clamp(1-.38*h/r,0,.91))*Math.max(0,1-Math.abs(Math.log2(zoom))*1.12)
  const x=w*.477,y=h*.46+r*sin(pitch)
  const a=lon*rad,b=Math.max(-89*rad,lat*rad-pitch)
  const ca=cos(a),sa=sin(a),cb=cos(b),sb=sin(b)
  function project(p){
    const u=p[0]*ca+p[1]*sa
    return [x+r*(p[1]*ca-p[0]*sa),y+r*(u*sb-p[2]*cb),u*cb+p[2]*sb]
  }
  return {x,y,r,pitch,project,lon,lat:b/rad}
}

// Traverse front-facing segments only. Close each hidden span along the
// limb, never straight across the ocean. An even-odd reference at the
// optical axis selects the correct side for rings crossing the horizon.
export function geography(c,g){
  const {x,y,r,project,lat}=g
  const lon=((g.lon+540)%360+360)%360-180
  const coast=new Path2D(),land=new Path2D(),grid=new Path2D()
  let inside=false
  for(const ring of rings){
    let last=ring.at(-1),prev=project(last),enter,edge
    for(const pt of ring){
      const p=project(pt)
      if((pt[4]>lat)!==(last[4]>lat)&&lon<(last[3]-pt[3])*(lat-pt[4])/(last[4]-pt[4])+pt[3])inside=!inside
      if(p[2]>=0){
        if(!enter){
          enter=p
          land.moveTo(p[0],p[1])
          coast.moveTo(p[0],p[1])
        }else if(edge){
          land.arc(x,y,r,edge,atan2(p[1]-y,p[0]-x))
          coast.moveTo(p[0],p[1])
          edge=null
        }
        coast.lineTo(p[0],p[1])
        land.lineTo(p[0],p[1])
      }else if(prev[2]>=0&&enter)edge=atan2(prev[1]-y,prev[0]-x)
      prev=p
      last=pt
    }
    if(!enter)continue
    if(edge)land.arc(x,y,r,edge,atan2(enter[1]-y,enter[0]-x))
    else if(project(ring[0])[2]>=0)coast.lineTo(enter[0],enter[1])
    else land.arc(x,y,r,atan2(prev[1]-y,prev[0]-x),atan2(enter[1]-y,enter[0]-x))
    land.closePath()
  }
  c.save()
  c.resetTransform()
  if(c.isPointInPath(land,x,y,'evenodd')!==inside){
    land.moveTo(x+r,y)
    land.arc(x,y,r,0,Math.PI*2)
  }
  c.restore()
  for(const line of lines){
    let drawing=false
    for(const pt of line){
      const [u,v,z]=project(pt)
      if(z>0){
        if(drawing)grid.lineTo(u,v)
        else grid.moveTo(u,v)
      }
      drawing=z>0
    }
  }
  return {land,grid,coast}
}
