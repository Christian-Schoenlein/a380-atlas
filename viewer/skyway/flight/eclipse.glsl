// Time-compressed contact, totality and egress, projected in angular space.
float dome(vec2 p,float width){return exp(-dot(p,p)/(width*width));}
float coronaTexture(vec2 a,float r){
  float side=a.y+.145*a.x;
  vec2 curl=a+vec2(a.y,-a.x)*(.17*side*log(max(r,.1))+.039*sin(7.*a.y+r*.32));
  vec3 q=vec3(curl,.003*r);
  float veil=textureLod(vapor,vec3(curl*.033,.307+.003*r),0.).x;
  float jet=textureLod(vapor,q*.194+.535,0.).x;
  float line=textureLod(vapor,q*.526+.14,0.).x;
  float threads=textureLod(vapor,q*1.173+.709,0.).x;
  float x=.12+veil*veil*1.67+.38*jet+.237*line+.15*threads;
  float rad=max(.0,r-1.);
  float feather=.55+.65*abs(a.x)+.31*sin(a.y*9.+a.x*4.);
  float luminance=.75*exp(-rad*2.7)+.391*exp(-rad*1.13)*feather+.093*exp(-rad*.472)*feather;
  return luminance*x*x;
}
vec3 movingShade(vec3 d,float distance){
  return sampleLayer(transport,coordsFor(normalize(d-vec3(distance,0.,0.)*max(0.,-d.z))));
}
vec3 skyEclipse(vec3 d,vec3 prev,vec3 chartLight){
  vec3 axis=normalize(vec3(eclipseSun.y,-eclipseSun.x,0.));
  vec3 top=cross(axis,eclipseSun);
  vec2 p=vec2(dot(d,axis),dot(d,top))/sunRadius;
  float r=length(p);
  vec2 dir=p/max(.0001,r);
  float f=ages.z*2.-1.;
  float phase=1.48*f*f*f;
  vec2 path=normalize(vec2(1.,-.286));
  vec2 center=phase*path+vec2(.004,.012);
  float m=length(p-center);
  float gap=length(center)-.067;
  float glow=smoothstep(-.006,.30,gap);
  float contact=exp(-pow(abs((gap-.007)*34.),1.25));
  float skyFlux=smoothstep(-.033,.344,gap);
  float horizon=exp(-abs(d.z+.041)*25.);
  float skyward=smoothstep(-.048,.121,d.z);
  float arc=pow(max(0.,dot(d,eclipseSun)),8.);
  float fade=1.-skyFlux;
  float twilight=exp(-abs(.029+d.z)*23.);
  vec3 night=mix(vec3(.128,.267,.394),vec3(.006,.026,.072),smoothstep(-.044,.056,d.z));
  night+=vec3(.58,.226,.059)*pow(twilight,3.8)*(.73+.24*arc);
  float run=fract(time/44.+.5)-.5;
  float pan=smoothstep(.205,.5,abs(run));
  float travel=run*.544;
  float following=travel-sign(run)*.272;
  vec3 clouds=movingShade(d,travel);
  if(pan>.0001)clouds=mix(clouds,movingShade(d,following),pan);
  vec3 slate=vec3(.031,.069,.14)+clouds.r*vec3(.193,.193,.22)+clouds.g*vec3(.066,.142,.241);
  slate+=vec3(.298,.138,.087)*pow(horizon,3.);
  night=mix(night,slate,smoothstep(.031,.058,-d.z));
  night+=chartLight*skyward*.92;
  // Distant sunset-lit cirrus survives the shadow as the disc closes.
  night+=vec3(.026,.017,.024)*clouds.r*skyward;
  vec3 lowDir=normalize(vec3(d.xy,2.77*d.z-.008));
  vec3 deep=movingShade(lowDir,travel*1.061);
  if(pan>.0001)deep=mix(deep,movingShade(lowDir,following*1.061),pan);
  float mist=smoothstep(.015,.038,-d.z);
  float veil=exp(-abs(d.z+.017)*96.);
  vec3 silhouette=vec3(.021,.036,.091)+vec3(.594,.378,.285)*deep.r*deep.r+vec3(.065,.144,.295)*deep.g;
  silhouette+=vec3(.594,.212,.049)*veil*(.32+.67*deep.r);
  night=mix(night,silhouette,mist);
  night+=vec3(.543,.171,.035)*veil*.72;
  float blueness=smoothstep(-.018,.12,d.z);
  vec3 day=mix(vec3(.922,.418,.191),vec3(.104,.19,.407),blueness);
  day+=vec3(.045,.044,.034)*deep.r;
  day=mix(day,vec3(.201,.207,.323)+vec3(.810,.394,.153)*deep.r+vec3(.282,.285,.353)*deep.g,mist);
  day=mix(day,prev*vec3(.98,.851,.75),.18);
  vec3 sky=mix(night,day,skyFlux);
  if(dot(d,eclipseSun)<.695)return sky;
  float halo=1.-smoothstep(.0,.73,length(eclipseSun-d));
  float aa=clamp(fwidth(r),.001,.083);
  float disc=1.-smoothstep(1.-aa*.63,1.+aa*.51,r);
  float lunar=1.067+(textureLod(vapor,vec3(dir*.392,.691),0.).r-.48)*.008;
  float shadowMoon=1.-smoothstep(lunar-aa*.53,lunar+aa*.65,m);
  if(r<17.){
    float angle=atan(p.y,p.x);
    float trellis=coronaTexture(dir,r);
    float bump=textureLod(vapor,vec3(dir*.339,.571),0.).r;
    float plumes=pow(clamp(.58*bump+.24+.28*sin(angle*11.)+.047*cos(angle*35.1),0.,1.),5.);
    float edge=exp(-abs(1.048-r)*(33.-17.*plumes));
    float limb=exp(-abs(1.-r)*13.);
    vec3 corona=vec3(.792,.893,1.)*(trellis*.68+.354*limb+.472*edge);
    corona+=vec3(1.,.069,.052)*(plumes*exp(-abs(r-1.08)*25.)+.102*edge);
    corona*=smoothstep(.0,.62,fade)*(1.-smoothstep(11.,17.,r));
    sky+=corona;
    sky=mix(sky,vec3(1.,.967,.86)*1.37,disc);
    vec3 surface=mix(vec3(.006,.011,.022),day,smoothstep(.03,.89,skyFlux));
    surface+=vec3(.023,.026,.031)*exp(-max(.0,1.067-m)*7.)*(1.-skyFlux);
    sky=mix(sky,surface,shadowMoon);
  }
  float shine=smoothstep(-.015,.042,gap);
  float radiant=.19*shine+.37*sqrt(glow);
  float glare=(1./(1.+r*r*.115)+.115/(1.+r*r*.011))*radiant;
  vec2 delta=p+normalize(center)*1.027;
  float spark=dome(delta,.126)*2.71+dome(delta,.36)*.94+dome(delta,1.03)*.275+dome(delta,2.4)*.098;
  float beam=exp(-abs(delta.x*.19+delta.y)*24.-abs(delta.x)*1.55);
  beam+=.71*exp(-abs(delta.x-delta.y*.19)*21.-abs(delta.y)*1.68);
  sky+=vec3(.943,.969,1.)*contact*(spark+beam*.85);
  sky+=vec3(.75,.811,.984)*(.126*dome(p,2.)+.099*dome(p,4.7))*fade*(1.-.81*shadowMoon);
  sky+=vec3(1.,.842,.612)*glare*halo*(1.-shadowMoon*(.90-.85*skyFlux))*(1.-.53*skyFlux);
  sky+=vec3(1.,.812,.652)*glow*.122*dome(p,4.)*(1.-shadowMoon*(1.-skyFlux));
  sky+=vec3(.475,.227,.084)*glow*dome(p,1.6)*(1.-shadowMoon*(1.-skyFlux))*(1.-.6*skyFlux);
  return clamp(sky,0.,1.);
}
