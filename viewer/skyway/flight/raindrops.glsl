uniform vec2 glassSize;
uniform vec4 weather;
varying vec2 uvLocal;
uniform sampler2D before;
uniform highp sampler3D vapor;
uniform float side,amount,seconds;

vec3 beadHash(vec2 q){
  vec3 b=fract(q.xyx*vec3(.11369,.13787,.11551));
  b+=dot(b,b.yzx+19.19);
  return fract((b.xxy+b.yxx)*b.zyx);
}
// XY are the refracting slope of a bead, Z is coverage. The water film
// trails behind its leading edge while the faster drops slide over it.
vec3 wet(vec2 p,float scale,float speed,float stretch,float density){
  vec2 uv=p*vec2(scale*.53,scale);
  uv.x-=seconds*speed;
  vec2 ix=floor(uv);
  vec3 key=beadHash(ix);
  if(key.y>density+.04)return vec3(0.);
  vec2 local=fract(uv)-(.218+key.xz*.54);
  float age=seconds*speed*.67+key.z*100.2;
  float rolling=sin(age);
  local.x-=.081*rolling;
  float radius=mix(.023,.149,pow(key.x,1.3));
  vec2 q=local*vec2(stretch+rolling*.14,1.)/radius;
  float tip=1.-.19*smoothstep(-1.,1.,-q.x);
  q.y/=tip;
  if(dot(q,q)>16.)return vec3(0.);
  float r=length(q);
  float focus=clamp(.19+.0018*scale,.19,.59);
  float cover=1.-smoothstep(.76-focus*.5,1.03+focus,r);
  float soft=cover*.87;
  float tail=(1.-smoothstep(.0,.13+.05*key.x,abs(q.y-.018*sin(q.x*4.+key.z*23.))))*
    smoothstep(.7,1.69,-q.x)*(1.-smoothstep(1.7,3.8,-q.x))*smoothstep(.36,.79,key.x);
  float field=soft+.284*tail;
  vec2 offset=q*vec2(.6,1.);
  offset+=q*dot(q,q)*.18;
  return vec3(offset*soft,field)*(1.-smoothstep(density-.04,density+.04,key.y));
}
void main(){
  vec2 uv=gl_FragCoord.xy/glassSize;
  vec2 p=uvLocal;
  p.y+=p.x*(.112+.04*cos(32.*p.y))+.00076*sin(128.*p.x+50.*p.y);
  float space=textureLod(vapor,vec3(p*.32,.412),0.).x;
  float coverage=.17+.79*smoothstep(.21,.694,space);
  vec3 a=wet(p,56.,.064,1.46,coverage*.67);
  vec3 b=wet(p+.76,119.,.18,1.6,coverage);
  vec3 c=wet(p+.44,236.,.156,1.86,coverage*.83);
  vec3 k=wet(p+.265,96.,4.7,.98,coverage*.317);
  vec3 w=wet(p+.618,132.,9.1,.894,coverage*.274);
  vec3 g=a+b*.95+c*.73+k+w*.76;
  float shadow=clamp(g.z,0.,1.);
  if(shadow<.009){
    gl_FragColor=vec4(0.);
    return;
  }
  vec2 q=g.xy*vec2(side,1.);
  // Measure deflection in pixels so rotating a phone preserves the lens shape.
  vec2 bend=q*(min(glassSize.x,glassSize.y)/glassSize);
  vec3 sampleA=texture2D(before,uv-bend*vec2(.131,.142)).rgb;
  vec3 sampleB=texture2D(before,uv-bend*vec2(.245,.217)).rgb;
  vec2 d=q+vec2(.18,.34),h=q-vec2(.184,.435);
  vec3 refractCol=mix(sampleA,sampleB,.45)*.87;
  refractCol*=1.-min(.47,length(q)*.61);
  // Match a bead's specular image to the light outside. In a storm
  // the catchlight follows the same isolated flash as the wing and rim.
  vec3 rim=vec3(.782,.854,1.)*pow(max(0.,q.y+.1),2.)*.43;
  vec3 tip=vec3(1.,.945,.84)*(.87*exp(-dot(d,d)*59.)+.49*exp(-dot(h,h)*51.));
  vec3 storm=vec3(.686,.823,1.)*(.62-.532*weather.z+1.24*weather.w);
  refractCol+=(rim+tip)*mix(vec3(1.),storm,weather.y);
  gl_FragColor=vec4(refractCol,shadow*.84*amount);
}
