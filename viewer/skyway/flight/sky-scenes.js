import {MathUtils,Vector3} from 'three'

const {lerp:mix,smoothstep:step,clamp}=MathUtils
const V=Vector3
const tau=2*Math.PI
const duration=18
const hour=m=>Math.abs(m-720)
export const daylight=m=>hour(m)<=360
export const specialTimes={alpenglow:1093,sunshower:950,eclipse:1064}

// The eclipse is seen through a long lens in Flight and wider lenses at
// the seat and in the two engineering views. Keep the centre on the sky
// sphere while visitors pan around it. The corona uses the same axis.
export function eclipseLens(kind,hand,aspect,bearing=0){
  if(kind==='window')return {az:hand*(1.205-bearing),height:.033,radius:.0125}
  if(kind==='cutaway')return {az:1.602-Math.PI-.044,height:.056,radius:.011}
  if(kind==='assembly')return {az:mix(3.01,2.727,step(aspect,.63,1.34))-Math.PI-.036,height:.053,radius:.0115}
  return {az:(2.364-Math.PI)*hand,height:.024,radius:.00468}
}

// The same sky point must travel with the lens through a focus pull.
export function interpolateLens(a,b,t){
  if(!a||!b)return a||b
  const turn=(from,to)=>from+t*Math.atan2(Math.sin(to-from),Math.cos(to-from))
  return {az:turn(a.az,b.az),height:mix(a.height,b.height,t),radius:mix(a.radius,b.radius,t),
    bow:turn(a.bow,b.bow)}
}

// The ordinary clock keeps running outside of these scenes. Only the
// eclipse has a separate, seekable timeline, shared with the camera.
export function scenes(skin,report){
  const weights=new V(),from=new V(),to=new V()
  const skies=skin.skies.value,ages=skin.ages.value
  const arc=skin.bowSun.value,disc=skin.eclipseSun.value
  const vector=new V()
  let seconds=0,wetTime=0,position=0,event=false
  const ridge={amount:0,phase:0,seconds:0,day:0,night:0,side:1,windowSide:0}

  function change({active,effect,progress,animate}){
    from.copy(weights)
    to.set(+(active&&effect==='alpenglow'),+(active&&effect==='sunshower'),+(active&&effect==='eclipse'))
    if(!weights.x&&to.x)seconds=0
    if(!weights.y&&to.y)wetTime=0
    if(to.z)position=progress??0
    event=to.z&&animate
  }
  function advance(dt,playing,progress,transition){
    if(transition)weights.lerpVectors(from,to,progress)
    const elapsed=playing?dt:0
    if(weights.x)seconds+=elapsed
    if(weights.y){
      if(!wetTime&&!playing)wetTime=5.1
      wetTime+=elapsed
    }
    if(event&&!transition&&elapsed){
      position=Math.min(1,position+elapsed/duration)
      if(position===1)event=false
      report?.({progress:position})
    }
  }
  function reset(){
    skies.setScalar(0)
    ridge.amount=0
  }

  // Set a bearing for the effect, independent of the visitor's orbit.
  // The aft and starboard views see the light on the matching side.
  let h=0,low=0
  function aim(kind,hand,aspect,bearing=0){
    const lens=eclipseLens(kind,hand,aspect,bearing)
    // The side elevation looks through a longer lens. Pass one
    // shoulder of the arc just above the cabin in this narrow view.
    const offset=kind==='cutaway'?Math.acos(Math.min(1,(Math.cos(.7206)+.047*h)/(.999*Math.sqrt(1-h*h)))):0
    lens.bow=kind==='window'?-(2.013-bearing+.286*low)*hand:
      kind==='cutaway'?1.602-offset:kind==='assembly'?1.987+.123*low:(2.39-.665*Math.sqrt(low))*hand
    return lens
  }
  function lighting({minute,side,windowSide,alpha,weather,lamp,energy,tint,lens}){
    const dusk=hour(minute)-360
    const hand=windowSide||side
    const mountains=weights.x*alpha
    const day=1-step(dusk,-27,4),night=step(dusk,23,56)
    ridge.amount=mountains
    ridge.phase=ages.x=clamp(step(dusk,-3,34)+.18*Math.sin(seconds*.173-.68),0,1)
    ridge.day=day;ridge.night=night;ridge.minute=minute
    ridge.seconds=seconds;ridge.side=side;ridge.windowSide=windowSide
    // At midday and midnight keep the Alps, lit by the regular solar clock.
    const glow=mountains*(1-day-night)
    const rain=weights.y*alpha*(1-step(dusk,0,17))
    const eclipse=weights.z*alpha
    skies.set(glow,rain,eclipse)
    ages.y=step(wetTime,0,4.4)*(.818+.182*Math.sin(wetTime*.34-.54))
    ages.z=.102+.795*(.78*position+.22*step(position,0,1))
    if(glow){
      const late=ages.x
      weather.z=mix(weather.z,.55+.39*late,glow)
      tint.lerp(vector.set(.278-.12*late,.445-.18*late,.892-.23*late),glow)
      lamp.lerp(vector.set(.885,.466*hand,.172).normalize(),glow).normalize()
      energy.lerp(vector.set(3.27,.932,.269).multiplyScalar(1.05-.95*late),glow)
    }
    if(rain){
      // A low sun puts the bow above the forward field of view. Bank
      // towards one end of the arc as the sun approaches the horizon.
      const elevation=Math.max(0,Math.cos(hour(minute)*Math.PI/720))
      h=.035+.633*Math.pow(elevation,.35)
      low=1-step(h,.04,.555)
      const radius=Math.sqrt(1-h*h)
      arc.set(radius*Math.cos(lens.bow),radius*Math.sin(lens.bow),h)
      weather.z=mix(weather.z,.16+.24*low,rain)
      tint.lerp(vector.set(.42,.722-.18*low,1.111-.464*low),rain)
      lamp.lerp(arc,rain).normalize()
      energy.lerp(vector.set(2.84,1.96-.82*low,1.084-.764*low).multiplyScalar(.53+.47*ages.y),rain)
    }
    if(eclipse){
      disc.set(Math.cos(lens.az),Math.sin(lens.az),lens.height).normalize()
      const offset=1.48*(ages.z*2-1)**3
      const gap=Math.hypot(.9615*offset+.004,-.275*offset+.012)-.067
      const light=step(gap,-.033,.344)
      const flash=Math.exp(-(Math.abs((gap-.007)*31)**1.2))
      weather.z=mix(weather.z,.928*(1-light),eclipse)
      tint.lerp(vector.set(.093+.957*light,.17+.765*light,.382+.595*light),eclipse)
      lamp.lerp(disc,eclipse).normalize()
      energy.lerp(vector.set(3.77,2.46,1.51).multiplyScalar(.016+.984*light+.24*flash),eclipse)
    }
  }
  function bounce(lower,tint,dark){
    if(skies.x)lower.lerp(vector.set(.085,.146,.291),skies.x)
    if(skies.z)lower.lerp(vector.set(.096,.132,.231).lerp(tint,1-dark),skies.z)
  }
  return {change,advance,aim,lighting,bounce,reset,ridge,
    get position(){return position},
    get alpine(){return ridge.amount},
    get shower(){return skies.y},
    get eclipse(){return skies.z},
    get sweep(){return Math.sin(seconds*tau/39-.65)},
    get drift(){return Math.sin(wetTime*tau/23-.74)},
    get trail(){return 1-.87*ridge.amount-.65*skies.y-.909*skies.z},
    get precipitation(){return skies.y*(1.55-1.11*ages.y)}}
}
