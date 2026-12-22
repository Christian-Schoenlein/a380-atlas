// The aircraft is already resident. Fit a short station of the upper cabin
// against the same port wing rather than putting a photograph behind glass.
import * as T from 'three'
import acrylic from './acrylic.glsl'
import {picture} from './air.js'
import {wetGlass} from './raindrops.js'
import {localCamera} from '../details/poses.js'
import {wingSeat} from './views.js'

const {smootherstep:ease,smoothstep:step,lerp,clamp}=T.MathUtils
const X=26.4899,Y=-2.973221,Z=8.951
const port={x:X,y:Y,z:Z,index:wingSeat}
export const inWindow=(code,side=-1)=>side>0?
  /^(wingR|capR|(engine|pylon|cowl)[34])$/.test(code):/^(wingL|capL|(engine|pylon|cowl)[12])$/.test(code)

// One curved liner, the shade groove, rubber gaskets, aluminium separator
// and skin. Each loop has a brake in the contour at the edge of a material.
// Scale and depth in metres match the upper-deck reveal in src/skin.py.
const profile=[
  // size, offset, ambient, gloss
  [1,.000,.46,.31],[.942,.007,.30,.32],[.915,.016,.076,.49],
  [.88,.023,.064,.34],[.862,.043,.105,.37],[.879,.052,.188,.63],
  [.879,.056,.105,.12],[.871,.087,.085,.20],[.871,.093,.12,.17],
  [.876,.096,.21,.6],[.887,.105,.342,.65],[.914,.122,.518,.56],
  [.918,.1225,.205,.48],[.924,.125,.18,.13],[.93,.128,.488,.15],
  [.995,.149,.614,.17],[1.105,.18,.729,.22],[1.15,.188,.777,.30],
  [1.195,.191,.733,.27],[1.221,.192,.66,.12],[1.23,.1925,.572,.2],
  [1.241,.196,.80,.52],[1.258,.196,.78,.41],[1.27,.193,.706,.23],
  [1.335,.193,.685,.18],[1.365,.19,.656,.24],[1.376,.181,.476,.14],
  [1.388,.18,.496,.14],[1.409,.182,.66,.1],[1.72,.182,.636,.12],
  [2.4,.182,.592,.19],[3.58,.182,.524,.14],[6,.182,.395,.09],[12,.182,.3,.06]
]
function extrusion(){
  const p=[],ink=[],indices=[],arc=36,count=arc*4
  function loop(scale,depth,tone,gloss){
    const base=p.length/3
    for(let i=0;i<count;i++){
      const quadrant=Math.floor(i/arc)
      const a=(quadrant+(i%arc)/(arc-1))*Math.PI/2
      const x=scale*(.135*Math.cos(a)+(quadrant===1||quadrant===2?-.007:.007))
      // Unroll from angular shell coordinates round the station.
      const dz=scale*(.145*Math.sin(a)+(quadrant>=2?-.0395:.0395))
      const z=dz-.083*dz*dz
      const y=.521*z+.151*z*z+depth
      p.push(x,y,z)
      ink.push(tone,gloss,scale,depth)
      if(!base)continue
      const j=base+i,k=base+(i+1)%count
      indices.push(j-count,j,k,k,k-count,j-count)
    }
  }
  profile.forEach(row=>loop(...row))
  const g=new T.BufferGeometry()
  g.setAttribute('position',new T.Float32BufferAttribute(p,3))
  g.setAttribute('finish',new T.Float32BufferAttribute(ink,4))
  g.setIndex(indices)
  g.computeVertexNormals()
  return g
}
const lighting=`
 uniform vec4 weather,phenomena;
 uniform vec3 sunlight,skies,ages;
 uniform float cabin;
`
const vertexShader=`
 uniform float cabin;
 attribute vec4 finish;
 varying vec3 pos,N,V;
 varying vec4 paint;
 void main(){
   vec4 w=modelMatrix*vec4(position,1.);
   V=cameraPosition-w.xyz;
   N=cabin>.5?vec3(vec4(normalMatrix*normal,0.)*viewMatrix):mat3(modelMatrix)*normal;
   pos=position;paint=finish;
   gl_Position=projectionMatrix*viewMatrix*w;
 }`
const fragmentShader=`${lighting}
 varying vec3 pos,N,V;
 varying vec4 paint;
 float bell(float v){return exp(-v*v);}
 void main(){
   vec3 v=normalize(V),n=normalize(N);
   if(dot(v,n)<0.)n=-n;
   vec3 r=reflect(-v,n);
   float u=paint.z,d=paint.w;
   float ao=paint.x,g=paint.y;
   float along=pos.x+.31*pos.z;
   float outer=smoothstep(.115,.19,d);
   float sun=1.-smoothstep(-.115,.069,along);
   float cool=.54+.45*outer;
   float bounce=1.-smoothstep(-.13,.13,pos.z);
   vec3 tint=mix(vec3(.672,.819,1.),vec3(.99,.959,.912),cool);
   float grazing=1.-max(0.,dot(n,v));
   float falloff=.925-.118*pos.x-.088*pos.z;
   vec3 c=tint*(ao*falloff)*(.885+.169*bounce);
   // Warm sunset through the scratch pane, cooler skylight on the far wall.
   float light=(.56+.44*sun)*(.75+.25*bounce);
   float lip=bell((u-1.09)*3.35);
   c+=vec3(.38,.248,.143)*lip*light*sun*smoothstep(.062,.135,d);
   c+=vec3(.08,.106,.145)*max(0.,n.z)*lip*(1.-sun);
   float rim=bell((u-.92)*5.)*g;
   c+=vec3(.33,.31,.26)*rim*pow(grazing,2.);
   float hot=bell((r.x+.70)*5.5)*bell((r.z-.08)*5.4);
   c+=vec3(.76,.546,.357)*(hot+bell((along+.039)*27.)*.78*bounce)*rim;
   c+=vec3(.15,.16,.17)*bell((r.z-.358)*20.)*g;
   // Moulded matte vinyl. Use world coordinates so the grain rides the wall.
   vec3 p=fract(pos.xzx*vec3(367.73,327.19,213.72));
   p+=dot(p,p.yzx+33.33);
   float grain=fract((p.x+p.y)*p.z);
   // Narrow rebate between adjacent window panels at half a frame pitch.
   float joint=abs(pos.x)-.3302;
   float aa=max(.0004,fwidth(joint));
   float seam=(1.-smoothstep(0.,.002+aa,abs(joint)))*min(1.,.002/aa);
   c+=.038*bell((joint-.003)/.002)-.245*seam;
   c-=.045*bell((joint+.011)/.017);
   c+=(grain-.5)*.022*outer;
   if(cabin>.5){
     float storm=weather.y;
     float cloud=phenomena.x*bell((phenomena.y+12.)*.031);
     float beam=(1.-storm)*(1.-.49*cloud);
     float gold=(1.-smoothstep(.045,.26,sunlight.z))*smoothstep(-.10,-.008,sunlight.z);
     float day=smoothstep(-.128,-.012,sunlight.z);
     float sweep=clamp((.668-sunlight.x)*1.47,.05,.92);
     float pool=bell((pos.x-.022-.159*sweep)*8.)*bell((pos.z+.058+sweep*.07)*5.1);
     float wash=.058+.72*pool+.44*(1.-smoothstep(.0,.135,d));
     float penumbra=.77-.48*sweep+.59*bell((sweep-.5)*6.);
     vec3 sunset=c*(vec3(.194,.201,.255)*(.53+.52*outer)+vec3(1.52,.715,.296)*wash);
     sunset+=vec3(.99,.52,.24)*(.028+rim*.59*pool)*(.2+pool);
     sunset*=vec3(.84,.80,.80)+penumbra*vec3(.31,.294,.258);
     sunset+=vec3(.35,.225,.083)*bell((sweep-.446)*6.13)*pool*smoothstep(1.,1.4,u);
     vec3 daylight=mix(tint*ao*falloff,c,.47)*vec3(.958,.984,1.);
     vec3 shade=vec3(.078,.106,.183)*(.67+.39*lip);
     shade+=vec3(.166,.072,.022)*outer*bounce;
     shade+=vec3(.055,.242,.195)*phenomena.z*(lip+rim);
     vec3 cabinLight=mix(daylight*shade,mix(daylight,sunset,gold*beam),day);
     cabinLight*=1.-storm*vec3(.69,.61,.47)-cloud*.17;
     cabinLight+=vec3(.48,.63,1.)*weather.w*(ao*.46+lip*.37+rim*.71);
     c=mix(c,cabinLight,weather.x);
     c*=mix(vec3(1.),mix(vec3(.667,.571,.493),vec3(.291,.422,.722),weather.z),skies.z);
     c*=mix(vec3(1.),vec3(.54,.65,.787)+.165*outer,skies.y);
     c+=skies.x*(c*vec3(-.47,-.42,.04)+vec3(.32,.058,.022)*(rim+.35*outer)*(.8-.5*ages.x)*bounce);
   }
   gl_FragColor=vec4(c,1.);
 }`
function glass(uniforms){
  // Two weak, depth-separated reflections in the protective and pressure
  // panes. Only the material over the open area passes depth testing.
  const g=new T.PlaneGeometry(.31,.41,1,16),p=g.attributes.position
  for(let i=0;i<p.count;i++){
    const z=p.getY(i)
    p.setXYZ(i,p.getX(i),z*.521+.151*z*z,z)
  }
  const shader={
    transparent:true,depthWrite:false,side:T.DoubleSide,forceSinglePass:true,
    vertexShader:`
    varying vec3 local,V,normalWorld;
    void main(){
      vec4 w=modelMatrix*vec4(position,1.);
      V=cameraPosition-w.xyz;local=position;
      normalWorld=vec3(vec4(normalMatrix*vec3(0.,1.,-.521-.302*position.z),0.)*viewMatrix);
      gl_Position=projectionMatrix*viewMatrix*w;
    }`,
    fragmentShader:lighting+acrylic
  }
  const panes=[]
  for(const [i,d] of [.028,.095].entries()){
    const m=new T.ShaderMaterial({...shader,uniforms:{...uniforms,layer:{value:i}}})
    const pane=new T.Mesh(g,m)
    pane.position.y=d
    pane.name=i?'Scratch pane':'Pressure pane'
    pane.renderOrder=6+i
    panes.push(pane)
  }
  return panes
}

export function portView(aspect,t){
  const narrow=1-step(aspect,.44,1.56)
  const move=.77*ease(t,.035,.94)+.23*t
  const glance=ease(t,-.14,.65)
  const dip=ease(t,.17,.97)
  const gap=lerp(.48,.255,move)
  const yaw=lerp(.613,.456,glance)-.076*dip
  const dz=.036+.026*ease(t,.03,.46)-.044*dip
  const eye=[X-yaw*gap-.018*(1-glance),Y+gap,Z+dz]
  const target=[X+1.3*yaw+.015*(1-glance),Y-1.3,Z-.207+.073*dip]
  const bank=lerp(.081,-.062,ease(t,-.12,.8))+.027*dip
  const height=(.837-.288*move+narrow*(.81-.196*move))*Math.min(1,2.14/aspect)
  return {eye,target,bank,height}
}
export function aircraftWindow({base,signal,redraw}){
  const group=new T.Group()
  group.position.copy(port)
  const uniforms={weather:{value:new T.Vector4()},phenomena:{value:new T.Vector4()},
    skies:{value:new T.Vector3()},ages:{value:new T.Vector3()},
    sunlight:{value:new T.Vector3()},cabin:{value:0},cabinRow:{value:-1},cabinLight:{value:0},cabinView:{value:null}}
  const reduced=matchMedia('(prefers-reduced-motion: reduce)')
  let loading=false,attempt,disposed=false,start=0
  // Start the optional reflection as the tour finishes loading. Never hold
  // the music or the first frame of an interactive seat for the texture.
  function prepareGlass(seat=port){
    if(uniforms.cabinView.value||disposed||loading)return
    loading=true
    attempt=seat.index
    const limit=AbortSignal.any?AbortSignal.any([signal,AbortSignal.timeout(10000)]):signal
    picture(base+'cabin-glass.webp',limit,true).then(texture=>{
      if(disposed||signal.aborted||texture.image.width!==384||texture.image.height!==768){
        texture.dispose()
        return
      }
      start=performance.now()
      texture.wrapS=T.RepeatWrapping
      texture.generateMipmaps=false
      texture.minFilter=T.LinearFilter
      uniforms.cabinView.value=texture
      redraw()
    }).catch(()=>{}).finally(()=>{loading=false})
  }
  function illuminate(seat,light){
    uniforms.cabin.value=1
    uniforms.weather.value=light.weather
    uniforms.phenomena.value=light.phenomena
    uniforms.sunlight.value=light.sun
    uniforms.skies.value=light.skies
    uniforms.ages.value=light.ages
    if(!uniforms.cabinView.value){
      // One attempt per seat. Starting a new tour can retry a failed load.
      if(attempt!==seat.index)prepareGlass(seat)
      return
    }
    uniforms.cabinLight.value=reduced.matches?1:step(performance.now()-start,0,320)
    if(uniforms.cabinLight.value<1)redraw()
    uniforms.cabinRow.value=seat.z<7.5?(seat.x<17?1:0):seat.x<19?3:seat.x<49?2:0
  }
  const rim=new T.Mesh(extrusion(),new T.ShaderMaterial({uniforms,vertexShader,fragmentShader,side:T.DoubleSide}))
  const panes=glass(uniforms)
  group.add(rim,...panes)
  // Low sidewall return below the window belt. The aperture stays clear
  // all the way to the pressure panes, including extremely wide screens.
  const lining=new T.Mesh(new T.PlaneGeometry(6,5),new T.MeshBasicMaterial({color:new T.Color(.355,.35,.343),side:T.DoubleSide}))
  lining.rotation.x=Math.PI/2
  lining.position.set(0,-.157,-2.814)
  group.add(lining)
  function look(camera,seat,light,t){
    illuminate(seat??port,light)
    if(!seat){
      // The scripted glide uses the same pressure panes as the seat but
      // retains its own camera, including the wider portrait field of view.
      group.matrixAutoUpdate=true
      group.position.copy(port)
      return localCamera(camera,portView(camera.aspect,t))
    }
    const {x,y,z,yaw=0,pitch=0}=seat
    const progress=clamp(seat.progress??.57,0,1)
    const mirror=y<0?1:-1,upper=z>7.5
    // Tangents sampled from src/section.py. The main deck sits just
    // below maximum breadth and has a 395 mm opening instead of 369.
    const nose=Math.max(0,14-x),tail=Math.max(0,x-48)
    const lean=upper?.521:-.063+.003*nose*nose-.006*tail*tail
    const taper=upper?.035*Math.max(0,x-51)-.042*nose:.006*tail*tail-.021*nose
    const height=upper?1:.395/.369
    group.matrixAutoUpdate=false
    group.position.set(x,y,z)
    group.matrix.set(1,0,0,x, mirror*taper,mirror,mirror*(lean*height-.521),y, 0,0,height,z, 0,0,0,1)
    group.matrixWorldNeedsUpdate=true
    const pose=portView(camera.aspect,progress)
    const {eye,target}=pose
    const dx=target[0]-eye[0],dy=eye[1]-target[1],dz=target[2]-eye[2]
    const bearing=clamp(Math.atan2(dx,dy)+yaw,-.65,.66)
    const tilt=clamp(Math.atan2(dz,Math.hypot(dx,dy))+pitch,-.33,.24)
    const slope=Math.tan(bearing),rise=Math.tan(tilt)/Math.cos(bearing)
    // Pivot inside the pressure panes so turning also moves the eye.
    const gap=eye[1]-Y
    const offset=eye[0]-X+(gap-.121)*(dx/dy-slope)
    const lift=eye[2]-Z+(gap-.121)*(dz/dy-rise)
    const back=Math.max(gap,.239+lean*lift+taper*offset+.151*lift*lift)
    pose.eye=[x+offset,y+mirror*back,z+lift]
    pose.target=[x+offset+slope,y+mirror*(back-1),z+lift+rise]
    pose.bank*=mirror
    // Keep even the outer sensor corners inside this section of liner.
    const width=1.36-.21*step(Math.abs(bearing),.42,.65)
    const limit=1.15+.34*progress-.9*Math.max(0,-tilt-.12)
    pose.height=Math.min(pose.height,width/camera.aspect,limit)
    localCamera(camera,pose)
    if(seat.sx||seat.sy){
      const w=camera.aspect*1024
      camera.setViewOffset(w,1024,seat.sx*w,-seat.sy*1024,w,1024)
    }
  }
  // Test a distant ray against the narrow rings of the same window that
  // is on screen. Only run when placing a storm cell, never per frame.
  const inverse=new T.Matrix4(),origin=new T.Vector3(),ray=new T.Vector3()
  function sightline(camera){
    inverse.copy(group.matrix).invert()
    origin.copy(camera.position).applyMatrix4(inverse)
    return direction=>{
      ray.copy(direction).transformDirection(inverse)
      const rate=ray.y-.521*ray.z
      if(rate>=-.0001)return false
      for(const i of [1,4,8,15]){
        const [scale,depth]=profile[i]
        let t=(depth+.521*origin.z-origin.y)/rate
        let z=origin.z+t*ray.z
        t+=.151*z*z/rate
        z=origin.z+t*ray.z
        const u=Math.max(0,Math.abs(origin.x+t*ray.x)/scale-.007)/.135
        const v=Math.max(0,Math.abs(z+.083*z*z)/scale-.0395)/.145
        if(t<=0||u*u+v*v>.977)return false
      }
      return true
    }
  }
  const rotation=new T.Matrix3()
  function rollSky(sky,t){
    const a=lerp(-.025,.092,ease(t,-.09,.94)),s=Math.sin(a),c=Math.cos(a)
    rotation.set(1,0,0,0,c,-s,0,s,c)
    sky.uniforms.axes.value.premultiply(rotation)
  }
  let drops
  function clearRain(){
    drops?.dispose()
    drops=null
  }
  function rain(renderer,camera,time,amount,vapor){
    const sky=uniforms.weather.value
    amount=Math.min(1,amount+.74*sky.x*sky.y)
    if(amount<.001)return clearRain()
    drops??=wetGlass(group,panes[0].geometry,uniforms.weather)
    drops.draw(renderer,camera,time,amount,vapor)
  }
  function dispose(){
    disposed=true
    clearRain()
    panes[1].material.dispose()
    uniforms.cabinView.value?.dispose()
    for(const obj of [rim,panes[0],lining]){
      obj.geometry.dispose()
      obj.material.dispose()
    }
  }
  return {group,prepareGlass,look,sightline,rollSky,rain,clearRain,dispose}
}
