// Exposure compensation when an orbit crosses the skin. Use distance from
// the actual shell rather than the luminance of the last frame. White clouds,
// lit monitors, subtitles and mobile framing never "pump" the exposure.
import {MathUtils} from 'three'
const {smoothstep,lerp,clamp}=MathUtils
export function enclosure(shell,{x,y,z}){
  if(x<=.25||x>=62||Math.abs(y)>4.4||z<1.6||z>12)return 0
  const p=x*4-1
  const u=Math.floor(p)
  const a=shell[u],b=shell[u+1]
  const at=i=>.001*lerp(a[i],b[i],p-u)
  const h=z-at(0)
  const v=clamp(16+Math.atan2(h,Math.abs(y))*(32/Math.PI),0,32)
  const lo=Math.min(Math.floor(v),31)
  const radius=lerp(at(lo+1),at(lo+2),v-lo)
  const depth=Math.min(radius-Math.hypot(h,y),x-1.42,60.9-x,z-2.61)
  return smoothstep(depth,-.32,.19)
}
export function cameraMeter(stage,state,shell,ev,inside,outside){
  if(!state.full||state.opened||stage.seated||stage.pickInfo||stage.clip||stage.motion||
      stage.live.isOrthographicCamera||!shell||window.LIGHT_TUNE?.meter===false)return null
  const m=stage.activeShot.world
  const initial=enclosure(shell,{x:m[12],y:m[13],z:m[14]})
  return position=>{
    const f=enclosure(shell,position)
    if(Math.abs(f-initial)<1.e-5)return ev
    if(f>initial)return lerp(ev,inside,(f-initial)/Math.max(.5,1-initial))
    return lerp(ev,outside,(initial-f)/Math.max(.5,initial))
  }
}
