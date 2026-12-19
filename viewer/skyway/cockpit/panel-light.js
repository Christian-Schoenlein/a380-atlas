import * as T from 'three'
import {controls,glare,overhead,pedestal} from './layout.js'

// The static paraboloid maps locate the hardware at its rest position.
// Under a close lens their texels are wider than a moving switch stalk.
// Keep the baked room light and its reflections but replace that part of
// the contact shadow with penumbras that follow the actual moving tips.
function penumbras(){
  const pos=[],shape=[],edges=[],uv=[],index=[],moving=[]
  const local=new T.Vector3(),world=new T.Vector3()
  function imprint(p,x,y,z,w,h,r,blur,opacity,move){
    const start=pos.length/3
    for(const [a,b] of [[-1,-1],[1,-1],[1,1],[-1,1]]){
      const u=a*(w+blur),v=b*(h+blur)
      pos.push(...p(x+u,y+v,z).toArray())
      uv.push(u,v)
      shape.push(w,h,r)
      edges.push(blur,opacity)
    }
    for(const n of [0,1,2,0,2,3])index.push(start+n)
    if(move){
      const matrix=p.matrix.clone().invert()
      moving.push(position=>{
        local.copy(move.at).applyMatrix4(matrix).multiplyScalar(1000)
        const height=Math.max(0,local.z-z)
        const u=(local.x-x)*.84+height*x/670
        const v=(local.y-y)*.85+height*(y+145)/750
        for(let i=start;i<start+4;i++){
          world.set(pos[i*3],pos[i*3+1],pos[i*3+2])
          world.addScaledVector(p.u,u*.001).addScaledVector(p.v,v*.001)
          position.setXYZ(i,world.x,world.y,world.z)
        }
      })
    }
  }
  for(const item of controls){
    const {p,x,y,kind,height,id}=item
    if(kind==='toggle'){
      imprint(p,x,y,.13,6.1,6.1,6,3,.44)
      imprint(p,x,y,.13,4.6,6,4.6,8.7,.32,item)
    }else if(kind==='dial'){
      if(id==='mode'){
        imprint(p,x,y,2.2,24,24,24,5.6,.59)
        imprint(p,x+2,y+5,2.2,23,23,22,12,.42)
      }else{
        const ois=item.view==='ois'
        const r=ois?8.6:p===glare?(item.view==='fcu'?18.3:12.4):12
        imprint(p,x,y,ois?1.13:.13,r,r,r,3.8,.46)
        imprint(p,x+x/58,y+(p===glare?-4:(y+145)/70),ois?1.13:.13,r*.9,r*.9,r*.9,8,.35)
      }
    }else if(kind==='key'){
      if(p===overhead||p===glare){
        imprint(p,x+x/110,y+(y+145)/117,.13,11.1,(height||16)/2+.7,2.3,4.2,.43)
      }else if(item.view==='ecam')imprint(p,x,y-1.6,.13,12.7,8.6,2.6,3.2,.36)
    }else if(/^eng[1-4]$/.test(id)){
      // The master gates sit 2.5 mm above the console.
      imprint(p,x,y,2.62,9.3,11.5,4,8,.47,item)
    }
  }
  imprint(overhead,128,352,.13,59,51.25,4,2.9,.45)
  for(const x of [-75,-25,25,75])imprint(pedestal,x,4,.13,22.4,32.5,2.2,3.5,.4)
  const geometry=new T.BufferGeometry()
  const position=new T.Float32BufferAttribute(pos,3).setUsage(T.DynamicDrawUsage)
  geometry.setAttribute('position',position)
  geometry.setAttribute('uv',new T.Float32BufferAttribute(uv,2))
  geometry.setAttribute('shape',new T.Float32BufferAttribute(shape,3))
  geometry.setAttribute('edges',new T.Float32BufferAttribute(edges,2))
  geometry.setIndex(index)
  const material=new T.ShaderMaterial({
    transparent:true,depthWrite:false,
    vertexShader:`
      attribute vec3 shape;
      attribute vec2 edges;
      varying vec3 rect;
      varying vec4 falloff;
      void main(){
        rect=shape;
        falloff=vec4(uv,edges);
        gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
      }`,
    fragmentShader:`
      varying vec3 rect;
      varying vec4 falloff;
      void main(){
        vec2 q=abs(falloff.xy)-rect.xy+rect.z;
        float dist=length(max(q,0.))+min(0.,max(q.x,q.y))-rect.z;
        float a=falloff.w*(1.-smoothstep(-falloff.z,falloff.z,dist));
        gl_FragColor=vec4(.001,.002,.005,a);
      }`
  })
  const mesh=new T.Mesh(geometry,material)
  mesh.name='Cockpit · soft panel shadows'
  function place(){
    for(const fn of moving)fn(position)
    position.needsUpdate=true
  }
  return {mesh,place}
}

// Keep the sky and apron independent of the lights inside the aircraft.
// Lighting values belong to the inspector. Restore them on cockpit exit.
export function panelLight(stage){
  const u=stage.radiance.cabin.u
  const {mesh,place}=penumbras()
  stage.scene.add(mesh)
  const gain=u.cabinGain.value,shadows=u.flightOptions.value.y
  const lights=u.flightRadiance.value,source=lights.slice()
  u.flightOptions.value.y=shadows*.08
  let level=-1
  function update(s,dt,snap,changed){
    if(changed)place()
    const target=!s.power?.55:s.storm?2.16:.71+.82*s.flood+(s.dome?.43*s.domeLevel:0)
    if(level===target)return false
    level=snap||level<0||Math.abs(level-target)<.002?target:
      T.MathUtils.lerp(level,target,1-Math.exp(-dt*7))
    u.cabinGain.value=gain*level
    const incandescent=level-1
    for(let i=0;i<lights.length;i++){
      const channel=i%3
      lights[i]=source[i]*(1+incandescent*(channel===0?1.54:channel===1?1.2:.81))
    }
    return true
  }
  return {update,dispose(){
    mesh.removeFromParent()
    mesh.geometry.dispose()
    mesh.material.dispose()
    u.cabinGain.value=gain
    u.flightOptions.value.y=shadows
    lights.set(source)
  }}
}
