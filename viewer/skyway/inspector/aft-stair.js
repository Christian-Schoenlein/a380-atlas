import {fitDetail} from './cabin-detail-mesh.js'

// The aft lavatory's two 35 mm deep jambs ended flush with the outside
// of its side panels. Both surfaces are double sided, so their different
// finishes fought for the same depth as the camera turned. Terminate each
// jamb 10 mm inside the 30 mm wall, including the adjoining corner vertices.
export function seatAftPortal({position}){
  const width=.98,inset=.01
  for(let i=0;i<position.length;i+=3){
    const x=position[i],depth=position[i+1]
    if(depth<.0188||depth>.0542)continue
    if(Math.abs(x)<.0002)position[i]=inset
    else if(Math.abs(x-width)<.0002)position[i]=width-inset
  }
}

// The main-deck arch rises above the tops of the two straight partitions
// beside the spiral stair. Tuck the inner corners into the curved lining.
// Keep the outboard ends, the aperture and the upper floor at source height.
export function aftLintel({position,finish}){
  for(let i=0;i<finish.length;i++){
    if(finish[i]!==176)continue
    const j=3*i
    if(position[j]>55.30&&Math.abs(Math.abs(position[j+1])-1.669)<.001&&
        Math.abs(position[j+2]-7.544)<.001)position[j+2]=7.604
  }
}

// M5C closes against the drum of the stair. Its roof sits some 400 mm
// below the centre ceiling, leaving the back of the drum and the fire
// barrier exposed. Form the missing return above the existing roof.
let header
function stairReturn(){
  const position=[],normal=[],finish=[],access=[],index=[]
  // Local millimetres. U crosses the front of the WC and V runs aft.
  // The round corners and rolled edges share vertices around each ring.
  function skin(half,front,rear,radius,mat,rows,centre=490){
    let last
    for(const [z,inset,pitch,light] of rows){
      const base=finish.length
      for(let k=0;k<4;k++){
        const u=centre+(k===1||k===2?-1:1)*(half-radius)
        const v=k<2?rear-radius:front+radius
        for(let i=0;i<=6;i++){
          const a=Math.PI*(k+i/6)/2,x=Math.cos(a),y=Math.sin(a)
          const r=radius-inset
          position.push((u+r*x)*.001,(v+r*y)*.001,z*.001)
          normal.push(Math.round(127*x*Math.cos(pitch)),
            Math.round(127*y*Math.cos(pitch)),Math.round(127*Math.sin(pitch)))
          finish.push(mat)
          access.push(light,Math.round(light*.68))
        }
      }
      const n=finish.length-base
      if(last!==undefined)for(let i=0;i<n;i++){
        const j=(i+1)%n
        index.push(last+i,last+j,base+j,last+i,base+j,base+i)
      }
      last=base
    }
  }
  // An inset shadow line and the rounded lip of the removable cover.
  skin(482,10,746,19,208,[[1981,8,0,85],[2018,8,0,85]])
  skin(482,10,746,19,211,[
    [2000,11,-1.5,145],[2000,6,-1.2,163],[2002,2,-.77,187],
    [2006,0,-.2,200],[2010,0,0,215],[2327,0,0,195],
    [2343,1,.15,170],[2364,6,.35,151],[2418,11,0,141]])
  // The hollow newel is wider than the washroom. Carry its two jambs
  // all the way to the floor, clear of the innermost stair radius.
  skin(493,738,769,14,212,[[1980,0,0,162],[2420,0,0,188]])
  for(const u of [-67,1047]){
    skin(75,731,776,16,212,[[0,0,0,166],[1150,0,0,198],[1870,0,0,196],[2420,0,0,180]],u)
  }
  return {position,normal,finish,access,index}
}

export function fitStairReturn(g,d){
  if(!d.alpha&&!d.uv)fitDetail(g,d,header??=stairReturn())
}
