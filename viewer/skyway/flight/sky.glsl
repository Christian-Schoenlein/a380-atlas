varying vec2 corner;
uniform sampler2D earth,closer;
uniform highp sampler3D vapor;
uniform mat4 sensor;
uniform mat3 axes;
uniform float time,dusk,density;
uniform vec3 origin;
// SOLAR

// The brightness of the cloud tops carries the small curls and shafts of
// light. Only that channel needs the full 8192-sample circumference.
uniform sampler2D sky1,sky2,sky3;
uniform vec3 arrival;
vec3 slice(float index,vec2 at,vec2 dx,vec2 dy,vec3 base){
  if(index<.5)return textureGrad(closer,at,dx,dy).rgb;
  float full;
  if(index<1.5)full=textureGrad(sky1,at,dx,dy).r;
  else if(index<2.5)full=textureGrad(sky2,at,dx,dy).r;
  else full=textureGrad(sky3,at,dx,dy).r;
  return base+(full-dot(base,vec3(.299,.587,.114)));
}
float weight(float index){
  if(index<.5)return 1.;
  if(index<1.5)return arrival.x;
  if(index<2.5)return arrival.y;
  return arrival.z;
}
vec3 skyDetail(vec3 base,vec2 st,vec2 dx,vec2 dy){
  vec2 full=st*vec2(8192.,4096.);
  float y=full.y-1712.;
  float lat=smoothstep(.0,92.,min(y,2112.-y));
  if(lat<=0.)return base;
  float x=mod(full.x-5344.,8192.);
  float cell=floor(x/2048.);
  float u=x-2048.*cell;
  const vec2 dims=vec2(2240.,2112.);
  vec2 dxTex=dx*vec2(8192.,4096.)/dims,dyTex=dy*vec2(8192.,4096.)/dims;
  float w=weight(cell);
  vec3 detail=base;
  if(w>0.)detail=mix(base,slice(cell,vec2(u+96.,y)/dims,dxTex,dyTex,base),w);
  if(min(u,2048.-u)<84.){
    float side=u<84.?-1.:1.;
    float neighbor=mod(cell+side,4.);
    float next=weight(neighbor);
    vec3 v=base;
    if(next>0.)v=mix(base,slice(neighbor,vec2(u+96.-side*2048.,y)/dims,dxTex,dyTex,base),next);
    detail=mix(detail,v,1.-smoothstep(-84.,84.,min(u,2048.-u)));
  }
  return mix(base,detail,lat);
}

// Project the moving eye onto the distant cloud deck. The angular speed
// increases towards the near field. The solar disc remains at infinity.
vec3 cloudSphere(vec3 ray,float travel){
  float distanceFactor=max(.0,-ray.z-.038);
  vec3 d=normalize(ray+vec3(-travel,.026*travel,0.)*distanceFactor);
  vec2 st=vec2(.5-atan(d.y,d.x)*.15915494309,acos(clamp(d.z,-1.,1.))*.31830988618);
  vec2 dx=dFdx(st),dy=dFdy(st);
  dx.x-=floor(dx.x+.5);dy.x-=floor(dy.x+.5);
  vec3 sky=textureGrad(earth,st,dx,dy).rgb;
  return skyDetail(sky,st,dx,dy);
}
// Trace a thinner bank of scud through the lower part of the near field.
// Coordinates are world-space, so the haze moves in parallax on a bank.
vec3 mist(vec3 color,vec3 ray){
  float below=-ray.z;
  if(below<.13||density<.001)return color;
  float opacity=0.;float light=0.;
  float eyeHeight=245.+origin.z;
  vec3 eye=vec3(origin.x-time*50.,origin.y,eyeHeight);
  for(int j=0;j<4;j++){
    float slice=(float(j)-1.5)*27.;
    float depth=(eyeHeight-slice)/below;
    vec3 p=eye+depth*ray;
    vec3 addr=p*vec3(.000039,.000054,.00021)+vec3(.7,.19,.3);
    float a=texture(vapor,addr).r;
    float b=texture(vapor,addr*2.7+.5).r;
    float c=texture(vapor,addr*7.6).r;
    float optical=a*.60+b*.26+c*.14;
    float puff=smoothstep(.486,.748,optical);
    opacity+=puff;
    light+=(a-.5)*puff;
  }
  float k=density*smoothstep(.13,.74,below);
  float veil=(1.-exp(-opacity*.115))*k;
  vec3 tone=vec3(.938,.935,.981)+light*.097;
#ifdef SKY_CLOCK
  tone*=mix(vec3(1.),veilColor,climate.x);
  veil*=1.-climate.x*(.47*climate.y+.71*climate.z);
#endif
  return mix(color,tone,veil);
}
void main(){
  vec3 ray=normalize(axes*(sensor*vec4(corner,0.,1.)).xyz);
#ifdef SKY_CLOCK
  if(probe){
    float u=-corner.x*3.14159265,v=-corner.y*1.57079633;
    ray=vec3(cos(u)*cos(v),sin(u)*cos(v),sin(v));
  }
#endif
  float phase=fract(time/54.+.5)-.5;
  float s=phase*1.41;
  float pan=smoothstep(.2,.5,abs(phase));
  vec3 sky=vec3(0.);
#ifdef SKY_CLOCK
  if(climate.x<.99999&&!probe)
#endif
  {
    sky=cloudSphere(ray,s);
    if(pan>.0001)sky=mix(sky,cloudSphere(ray,s-sign(phase)*.705),pan);
  }
#ifdef SKY_CLOCK
  vec3 current=solarSphere(ray,s,phase,pan);
  if(probe){gl_FragColor=vec4(current,1.);return;}
  sky=mix(sky,current,climate.x);
#endif
  vec3 scatter=mist(sky,ray);
#ifdef SKY_CLOCK
  scatter=cloudBreak(scatter,ray);
#endif
  vec3 navy=mix(vec3(.032,.070,.126),vec3(.098,.164,.251),1.-smoothstep(-.8,.85,corner.y));
  vec3 finalColor=mix(scatter,navy,dusk);
#ifdef SKY_CLOCK
  // Dither the dark gradients at the final display precision.
  finalColor+=climate.x*(skyHash(gl_FragCoord.xy)-.5)/255.;
#endif
  gl_FragColor=vec4(finalColor,1.);
}
