float fbm(vec3 p){
 return .55*textureLod(vapor,p,0.).x+.3*textureLod(vapor,p*2.83,0.).x+.15*textureLod(vapor,p*7.33,0.).x;
}
void main(){
  vec4 dem=samplePeak(geo.xy);
  vec3 d=normalize(ray);
  float range=length(ray);
  vec2 du=vec2(.016,0.);
  vec3 N=normalize(vec3(level(geo.xy-du.xy)-level(geo.xy+du.xy),level(geo.xy-du.yx)-level(geo.xy+du.yx),.032));

  vec3 axis=geo*vec3(1.,1.,.51);
  float rock=fbm(axis*.95);
  float detail=fbm(axis*vec3(4.,4.,2.)+rock*.046);
  float up=N.z+.185*(detail-.51)+.21*(rock-.48);
  float snow=smoothstep(.525,.86,up+.106*(geo.z-3.1)+.14*(dem.a-.45));
  float shade=1.-smoothstep(.0,.48,dem.b);
  float sunlit=clamp(-N.x+.026*N.z+(.52-detail)*.34,0.,1.);
  float light=(.15+.85*pow(sunlit,.67))*shade;
  float alpenglow=smoothstep(2.84+sweep*.98,3.54+sweep*1.12,geo.z+.04*rock);
  float ambient=.31+.68*dem.a+.276*N.z+.156*sunlit;
  vec3 ice=vec3(.337,.477,.652)*ambient;
  vec3 stone=vec3(.064,.071,.139)*(.49+.74*ambient);
  vec3 col=mix(stone,ice,snow);
  col*=.83+.26*rock+.15*detail;
  col+=vec3(.16,.047,.067)*alpenglow*(.1+.76*snow)*N.z;
  vec3 gold=mix(vec3(1.,.574,.297),vec3(1.,.241,.226),sweep);
  col=mix(col,gold*(.46+.799*light)*mix(.29,1.,snow)+vec3(.13,.14,.21)*snow, min(1.,alpenglow*shade*sqrt(sunlit)*1.32));
  vec3 fogCol=mix(vec3(.33,.369,.56),vec3(.742,.408,.485),smoothstep(8.,42.,range));
  float noon=max(0.,dot(N,vec3(-.57,-.33,.75)));
  vec3 snowfield=vec3(.394,.514,.685)*ambient+vec3(.575,.519,.414)*noon;
  vec3 cliff=vec3(.19,.207,.26)*(.68*ambient+.69*noon);
  vec3 neutral=mix(cliff,snowfield,snow)*(.80+.27*rock+.15*detail);
  col=mix(col,neutral,day);
  col=mix(col,neutral*vec3(.139,.208,.356),night);
  fogCol=mix(fogCol,vec3(.67,.794,.924),day);
  fogCol=mix(fogCol,vec3(.046,.089,.195),night);
  float haze=.038+.41*smoothstep(6.,31.,range)+.49*smoothstep(17.,47.,range);
  haze+=.21*(1.-smoothstep(1.7,3.28,geo.z));
  col=mix(col,fogCol,clamp(haze,0.,1.));
  // A stratified sea of vapour collects in the lower valleys.
  float wet=fbm(geo*vec3(.053,.038,.06));
  float small=fbm(geo*vec3(.185,.21,.23));
  float tide=2.06+1.23*(wet-.44)+.39*(small-.48)+.096*rock;
  float valley=1.-smoothstep(tide-.66,tide+.56,geo.z);
  vec3 veil=mix(vec3(.26,.33,.52),vec3(.728,.65,.81),.47*small+.59*wet);
  veil=mix(veil,vec3(.565,.672,.834)+.27*wet+.25*small,day);
  veil*=mix(vec3(1.),vec3(.084,.128,.247),night);
  col=mix(col,veil,valley*.83);
  // Layers on this side of the massif travel faster than the peaks.
  if(geo.z<3.6){
    float c=cos(eyeGeo.w),s=sin(eyeGeo.w);
    vec3 cam=eyeGeo.xyz+vec3(mat2(c,s,-s,c)*cameraPosition.xy,cameraPosition.z)*.001;
    float lens=.0,lightScatter=.0;
    for(int k=0;k<5;k++){
      float altitude=2.06+.29*float(k);
      float span=(cam.z-altitude)/(cam.z-geo.z);
      if(span>1.13)continue;
      vec3 p=mix(cam,geo,span);
      float sampleN=fbm(p*vec3(.045,.037,.041));
      float eddy=textureLod(vapor,p*.167+vec3(.28,.183,.48),0.).x;
      float top=.4*(altitude-2.42);
      float mass=smoothstep(.44,.67,sampleN*.70+.30*eddy-top)*(1.-smoothstep(.95,1.13,span));
      lens+=mass;
      lightScatter+=mass*(.16+.42*(altitude-2.))*eddy;
    }
    col=mix(col,veil+lightScatter*.051*(1.-night),1.-exp(-lens*.61));
  }
  // Fade into distant foothills and the horizon.
  float flatten=smoothstep(30.,49.,range);
  float gap=1.-smoothstep(.016,.093,-d.z);
  col=mix(col,mix(vec3(.821,.457,.456),fogCol,day+night),clamp(flatten*.51+gap*.07,0.,.86));
  gl_FragColor=vec4(col,amount*(1.-smoothstep(44.,51.,range)));
}
