uniform sampler2D harbour,streetChart,approach;
uniform float yardLight;
uniform vec2 localMaps; // night and close-up readiness
vec3 metropolis(vec3 ray,vec3 sky){
  float down=-ray.z;
  if(survey.y<=.00001||down<.074)return sky;
  float dz=survey.x+.001*origin.z;
  float dist=2.*dz/(down+sqrt(max(.0,down*down-.0003136*dz)));
  mat2 bearing=mat2(chart.z,chart.w,-chart.w,chart.z);
  vec2 xy=chart.xy+bearing*(ray.xy*dist+.001*origin.xy);
  // One correction for the smoothed 3DEP height in the alpha channel.
  // Fade it near the horizon where long rays can cross several ridges.
  vec4 district=textureLod(harbour,harbourUV(xy),2.64);
  float relief=max(0.,district.a*1.02-.384);
  xy-=bearing*ray.xy*(relief*smoothstep(.15,.43,down)/down);
  vec2 uv=harbourUV(xy);
  float zone=approachWeight(xy,ray);
  if(zone<.0001)return sky;
  vec2 dx=dFdx(uv),dy=dFdy(uv);
  vec3 raw=textureGrad(harbour,uv,.84*dx,.84*dy).rgb;
  vec2 nj=xy+vec2(23.3,1.6);
  vec2 fine=.5+atan(nj/8.)*vec2(.43478261,-.43478261);
  vec2 nearX=dFdx(fine),nearY=dFdy(fine);
  float water=smoothstep(.15,.64,raw.b-raw.r);
  float warm=solar.z,night=climate.z;
  float daylight=smoothstep(-.046,.28,sun.z);
  float glow=1.-smoothstep(-.052,.096,sun.z);
  float fog=groundFog(dist);
  vec3 cover=cumulus(ray);
  float opacity=cover.g;
  float shadow=cumulus(normalize(ray+vec3(sun.xy,.0)*.195)).g;
  vec3 haze=groundHaze();
  // Recover the natural colour of fields and roofs. Water is encoded
  // separately so it can reflect the sun and moon as the clock advances.
  vec3 albedo=raw;
  albedo.b=min(albedo.b,.5*(albedo.r+albedo.g)+.064);
  float nearWeight=localMaps.y*(1.-smoothstep(12.,16.12,length(nj)));
  if(nearWeight>.001&&night<.9999){
    // Shift the tops of the trees relative to the fields. R is canopy
    // strength from red / near IR. G is fine luminance, with the distant
    // colour and the broad relief stripped out at bake time.
    vec2 grad=vec2(.43478261,-.43478261)/(8.+nj*nj*.125);
    vec2 view=grad*(bearing*ray.xy)*(.014/max(down,.32));
    vec2 top=textureGrad(approach,fine-view,nearX*.83,nearY*.83).rg;
    vec2 soil=textureGrad(approach,fine,nearX*.82,nearY*.82).rg;
    float coverTop=smoothstep(.22,.73,top.r);
    float leaf=smoothstep(.17,.8,soil.r);
    vec2 lightUV=grad*(bearing*sun.xy)*(.012/max(sun.z,.365));
    float tree=textureGrad(approach,fine+lightUV,nearX,nearY).r;
    float shade=smoothstep(.12,.73,tree);
    vec3 aerial=.57*albedo+.43*district.rgb+.066+(soil.g-.50)*.937;
    vec3 meadow=mix(vec3(.258,.338,.159),vec3(.373,.432,.294),soil.g);
    aerial=mix(aerial,meadow+.21*(soil.g-.47),leaf*.68);
    aerial*=1.-.39*shade;
    float foliage=textureLod(vapor,vec3(xy*.544,.755),0.).r;
    float t=.19+top.g*.82+.204*foliage;
    vec3 crown=mix(vec3(.169,.268,.123),vec3(.292,.364,.194),foliage);
    crown*=t*(1.46-.49*shade);
    // The daylight close-up and the night chart never contribute at
    // the same elevation. Share their texture unit on 16-sampler GPUs.
    vec2 high=.5+atan((nj-vec2(1.35,0.))/3.1)*vec2(.495049505,-.495049505);
    vec2 rim=min(high,1.-high);
    float crisp=yardLight*nearWeight*smoothstep(.011,.096,min(rim.x,rim.y));
    float yard=textureGrad(streetChart,high,dFdx(high)*.81,dFdy(high)*.81).r;
    float grit=crisp*(yard-.502);
    aerial+=grit*(1.07-.38*leaf);
    aerial*=1.+.046*(soil.g-.5);
    crown+=.416*grit;
    albedo=mix(albedo,mix(aerial,crown,coverTop*.94),nearWeight*(1.-water));
  }
  vec3 land=max(albedo,.04)*vec3(.934,.992,.943);
  land=land/(.84+.413*land);
  float field=smoothstep(.002,.097,land.g-land.r);
  land+=field*vec3(.006,.016,-.025);
  land*=.90+.10*smoothstep(.11,.62,land.g);
  land*=mix(vec3(1.),vec3(.89,.525,.583),warm)*(.48+.52*daylight);
  vec2 wave=xy*vec2(.037,.184);
  float chop=textureLod(vapor,vec3(wave,.348),0.).r;
  float ripples=textureLod(vapor,vec3(wave*3.47,.56),0.).r;
  vec3 mirror=reflect(ray,vec3(0.,0.,1.));
  float spec=dot(mirror,sun);
  float glimmer=(.26+.78*chop)*(.58+.65*ripples);
  float sheen=glimmer*(.46*exp(17.*(spec-1.))+1.31*exp(107.*(spec-1.)));
  vec3 waterDay=mix(vec3(.022,.137,.158),vec3(.075,.266,.402),fog);
  waterDay*=(.73+.27*glimmer)*mix(vec3(1.),vec3(1.48,.65,.632),warm);
  waterDay+=sheen*mix(vec3(.84,.925,1.),vec3(1.,.51,.225),warm);
  vec3 daytime=mix(land,waterDay,water)*(1.-shadow*.47);
  daytime=mix(daytime,haze,fog*(.98-.17*warm));
  // Keep the ground fixed as travel through the two sky layers loops.
  // Read successively wider footprints for neighbouring street lamps,
  // atmospheric glow and the light reflected from low clouds.
  vec3 city=vec3(0.);
  float pool=0.;
  if(localMaps.x>.0001&&(glow>.0001||night>.0001)){
    float point=textureGrad(streetChart,uv,.62*dx,.62*dy).r;
    float block=textureLod(streetChart,uv,2.38).r;
    float glow1=textureLod(streetChart,uv,4.14).r;
    pool=textureLod(streetChart,uv,6.6).r;
    float blue=smoothstep(.345,.702,district.r)*(.245+.622*smoothstep(.34,.74,raw.r));
    vec3 lamps=mix(vec3(1.,.49,.157),vec3(.646,.809,1.),blue);
    if(nearWeight<-.001){
      // The local survey resolves the fixtures on either side of the
      // carriageway. Only let the wide chart supply distant skyglow.
      vec2 local=textureGrad(approach,fine,nearX*.76,nearY*.76).rg;
      vec2 halo=textureLod(approach,fine,1.43).rg;
      float area=textureLod(approach,fine,3.54).g;
      float strength=-nearWeight;
      float cool=smoothstep(.28,.65,.63*local.r+.37*halo.r);
      lamps=mix(lamps,mix(vec3(1.,.448,.135),vec3(.58,.8,1.),cool),strength);
      float micro=local.g;
      point=mix(point,(.039+.11*water)*point+1.045*micro,strength);
      block=mix(block,.04*block+halo.g*.636,strength);
      glow1=mix(glow1,.124*glow1+.775*area,strength);
      pool*=1.-strength*.349;
    }
    vec3 core=mix(lamps,vec3(1.,.866,.697),smoothstep(.28,.92,point));
    vec3 direct=core*(point*.78+point*point*.855);
    vec3 diffuse=lamps*(.284*block+.243*glow1)+vec3(.94,.48,.21)*pool*.535;
    float specular=dot(mirror,moon);
    vec3 sea=vec3(.026,.078,.147)*glimmer*(.41+.59*fog)+
      vec3(.412,.627,.923)*glimmer*(.62*exp(65.*(specular-1.))+.096*exp(11.*(specular-1.)));
    if(water>.04){
      // Low, broken reflections of the opposite shore. Filter more
      // broadly away from the quays, along the projected line of sight.
      vec2 away=bearing*ray.xy;
      float slip=.74*chop+.26*ripples;
      float near=textureLod(streetChart,harbourUV(xy+away*(.016+.31*slip)),2.).r;
      float far=textureLod(streetChart,harbourUV(xy+away*(.22+slip*1.1)),3.1).r;
      sea+=vec3(.98,.665,.387)*(.49*near+.289*far)*glimmer*(.26+chop);
    }
    vec3 dim=mix(vec3(.029,.05,.083)+raw*vec3(.044,.094,.129),sea,water);
    dim=mix(dim,vec3(.079,.148,.258),fog*.74);
    vec3 energy=(direct+diffuse)*(.371+.628*exp(-.023*dist))*localMaps.x;
    city=dim+energy+vec3(.025,.056,.091)*fog;
    daytime+=energy*(.61*glow);
  }
  vec3 floorLight=mix(daytime,city,night);
  float blue=cover.b/max(.073,opacity);
  float red=cover.r/max(.073,opacity);
  vec3 tops=mix(vec3(.401,.494,.637)+blue*vec3(.604,.54,.474),
      vec3(.472,.359,.506)+sqrt(red)*vec3(.823,.449,.231),warm);
  tops=mix(tops,haze,.28*fog);
  vec3 veil=vec3(.089,.138,.222)+blue*vec3(.212,.232,.274);
  veil+=pool*vec3(.795,.309,.096)*(.8-.42*blue);
  vec3 cloud=mix(tops,veil,night);
  vec3 result=mix(floorLight,cloud,opacity);
  return mix(sky,result,zone);
}
