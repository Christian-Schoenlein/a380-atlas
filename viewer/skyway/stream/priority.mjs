// The first buffers are scheduled from a 360° ray survey at each eye
// position. Keep transparent openings and the original high/low mesh
// levels intact. The normal selection is always fetched next.
export function chooseFirst(stage,state,A,rooms){
  if(!rooms?.visible||!state.full||state.outside&&stage.activeShot.scene!=='19'||
    stage.clip||stage.motion||stage.pickInfo&&!stage.seated)return
  const cam=stage.activeShot
  const seat=stage.pickInfo&&A.items[stage.pickInfo.id]?.props?.seat_id
  let scene=cam.scene==='25'?'24':cam.scene
  if(stage.seated){
    if(stage.pickInfo?.lying&&!stage.walk){
      scene=stage.clouds||stage.night?'47':'46'
    }else if(!stage.clouds)scene='01'
  }
  if(!rooms.glass[scene])return
  const visible=new Set(rooms.glass[scene])
  let boarding=false
  if(stage.walk){
    const {x,y,z}=stage.live.position
    // At the boarding door the first 360° eye has its own 24 cm guard.
    // Including the next eye would pull two cabins of hidden seats into
    // the first frame. Keep the wide union wherever a visitor can move.
    boarding=!stage.walk.manual&&!stage.walk.riding&&stage.walk.elapsed===0&&scene==='01'
    let points=0
    for(const [key,p] of Object.entries(rooms.poses)){
      if(!key.startsWith(scene+'_w'))continue
      if(Math.hypot(p[0]-x,p[1]-y,p[2]-z)>(boarding ? .10 : 4.4))continue
      for(const id of rooms.visible[key])visible.add(id)
      points++
    }
    if(!points)return
  }else{
    const list=rooms.visible[seat?scene+'_'+seat:cam.id]
    if(!list)return
    for(const id of list)visible.add(id)
  }
  const first=new Map()
  // The liner joints alongside M1R are nearly edge-on at the entrance.
  const keep=id=>visible.has(id)||boarding&&A.items[id].name.includes('Expansion joints between liners')
  for(const [key,b] of state.selections)if(b.items.some(keep))first.set(key,b)
  if(first.size>20)state.selections=first
}
