import * as T from 'three'

// A periodic volume in world coordinates. Project both ends of each ice
// streak in the passing storm, then widen to a subpixel in clip space.
export function crystals(touch){
  const count=touch?5200:10600
  let seed=77125
  const offsets=new Float32Array(count*3)
  for(let i=0;i<offsets.length;i++){
    seed=(Math.imul(seed,1664525)+1013904223)>>>0
    offsets[i]=seed/4294967296
  }
  const geo=new T.InstancedBufferGeometry()
  geo.setAttribute('position',new T.Float32BufferAttribute([-1,-1,0,1,-1,0,-1,1,0,1,1,0],3))
  geo.setAttribute('start',new T.InstancedBufferAttribute(offsets,3))
  geo.setIndex([0,1,2,2,1,3])
  geo.instanceCount=count
  const uniforms={time:{value:0},wet:{value:0},pixels:{value:new T.Vector2(1,1)},tint:{value:new T.Vector3()}}
  const mat=new T.ShaderMaterial({transparent:true,blending:T.AdditiveBlending,depthWrite:false,
    side:T.DoubleSide,toneMapped:false,uniforms,
    vertexShader:`
      uniform float time,wet;
      uniform vec2 pixels;
      attribute vec3 start;
      varying vec2 uvDrop;
      varying float strength;
      void main(){
        float key=fract(dot(start,vec3(731.,19.91,67.63)));
        vec3 velocity=vec3(1.,-.034,-.087-.072*key);
        vec3 size=vec3(288.,232.,208.);
        vec3 travel=velocity*time*(61.+16.*key);
        vec3 point=(fract(start+(travel-cameraPosition)/size)-.5)*size;
        float range=length(point);
        float envelope=smoothstep(12.,32.,range)*(1.-smoothstep(68.,108.,range));
        vec4 a=projectionMatrix*viewMatrix*vec4(point+cameraPosition,1.);
        vec4 axis=projectionMatrix*viewMatrix*vec4(velocity,0.);
        vec2 len=axis.xy*a.w-a.xy*axis.w;
        vec2 across=normalize(vec2(-len.y,len.x)*pixels.yx+1e-8);
        vec4 clip=a+axis*position.x*(.24+key*1.22);
        clip.xy+=across*position.y*(.62+key*.69)*clip.w/pixels;
        gl_Position=clip;
        strength=wet*envelope*(.015+.138*key*key);
        uvDrop=position.xy;
      }`,
    fragmentShader:`
      varying vec2 uvDrop;
      varying float strength;
      uniform vec3 tint;
      void main(){
        float tip=1.-abs(uvDrop.x);
        float fade=1.-uvDrop.y*uvDrop.y;
        gl_FragColor=vec4(tint,strength*tip*fade*fade);
      }`})
  mat.forceSinglePass=true
  const mesh=new T.Mesh(geo,mat)
  mesh.frustumCulled=mesh.visible=false
  mesh.renderOrder=12
  function update(time,weather,master,canvas,rain=0){
    const wet=(weather.x*weather.y+rain)*master
    mesh.visible=wet>.002
    if(!mesh.visible)return
    uniforms.time.value=time
    uniforms.wet.value=wet*(.75+.23*Math.sin(time*1.8)+.09*Math.sin(time*3.48))
    uniforms.pixels.value.set(canvas.width,canvas.height)
    uniforms.tint.value.set(.80,.884,1).multiplyScalar(1-.27*weather.z+1.6*weather.w)
  }
  return {mesh,update,dispose(){mesh.removeFromParent();geo.dispose();mat.dispose()}}
}

// A small forward-scattering halo for each physical window. Reuse the
// measured frame centres and only add it on the outward side of the glass.
export function windowGlow(air){
  const geo=new T.BufferGeometry()
  const centers=new T.BufferAttribute(air.panes.positions,3)
  geo.setAttribute('position',centers)
  const uniforms={
    pixels:{value:1},lit:{value:0},
    edge:air.surface.edge,side:air.surface.side,opened:air.surface.opened
  }
  const mat=new T.ShaderMaterial({transparent:true,blending:T.AdditiveBlending,depthWrite:false,toneMapped:false,
    uniforms,
    vertexShader:`
      uniform float edge,side,opened,pixels,lit;
      varying float intensity;
      void main(){
        vec4 p=modelViewMatrix*vec4(position,1.);
        float outward=dot(normalize(cameraPosition-position),vec3(0.,sign(position.y),0.));
        float angle=smoothstep(.02,.84,outward);
        float covered=position.x>edge&&side*position.y>0.?opened:0.;
        float shade=.48+.52*fract(17.516*position.x+1.75*position.z);
        p.z+=.13;
        gl_Position=projectionMatrix*p;
        float radius=pixels*abs(projectionMatrix[1].y)/max(1.,-p.z);
        gl_PointSize=clamp(1.09*radius,3.,98.);
        intensity=lit*angle*shade*(1.-covered)*smoothstep(0.,7.,radius);
      }`,
    fragmentShader:`
      varying float intensity;
      void main(){
        vec2 p=gl_PointCoord-.5;
        float rr=dot(p,p);
        float glow=.052*exp(-rr*21.)+.29*exp(-rr*140.);
        gl_FragColor=vec4(vec3(1.,.693,.37)*intensity*glow,1.);
      }`})
  const mesh=new T.Points(geo,mat)
  mesh.visible=mesh.frustumCulled=false
  mesh.renderOrder=11
  let version=-1
  function update(value,height){
    mesh.visible=value>.002&&air.panes.version>0
    if(!mesh.visible)return
    if(version!==air.panes.version){
      centers.needsUpdate=true
      version=air.panes.version
    }
    uniforms.lit.value=value
    uniforms.pixels.value=height
  }
  return {mesh,update,dispose(){mesh.removeFromParent();geo.dispose();mat.dispose()}}
}
