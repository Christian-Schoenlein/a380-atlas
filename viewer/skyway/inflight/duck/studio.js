import * as T from 'three'
import {boa} from './boa.js'
import {sculpt} from './form.js'

// Hot-stamp the small anniversary inscription onto the breast, following
// the mould. Draw the lettering and simplified crane at runtime.
function stamp(){
 const canvas=document.createElement('canvas')
 canvas.width=1024;canvas.height=384
 const c=canvas.getContext('2d')
 c.fillStyle=c.strokeStyle='#fff'
 c.lineWidth=7
 c.beginPath();c.arc(105,185,69,0,Math.PI*2);c.stroke()
 c.beginPath();c.moveTo(39,155);c.lineTo(68,158);c.lineTo(109,186)
 c.quadraticCurveTo(126,161,165,164)
 c.lineTo(173,171);c.quadraticCurveTo(149,173,143,180)
 c.lineTo(167,178);c.lineTo(169,185);c.lineTo(149,190);c.lineTo(164,193)
 c.lineTo(158,200);c.quadraticCurveTo(134,191,113,203);c.lineTo(60,166);c.closePath();c.fill()
 for(const [text,x,y,size] of [['20 years FCT',211,159,123],['Lufthansa',215,244,81],['First Class Terminal',215,325,76]]){
  c.font='bold '+size+'px Arial, sans-serif'
  c.fillText(text,x,y)
 }
 const map=new T.CanvasTexture(canvas)
 map.anisotropy=4
 return map
}
const vertexShader=`
 attribute float finish;
 varying float coat;
 varying vec3 p,n,eye;
 void main(){
  p=position;
  n=normalMatrix*normal;
  vec4 q=modelViewMatrix*vec4(p,1.);
  eye=-q.xyz;
  coat=finish;
  gl_Position=projectionMatrix*q;
 }`
const fragmentShader=`
 varying float coat;
 varying vec3 p,n,eye;
 uniform sampler2D stamp;
 float gaussian(vec3 a,vec3 b,float power){return exp2(power*(dot(a,normalize(b))-1.));}
 float strip(vec3 r,vec3 center,vec3 axis,float w,float h){
  vec3 c=normalize(center);
  vec3 x=normalize(cross(c,axis)),y=cross(x,c);
  vec2 q=vec2(dot(r,x)/w,dot(r,y)/h);
  return exp2(-dot(q*q,q*q))*smoothstep(.0,.56,dot(r,c));
 }
 float grain(vec3 p){
  p=fract(p*vec3(.1031,.11369,.13787));
  p+=dot(p,p.yzx+19.19);
  return fract((p.x+p.y)*p.z);
 }
 void main(){
  vec3 v=normalize(eye),N=normalize(n);
  if(dot(N,v)<0.)N=-N;
  vec3 r=reflect(-v,N);
  float edge=pow(1.-clamp(dot(N,v),0.,1.),3.);
  vec3 up=vec3(0.,1.,0.);
  float key=gaussian(N,vec3(-.72,.91,.74),2.18);
  float bounce=gaussian(N,vec3(.78,-.34,.66),3.);
  float rim=gaussian(r,vec3(1.,.51,-.82),9.);
  float soft=gaussian(r,vec3(-.734,1.,.52),9.);
  float box=strip(r,vec3(-.82,.81,.68),vec3(.24,1.,0.),.244,.449);
  float bar=strip(r,vec3(1.,.51,-.63),up,.196,.756);
  float fill=strip(r,vec3(1.,-.51,.36),up,.103,.51);
  float ink=0.;
  float fleck=(grain(floor(p*395.))-.5)*.032;
  vec3 warm=vec3(1.,.923,.754),cool=vec3(.626,.838,1.);
  vec3 c=vec3(.49,.495,.541)+warm*(.417*key+.117*bounce);
  c+=mix(vec3(.002,.008,.047),vec3(.054,.045,.038),N.y*.5+.5);
  c+=warm*(soft*.059+box*.045)+cool*(rim*.186+edge*.176+bar*.113);
  c+=fleck;
  c+=vec3(.062,.04,.019)*smoothstep(.0,.56,N.y);
  c-=max(c-.853,0.)*.594;
  if(coat<.5){
   vec3 q=p-vec3(0.,1.414,1.086);
   float under=exp2(-dot(q*q,vec3(9.,19.,8.)));
   float neck=exp2(-92.*(p.y-1.153)*(p.y-1.153))*smoothstep(-.56,.41,p.z);
   vec3 w=vec3(abs(p.x)-.786,p.y-.56,p.z+.163);
   float wing=exp2(-dot(w*w,vec3(44.,11.,2.74)));
   c*=1.-.189*under-.284*neck-.197*wing;
   c+=vec3(.078,.024,0.)*under;
   vec2 label=vec2(.5+p.x/.89,.5+(p.y-.445)/.327);
   ink=texture2D(stamp,label).a*step(.815,p.z);
  }
  if(coat<1.5)c*=mix(vec3(.443,.497,.642),vec3(1.),smoothstep(-.11,.284,p.y));
  if(coat>1.5&&coat<2.5||ink>.001){
   float sky=smoothstep(-.18,.34,r.y);
   float line=exp2(-22.*abs(r.y+.084));
   vec3 gold=mix(vec3(.54,.235,.048),vec3(.984,.692,.245),.231+.454*sky+.23*key);
   gold+=vec3(.169,.146,.069)*(bounce+.534*rim)-vec3(.17,.101,.042)*line;
   gold+=warm*(box*.381+soft*.261+fill*.41+bar*.651+edge*.216)+fleck;
   if(coat>1.5)c=gold;
   else c=mix(c,gold*vec3(.97,.939,.881),ink);
  }
  if(coat>2.5&&coat<3.5)c=vec3(.32,.147,.038)+.067*key;
  if(coat>3.5&&coat<4.5)c=c*vec3(1.,.992,.965)+.024;
  if(coat>4.5){
   c=vec3(.033,.039,.079)+vec3(.037,.045,.089)*key+cool*(.155*rim+.116*soft+.115*edge);
   c+=vec3(1.,.967,.913)*gaussian(r,vec3(-.71,.777,.92),67.)*1.41;
   c+=cool*(fill*.318+bar*.26+box*.15);
   vec2 mark=vec2((p.x-sign(p.x)*.269),p.y-1.763);
   c+=vec3(.995,.986,.929)*(1.-smoothstep(.01,.014,length(mark)));
  }
  gl_FragColor=vec4(c,1.);
 }`

export function studio(){
 const scene=new T.Scene(),duck=new T.Group()
 const label=stamp()
 const body=new T.Mesh(sculpt(),new T.ShaderMaterial({vertexShader,fragmentShader,uniforms:{stamp:{value:label}},side:T.DoubleSide}))
 duck.add(body,boa())
 const floor=new T.Mesh(new T.PlaneGeometry(4.2,4.2),new T.ShaderMaterial({
  transparent:true,depthWrite:false,
  vertexShader:'varying vec2 point;void main(){point=position.xy;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
  fragmentShader:`varying vec2 point;void main(){
   vec2 q=point*vec2(1.24,1.);
   float d=dot(q,q);
   float a=.83*exp2(-1.27*d*d)+.195*exp2(-1.62*d);
   gl_FragColor=vec4(.001,.008,.036,a);
  }`
 }))
 floor.rotation.x=-Math.PI*.5
 floor.position.y=-.011
 duck.add(floor)
 scene.add(duck)
 function dispose(){
  label.dispose()
  scene.traverse(m=>{m.geometry?.dispose();m.material?.dispose()})
 }
 return {scene,duck,dispose}
}
