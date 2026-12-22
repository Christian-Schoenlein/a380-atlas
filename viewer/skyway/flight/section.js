import * as T from 'three'
import {pose} from './director.js'
import {outlines} from './outlines.js'
import {flippedArtwork} from './print.js'

const {lerp:mix,smoothstep:step,smootherstep:ease}=T.MathUtils
const station=28.88

async function plateImage(signal){
  const response=await fetch('story/station.webp',{signal})
  if(!response.ok)throw Error('Station image unavailable')
  return flippedArtwork(await response.blob(),signal)
}

// A camera move through the actual cross sections. The cut at the seat
// includes the texture of the corresponding slice of the Blender model.
export async function section(signal){
  const [lines,map]=await Promise.all([
    outlines(signal),plateImage(signal)
  ])
  map.anisotropy=4
  const scene=new T.Scene(),camera=new T.PerspectiveCamera()
  const ticket=document.createElement('canvas')
  ticket.width=288
  ticket.height=128
  const ctx=ticket.getContext('2d')
  ctx.font='600 106px Helvetica, Arial, sans-serif'
  ctx.textAlign='center'
  ctx.fillStyle='white'
  ctx.fillText('71A',144,102)
  const label=new T.CanvasTexture(ticket)
  const u={wave:{value:0},isolated:{value:0},strength:{value:1},height:{value:1},
    scan:{value:map},mixIn:{value:0},focus:{value:0},ratio:{value:1},time:{value:0},
    ticket:{value:label},tag:{value:new T.Vector2()}}
  const shader=new T.ShaderMaterial({transparent:true,depthWrite:false,depthTest:false,
    uniforms:u,blending:T.AdditiveBlending,vertexShader:`
      attribute float family;
      uniform float wave,isolated,strength,height,mixIn,focus;
      varying vec4 v;
      void main(){
        vec3 p=position*vec3(1.,-1.,1.)/750.+vec3(36.,0.,0.);
        float chosen=1.-step(.002,abs(p.x-28.88));
        float pulse=exp(-abs(p.x-wave)*.78);
        float front=1.-smoothstep(1.,4.,p.x-wave);
        float hull=1.-step(.5,family);
        float lift=step(3.5,family)*(1.-step(6.5,family));
        float seats=step(7.5,family);
        vec3 color=mix(vec3(.29,.50,.70),vec3(.48,.75,.98),.5*(hull+lift));
        color=mix(color,vec3(.61,.86,1.),seats);
        float weight=.078+.195*hull+.38*lift+.04*seats;
        float luminous=weight*mix(.07,1.,front)+pulse*.34+smoothstep(.72,1.,pulse)*.49;
        color=mix(color,vec3(.94,.97,1.),pulse);
        color=mix(color,vec3(.74,.87,1.),isolated*chosen);
        luminous=mix(luminous,chosen*.72,isolated)*mix(1.,.04,mixIn);
        float take=chosen*step(8.5,family)*focus;
        color=mix(color,vec3(.73,.945,1.),take);
        v=vec4(color,min(1.,(luminous+take*.63)*height)*strength);
        if(v.a<.004){gl_Position=vec4(3.,3.,3.,1.);return;}
        gl_Position=projectionMatrix*viewMatrix*vec4(p,1.);
      }`,fragmentShader:`varying vec4 v;void main(){gl_FragColor=v;}`})
  const wire=new T.LineSegments(lines,shader)
  const plate=new T.Mesh(new T.PlaneGeometry(11.2,11.2),new T.ShaderMaterial({
    uniforms:u,transparent:true,depthWrite:false,depthTest:false,
    vertexShader:`varying vec2 p;
      void main(){
        p=uv; gl_Position=projectionMatrix*viewMatrix*vec4(28.88,-position.x,position.y+5.42,1.);
      }`,
    fragmentShader:`varying vec2 p;uniform sampler2D scan;uniform float mixIn;
      void main(){
        vec4 m=texture2D(scan,p);m.rgb=mix(m.rgb,vec3(.14,.46,.91),.24*(1.-mixIn));
        m.a*=mixIn*(1.-smoothstep(.31,.5,abs(p.x-.5)));
        gl_FragColor=m;
      }`}))
  const background=new T.Mesh(new T.PlaneGeometry(2,2),new T.ShaderMaterial({
    depthWrite:false,depthTest:false,
    vertexShader:`varying vec2 p;void main(){p=uv;gl_Position=vec4(position.xy,0.,1.);}`,
    fragmentShader:`varying vec2 p;
      void main(){
        float n=1.-smoothstep(0.,.79,length(p-.5));
        gl_FragColor=vec4(mix(vec3(.009,.025,.052),vec3(.046,.115,.213),n*.86),1.);
      }`}))
  const marker=new T.Mesh(new T.PlaneGeometry(2,2),new T.ShaderMaterial({
    uniforms:u,transparent:true,depthWrite:false,depthTest:false,
    vertexShader:background.material.vertexShader,
    fragmentShader:`varying vec2 p;
      uniform vec2 tag;
      uniform sampler2D ticket;
      uniform float time,ratio;
      void main(){
        vec2 d=(p-tag)*vec2(ratio,1.);
        float ring=mix(.026,.06,smoothstep(4.16,4.61,time))*(1.-smoothstep(4.52,5.08,time));
        float r=length(d);
        float circle=(1.-smoothstep(.00091,.0022,abs(r-ring)))*.85;
        float pip=1.-smoothstep(.006,.008,r);
        vec2 off=d-vec2(0.,.109);
        vec2 uv=off*vec2(1.,2.25)/clamp(ratio*.056,.084,.144)+.5;
        float text=texture2D(ticket,uv).a;
        float ink=max(max(circle,pip),text);
        float opacity=smoothstep(4.09,4.37,time)*(1.-smoothstep(5.11,5.24,time));
        float shade=exp(-length(off)*18.)*.94;
        gl_FragColor=vec4(vec3(.91,.967,1.)*smoothstep(.0,.8,ink),max(ink,shade)*opacity);
      }`}))
  for(const [i,obj] of [background,plate,wire,marker].entries()){
    obj.frustumCulled=false
    obj.renderOrder=i
    scene.add(obj)
  }
  const seat=new T.Vector3()
  function draw(renderer,t,aspect){
    const vertical=aspect<1
    camera.aspect=aspect
    const expand=ease(t,-.69,1.76),spin=step(t,-.93,2.4),rotate=ease(t,1.84,3.98)
    const zoom=ease(t,2.1,4),lock=step(t,3.53,4.48),push=step(t,4.11,5.63)
    const x=mix(mix(4,33.52,expand),station,zoom),y=-push*3.48-(vertical?.625*step(t,3.54,4.52):0)
    const z=6.65+.98*expand-.92*zoom-1.16*push
    const yaw=3.10+1.14*spin-1.0984*rotate+(.61*step(t,1.52,3.54)-.54*step(t,.36,2.93))*(1-rotate)
    const width=Math.exp(mix(mix(Math.log(4.15),Math.log(vertical?91:111),expand),Math.log(vertical?9.7:20.9),zoom)-push*1.52)
    pose(camera,{aim:[x,y,z],width:width*Math.max(1,aspect/2.1),distance:Math.max(82,width*2.35),
      alt:.085+.57*expand-.655*rotate-.19*step(t,1.37,2.87)*(1-rotate),yaw,
      bank:.11-.23*spin+.12*rotate+(vertical?-.455*(expand-zoom):0)})
    u.height.value=Math.sqrt(renderer.domElement.height/900)
    u.strength.value=(1-.46*(expand-zoom))*(vertical?(.56+.44*lock):1)
    u.wave.value=mix(mix(3.62,74,step(t,-.32,2.01)),station,ease(t,1.97,3.57))
    u.isolated.value=step(t,2.91,3.81)
    u.mixIn.value=lock
    u.focus.value=step(t,4.12,4.78)
    marker.visible=t>4.09&&t<5.24
    if(marker.visible){
      seat.set(station,-2.903,5.726).project(camera)
      u.tag.value.set(.5+.5*seat.x,.5+.5*seat.y)
      u.ratio.value=aspect
      u.time.value=t
    }
    renderer.render(scene,camera)
    return renderer.info.render
  }
  return {scene,draw,dispose(){
    for(const obj of scene.children){obj.geometry.dispose();obj.material.dispose()}
    map.dispose()
    label.dispose()
  }}
}
