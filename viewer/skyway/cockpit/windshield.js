import * as T from 'three'
import {machining} from './selector.js'
import {washDuration} from './systems.js'
import {panel} from './layout.js'

// Coordinates from the exported spindle and the four control points of its
// bowed rubber blade. Drive all three pieces around one fixed shaft.
const v=(...p)=>new T.Vector3(...p)
const stroke=.28
export function centreSeal(material){
  // The left and right inner reveals end behind the removable compass
  // cover. Bridge the exposed seam down to the demister tray.
  const rail=machining(material)
  rail.block(0,-328,-97,880,116,132,16,6,96,.49)
  rail.block(0,-278,-58,818,21,79,9,4,91,.58)
  rail.block(0,0,-105,91,620,79,6,3,96,.59)
  rail.block(0,-285,-99,121,104,98,8,4,91,.65)
  rail.block(0,281,-64,118,81,62,7,3,91,.74)
  const support=rail.mesh()
  support.name='Windshield · centre post seal'
  support.applyMatrix4(panel(2112,0,6951,-41).matrix)
  return support
}
export function sills(material){
  // The airfield is visible through tiny unlined sections under both
  // outboard screens and at the back of the side bins. Continue the
  // existing side-bin profile behind the window trim, in one draw.
  const rail=machining(material)
  const profile=[[2540,1170,6640],[2655,1228,6626],[2768,1285,6602],
    [2932,1396,6598],[3194,1513,6571],[3500,1630,6615],[3762,1753,6650],[4070,1775,6670]]
  const section=[[151,47,.35],[80,24,.54],[27,11,.69],[16,7,.75],[11,4,.72],
    [6,-6,.62],[4,-23,.45],[5,-40,.35],[17,-170,.24],[150,-170,.24]]
  for(const side of [-1,1]){
    rail.block(2460,1164*side,5866,269,284,578,13,7,96,.37)
    // Close the return behind the chart lockers, just aft of the last pane.
    rail.block(4230,1700*side,6494,648,329,1070,15,7,90,.32)
    rail.sweep(profile.map(([x,y,z])=>{
      const row=section.map(([u,v,level])=>[x,side*(y+u),z+v,level])
      return side<0?row.reverse():row
    }),90)
  }
  const support=rail.mesh()
  support.name='Windshield · side sills'
  return support
}
export function carrier(material,side){
  const pivot=v(2.59,side*1.479,6.56544)
  const rail=machining(material)
  const black=3,enamel=6,pin=9
  for(const [x,w] of [[-409,231],[-147,294],[146,293]]){
    rail.block(x,0,9.3,w,11.2,4.7,1.8,.72,black)
    rail.block(x,0,13.8,w,3.7,2.4,.74,.34,enamel,.78)
  }
  rail.block(0,0,6.6,76,29,10.4,4,2,enamel)
  for(const x of [-500,-326,-192,-63,83,238]){
    rail.block(x,0,7.8,22,22,7.2,2,.8,enamel,.83)
    rail.block(x,0,14.4,10,14,2.7,.96,.53,black)
  }
  for(const x of [-24,24]){
    rail.turn(x,0,[[5.9,16],[5.3,18.1],[4.4,18.5]],black,12)
    rail.turn(x,0,[[3.2,18.4],[2.5,19.1]],pin,8)
  }
  const cap=rail.mesh()
  const p=[v(1.892,side*.091,6.95768),v(1.999,side*.296,6.95269),
    v(2.128,side*.56,6.95865),v(2.269,side*.817,6.97391)]
  const {position,normal}=cap.geometry.attributes
  const offsets=[-.5252,-.2939,0]
  const basis=offsets.map((x,i)=>{
    const u=p[i+1].clone().sub(p[i]).normalize()
    const tangent=v(1,-side*.54,-.99).cross(u).normalize()
    return new T.Matrix4().makeBasis(u,tangent,u.clone().cross(tangent))
      .setPosition(p[i].clone().addScaledVector(u,-x).sub(pivot))
  })
  const a=v()
  for(let i=0;i<position.count;i++){
    a.fromBufferAttribute(position,i)
    const m=basis[a.x<offsets[1]?0:a.x<0?1:2]
    a.applyMatrix4(m)
    position.setXYZ(i,a.x,a.y,a.z)
    a.fromBufferAttribute(normal,i).transformDirection(m)
    normal.setXYZ(i,a.x,a.y,a.z)
  }
  cap.position.copy(pivot)
  cap.name='Wiper · spring rail'
  return cap
}

function drive(mesh,localCopy){
  const {finish,position,normal}=mesh.geometry.attributes
  const moving=[]
  // Include end caps. The surrounding fasteners and gearbox stay put.
  for(let i=0;i<position.count;i++)if(finish.getX(i)===3||finish.getX(i)===6)moving.push(i)
  if(!moving.length)return
  const side=Math.sign(position.getY(moving[0]))
  const cap=carrier(mesh.material,side),pivot=cap.position
  const axis=v(-side,.54,side*.99).normalize()
  const out=localCopy(mesh).attributes
  const pt=v()
  let phase=0,previous=0,angle=0
  function move(state,age,dt,reduced,visible){
    const speed=side>0&&state.power?state.wiper:0
    const auto=age>1.16&&age<5.24
    if(reduced)phase=(age>0||speed)?.21:0
    else if(speed||auto)phase=(phase+dt/(speed===2?.94:1.55))%1
    else if(phase){
      phase+=dt/1.55
      if(phase>=1)phase=0
    }
    angle=stroke*.5*(1-Math.cos(phase*Math.PI*2))
    if(angle===previous||!visible&&angle>0)return false
    cap.quaternion.setFromAxisAngle(axis,angle)
    for(const i of moving){
      pt.fromBufferAttribute(position,i).sub(pivot).applyQuaternion(cap.quaternion).add(pivot)
      out.position.setXYZ(i,pt.x,pt.y,pt.z)
      pt.fromBufferAttribute(normal,i).applyQuaternion(cap.quaternion)
      out.normal.setXYZ(i,pt.x,pt.y,pt.z)
    }
    out.position.needsUpdate=out.normal.needsUpdate=true
    previous=angle
    return true
  }
  return {cap,side,move,get angle(){return angle}}
}

// Screen-space rain would slide across the cabin with the camera. The two
// sprays live on the curved front panes and clear in spindle coordinates.
function spray(){
  return new T.ShaderMaterial({
    uniforms:{age:{value:0},swept:{value:new T.Vector2()}},
    transparent:true,depthWrite:false,side:T.DoubleSide,forceSinglePass:true,
    vertexShader:`
      varying vec3 pane;
      void main(){
        pane=(modelMatrix*vec4(position,1.)).xyz;
        vec3 p=pane+vec3(.002,-sign(pane.y)*.001,-.002);
        gl_Position=projectionMatrix*viewMatrix*vec4(p,1.);
      }`,
    fragmentShader:`
      varying vec3 pane;
      uniform float age;
      uniform vec2 swept;
      vec3 seed(vec2 p){
        vec3 h=fract(p.xyx*vec3(.1031,.103,.0973));
        h+=dot(h,h.yzx+33.33);
        return fract((h.xxy+h.yzz)*h.zyx);
      }
      vec4 drops(vec2 p,float width,float time){
        vec3 h=seed(floor(p));
        vec2 d=fract(p)-(.22+.56*h.xy);
        float r=.031+.151*h.z*h.z;
        d.x*=1.+.14*h.y;
        d.x+=.016*sin(.85*time+11.*h.y);
        d.y*=.94-.22*h.x;
        d.x+=.12*d.y*(h.x-.5);
        float len=length(d);
        float mask=1.-smoothstep(r-width,r+width,len);
        vec2 n=d/max(.01,r);
        float edge=smoothstep(.60,.99,len/r);
        vec2 l=n-vec2(-.33,.53);
        float highlight=exp2(-46.*dot(l,l));
        float sky=1.-smoothstep(-.53,-.01,n.y);
        vec3 c=mix(vec3(.014,.02,.032),vec3(.39,.50,.63),sky);
        c+=vec3(.7,.74,.74)*exp2(-54.*(n.y+.58)*(n.y+.58));
        c*=1.-edge*.89;
        c+=highlight*vec3(2.74,2.6,2.45);
        return vec4(c,mask*(.38+.32*edge+.18*highlight));
      }
      void main(){
        vec3 rel=vec3(pane.x,abs(pane.y),pane.z)-vec3(2.59,1.479,6.56544);
        vec2 arm=vec2(dot(rel,vec3(-.2842,-.9328,.2217)),dot(rel,vec3(.6921,-.0396,.7207)));
        float r=length(arm);
        float arc=atan(arm.y,arm.x)-((.30778*r-1.00515)*r+.73055);
        float edge=pane.y<0.?swept.x:swept.y;
        float cleared=smoothstep(-.003,.009,edge+.028-arc)*smoothstep(.78,.82,r);
        vec2 p=vec2(abs(pane.y),pane.z-7.);
        float splash=length((p-vec2(.45,-.04))*vec2(1.36,2.41));
        vec2 uv=(p+vec2(.0,(.004+.0038*age)*age))/.025;
        float px=max(.004,.55*length(fwidth(uv)));
        float first=smoothstep(.06,.68,age-.47*splash);
        float second=smoothstep(2.77,3.28,age-.38*splash);
        float reach=max(first*(age<2.77?1.:smoothstep(.27,.31,arc)),second);
        float wet=reach*(1.-smoothstep(.39,1.,splash))*(1.-smoothstep(4.05,6.65,age));
        wet*=smoothstep(.017,.046,arc)*(1.-.97*cleared);
        if(wet<.004||abs(pane.y)>.875)discard;
        vec4 a=drops(uv,px,age);
        vec4 b=drops(p*94.+vec2(37.,.57*age),px*2.35,age);
        vec4 film=mix(a,b,step(a.a,b.a));
        float mist=wet*(1.-smoothstep(.39,1.45,age)+second*(1.-smoothstep(3.,4.22,age)))*.12;
        gl_FragColor=vec4(mix(film.rgb,vec3(.69,.76,.81),mist),wet*film.a+mist);
        #include <colorspace_fragment>
      }`
  })
}

export function windshield(stage,parts,localCopy,reduced){
  const heads=[],panes=new T.Group(),material=spray()
  const stock=parts.find(({mesh,name})=>name.includes('Centre post')&&mesh.geometry.attributes.finish)
  const seals=stock?[centreSeal(stock.mesh.material),sills(stock.mesh.material)]:[]
  for(const trim of seals)stage.scene.add(trim)
  for(const {mesh,name} of parts){
    if(name.includes('Windshield • fasteners and wiper linkage')){
      const w=drive(mesh,localCopy)
      if(!w)continue
      stage.scene.add(w.cap)
      heads.push(w)
    }else if(name.includes('Windshield • laminated panes')){
      const pane=new T.Mesh(mesh.geometry,material)
      pane.applyMatrix4(mesh.matrixWorld)
      pane.renderOrder=10
      panes.add(pane)
    }
  }
  panes.visible=false
  stage.scene.add(panes)
  const frustum=new T.Frustum(),matrix=new T.Matrix4(),cam=stage.live
  const front=new T.Box3(v(1.82,-1.3,6.67),v(2.72,1.3,7.35))
  const {age,swept}=material.uniforms
  function animate(s,dt){
    const t=s.wash>0?reduced?1:washDuration-s.wash:-1
    if(t<0&&age.value<0&&!(s.power&&s.wiper)&&heads.every(w=>!w.angle))return false
    // Continue the drive out of frame. Skip vertex uploads and redraws
    // when the user has turned to the overhead or console.
    const visible=frustum.setFromProjectionMatrix(matrix.multiplyMatrices(
      cam.projectionMatrix,cam.matrixWorldInverse)).intersectsBox(front)
    let dirty=t!==age.value
    if(t<age.value||t>=2.77&&age.value<2.77)swept.value.set(0,0)
    panes.visible=t>=0
    age.value=t
    for(const w of heads){
      if(w.move(s,t,dt,reduced,visible))dirty=true
      const axis=w.side<0?'x':'y'
      if(t>0)swept.value[axis]=Math.max(swept.value[axis],w.angle)
    }
    return dirty&&visible
  }
  return {animate,dispose(){
    panes.removeFromParent()
    for(const trim of seals){
      trim.removeFromParent()
      trim.geometry.dispose()
    }
    material.dispose()
    for(const w of heads){
      w.cap.removeFromParent()
      w.cap.geometry.dispose()
    }
  }}
}
