uniform highp sampler2D terrain,horizon;
uniform vec3 incidence;
uniform highp sampler3D vapor;
uniform vec4 eyeGeo;
uniform float day,night,sweep,amount,nearPlane,snowTime,flightKm;
varying vec3 geo,ray;

const vec2 valley=vec2(-7.,10.);
mat2 orientation(){
  float c=cos(eyeGeo.w),s=sin(eyeGeo.w);
  return mat2(c,s,-s,c);
}
vec2 chartIndex(vec2 xy){
  vec2 p=vec2(xy.x+7.,10.-xy.y);
  return sign(p)*(min(abs(p),14.)/.025+max(abs(p)-14.,0.)/.15);
}
vec4 readPeak(vec2 xy){
  // Filtering packed heights in hardware can quantize intermediate
  // values by metres. Interpolate the four texels at shader precision
  // before calculating normals and curvature on the finer 5 m grid.
  vec2 texel=chartIndex(xy);
  vec2 st=clamp(texel+832.,vec2(0.),vec2(1662.999));
  ivec2 ij=ivec2(floor(st));
  vec2 w=fract(st);
  vec4 a=texelFetch(terrain,ij,0);
  vec4 b=texelFetch(terrain,ij+ivec2(1,0),0);
  vec4 c=texelFetch(terrain,ij+ivec2(0,1),0);
  vec4 d=texelFetch(terrain,ij+ivec2(1,1),0);
  return mix(mix(a,b,w.x),mix(c,d,w.x),w.y);
}
// Cross the distant ends of the survey without turning or teleporting.
// Blend heights only after decoding the chart's axis, never its position.
vec4 samplePeak(vec2 xy){
  vec4 dem=readPeak(xy);
  vec2 axis=orientation()[0];
  float travel=dot(xy-valley,axis);
  if(abs(travel)>24.){
    vec4 farDem=readPeak(xy-sign(travel)*56.*axis);
    dem=mix(dem,farDem,smoothstep(24.,32.,abs(travel)));
  }
  return dem;
}
float altitude(vec4 dem){
  return dot(dem.rg,vec2(32.,.125))*.255;
}

// The new survey already contains the crest. Keep the lowland
// footings of the chalets exactly on their terrain surface.
float surfaceLevel(vec4 dem){
  return altitude(dem)+.027*(dem.a-.45);
}
// The skyline stores the apparent horizon, not the colour of a baked
// shadow. Blend the bracketing bearings as the sun moves across the pass.
vec2 eastSouth(vec2 xy){
  return textureLod(horizon,(chartIndex(xy)+832.5)/1664.,0.).rg;
}
float sunshine(vec2 xy,vec4 dem){
  vec2 limits=eastSouth(xy);
  vec2 axis=orientation()[0];
  float travel=dot(xy-valley,axis);
  if(abs(travel)>24.)limits=mix(limits,eastSouth(xy-sign(travel)*56.*axis),smoothstep(24.,32.,abs(travel)));
  float side=incidence.x>0.?limits.x:dem.b;
  float south=incidence.y*incidence.y/dot(incidence.xy,incidence.xy);
  float limit=mix(side,limits.y,south);
  float slope=incidence.z/(incidence.z+length(incidence.xy));
  float penumbra=.024+.046*slope;
  return smoothstep(-penumbra,penumbra,slope-limit+.011);
}

// The surveyed terrain repeats, but firs, rock strata and cloud must be
// continuous across its edges. Work in unwrapped coordinates for these.
vec3 groundPoint(vec3 line){
  vec3 p=line+cameraPosition*.001;
  return vec3(valley+orientation()*(p.xy-vec2(flightKm,0.)),p.z+eyeGeo.z);
}

float fbm(vec3 p){
  return .55*textureLod(vapor,p,0.).x+.3*textureLod(vapor,p*2.83,0.).x+.15*textureLod(vapor,p*7.33,0.).x;
}

// Intersect the actual sightline with a belt of afternoon cumulus. Low
// mist gathers in the valley. Higher, brighter tufts have stronger parallax.
// The same optical path covers house roofs and the ground beside them.
vec3 airLayer(vec3 col,vec3 p,vec3 line){
  if(p.z>2.76)return col;
  vec2 slope=orientation()*line.xy/max(-line.z,.28);
  vec2 wind=orientation()[0]*(.011*snowTime);
  vec2 ground=p.xy-wind;
  vec2 low=ground+slope*(p.z-1.76);
  float veil=fbm(vec3(low*vec2(.016,.01),.28));
  float mist=(1.-smoothstep(.88,2.38,p.z))*(.044+.31*smoothstep(.479,.717,veil));
  vec3 fog=mix(vec3(.352,.381,.597),vec3(.647,.785,.916),day)*(.691+.54*veil);
  col=mix(col,fog*mix(vec3(1.),vec3(.105,.181,.307),night),mist);

  // Back-project the sun onto the deck. A detached cloud must also
  // darken the slope beneath it, on the side opposite the afternoon sun.
  vec2 scale=vec2(.012,.017);
  vec2 upwind=ground+incidence.xy/max(.25,incidence.z)*(2.45-p.z);
  float blocked=smoothstep(.503,.762,fbm(vec3(upwind*scale,.527)));
  col*=1.-.271*day*blocked*(1.-smoothstep(2.24,2.52,p.z));

  // Short front-to-back integration through a half-kilometre slab. The
  // cloud tops catch clean sunlight, their bases reflect the blue sky.
  vec2 top=ground+slope*(p.z-2.45);
  float trans=1.,light=0.;
  float range=length(line);
  if(range>=37.)return col;
  float thickness=clamp(.31+.078*length(slope),.30,.606);
  for(int i=0;i<6;i++){
    float u=(float(i)+.5)/6.;
    float dz=.535*(.5-u);
    float h=2.45+dz;
    if(h+.05<p.z)break;
    vec3 q=vec3((top-slope*dz)*scale,.527+.026*dz);
    float field=textureLod(vapor,q,0.).r;
    float density=.61*field+.26*textureLod(vapor,q*2.83,0.).r+.13*textureLod(vapor,q*7.33,0.).r;
    float skin=.562+.82*(u-.56)*(u-.56);
    if(density<skin-.047)continue;
    float shape=density+.105*(textureLod(vapor,q*26.7,0.).r-.5);
    float opacity=thickness*smoothstep(skin,skin+.154,shape)*smoothstep(-.05,.05,h-p.z);
    float shadow=textureLod(vapor,q+vec3(-.004,.0,.0035),0.).r;
    float silver=clamp(.97-1.11*u+1.29*(field-shadow)+.34*(shape-.545),0.,1.);
    light+=trans*opacity*silver;
    trans*=1.-opacity;
  }
  vec3 bottom=mix(vec3(.269,.321,.528),vec3(.373,.534,.704),day);
  vec3 crest=mix(vec3(.903,.604,.544),vec3(1.115,1.08,1.003),day);
  vec3 scatter=bottom*(1.-trans)+(crest-bottom)*light;
  vec3 layer=col*trans+scatter*mix(vec3(1.),vec3(.094,.148,.247),night);
  float veilDepth=.23+.77*smoothstep(3.43,7.8,range);
  return mix(col,layer,veilDepth*(1.-smoothstep(15.,37.,range)));
}
