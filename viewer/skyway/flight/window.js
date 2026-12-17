// The aircraft is already resident. Fit a short station of the upper cabin
// against the same port wing rather than putting a photograph behind glass.
import * as T from 'three'
import {localCamera} from '../details/poses.js'

const {smootherstep:ease,smoothstep:step,lerp}=T.MathUtils
const X=26.4899,Y=-2.973221,Z=8.951
const port=new T.Vector3(X,Y,Z)
export const inWindow=code=>/^(wingL|capL|(engine|pylon|cowl)[12])$/.test(code)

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
const vertexShader=`
 attribute vec4 finish;
 varying vec3 pos,N,V;
 varying vec4 paint;
 void main(){
   vec4 w=modelMatrix*vec4(position,1.);
   V=cameraPosition-w.xyz;
   N=mat3(modelMatrix)*normal;
   pos=position;paint=finish;
   gl_Position=projectionMatrix*viewMatrix*w;
 }`
const fragmentShader=`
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
   gl_FragColor=vec4(c,1.);
 }`
function glass(){
  // Two weak, depth-separated reflections in the protective and pressure
  // panes. Only the material over the open area passes depth testing.
  const g=new T.PlaneGeometry(.31,.41,1,16),p=g.attributes.position
  for(let i=0;i<p.count;i++){
    const z=p.getY(i)
    p.setXYZ(i,p.getX(i),z*.521+.151*z*z,z)
  }
  const m=new T.ShaderMaterial({
    transparent:true,depthWrite:false,side:T.DoubleSide,
    vertexShader:`
    varying vec3 local,V;
    void main(){
      vec4 w=modelMatrix*vec4(position,1.);
      V=cameraPosition-w.xyz;local=position;
      gl_Position=projectionMatrix*viewMatrix*w;
    }`,
    fragmentShader:`
    varying vec3 local,V;
    void main(){
      vec3 n=normalize(vec3(0.,1.,-.521-.302*local.z));
      vec3 r=reflect(-normalize(V),n);
      float y=abs(r.z-.58+.083*r.x);
      float light=.018+.087*exp(-y*y*54.)+.064*exp(-y*y*2180.);
      gl_FragColor=vec4(vec3(.734,.769,.793),light);
    }`
  })
  const panes=[]
  for(const d of [.028,.095]){
    const pane=new T.Mesh(g,m)
    pane.position.y=d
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
export function aircraftWindow(){
  const group=new T.Group()
  group.position.copy(port)
  const rim=new T.Mesh(extrusion(),new T.ShaderMaterial({vertexShader,fragmentShader,side:T.DoubleSide}))
  const panes=glass()
  group.add(rim,...panes)
  // Low sidewall return below the window belt. The aperture stays clear
  // all the way to the pressure panes, including extremely wide screens.
  const lining=new T.Mesh(new T.PlaneGeometry(6,5),new T.MeshBasicMaterial({color:new T.Color(.355,.35,.343),side:T.DoubleSide}))
  lining.rotation.x=Math.PI/2
  lining.position.set(0,-.157,-2.814)
  group.add(lining)
  function update(camera,t){
    localCamera(camera,portView(camera.aspect,t))
  }
  const rotation=new T.Matrix3()
  function rollSky(sky,t){
    const a=lerp(-.025,.092,ease(t,-.09,.94)),s=Math.sin(a),c=Math.cos(a)
    rotation.set(1,0,0,0,c,-s,0,s,c)
    sky.uniforms.axes.value.premultiply(rotation)
  }
  function dispose(){
    for(const obj of [rim,panes[0],lining]){
      obj.geometry.dispose()
      obj.material.dispose()
    }
  }
  return {group,update,rollSky,dispose}
}
