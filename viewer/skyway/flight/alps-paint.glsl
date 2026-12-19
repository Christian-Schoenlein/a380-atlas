uniform highp sampler2D rockMap,coverMap,detailMap,crownMap,villageMap;
uniform highp sampler2D surveyMap;
uniform float mapped,fine,villages,surveyed,illuminated;

// Differences from the *same* rounded chart used by the depth pass.
// Step outwards as the pixel footprint grows, avoiding sparkles on
// distant rock faces without softening nearby fingers of ice.
float lift(vec2 uv,float lod){
  return .051*textureLod(surveyMap,uv,lod).r-.0256;
}
float level(vec2 xy,vec2 uv,vec2 shift,float lod,float strength){
  float base=altitude(samplePeak(xy+shift));
  if(strength>.001)base+=strength*lift(uv+shift*vec2(.0625,-.0625),lod);
  return base;
}

void main(){
  vec3 detail=groundPoint(ray);
  vec4 dem=samplePeak(geo.xy);
  vec3 d=normalize(ray);
  float range=length(ray);
  vec2 uvIce=(vec2(geo.x,-geo.y)+vec2(14.,15.)+.0025)/16.;
  vec2 margin=min(uvIce,1.-uvIce);
  float nearIce=surveyed*smoothstep(.002,.021,min(margin.x,margin.y));
  float footprint=max(length(dFdx(geo.xy)),length(dFdy(geo.xy)));
  float lod=clamp(log2(max(.005,footprint*.76)*200.),0.,3.);
  float exact=nearIce*(1.-smoothstep(.013,.036,footprint));
  vec2 du=vec2(mix(.022,min(.022,.0052+.36*footprint),exact),0.);
  float west=level(geo.xy,uvIce,-du.xy,lod,exact);
  float east=level(geo.xy,uvIce,du.xy,lod,exact);
  float south=level(geo.xy,uvIce,-du.yx,lod,exact);
  float north=level(geo.xy,uvIce,du.yx,lod,exact);
  vec3 n=normalize(vec3(west-east,south-north,du.x*2.));
  float z=altitude(dem)+exact*lift(uvIce,lod);
  float hollow=clamp((west+east+south+north-4.*z)/du.x,-1.,1.)*exact;

  // Expose the vertical fractures through thin snow. Tilt a second
  // set across the contours for shelves along the cliff faces.
  mat2 r=mat2(.8,.6,-.6,.8);
  vec4 fault=texture2D(rockMap,r*detail.xy*vec2(.34,.21)+.065*z)-.5;
  vec4 bed=texture2D(rockMap,vec2(.27*detail.x-.15*detail.y,z*.39+.11*detail.x)+fault.b*.016)-.5;
  vec4 seam=texture2D(rockMap,vec2(.56*detail.y-.3*detail.x,.24*detail.x+.74*z)+.015*bed.b)-.5;
  float edge=.63*fault.b+.42*bed.b+.39*seam.b-.12;
  float crest=dem.a-.45;
  float steep=1.-smoothstep(.63,.98,n.z);
  // Long bands of resistant stone alternate with brittle, folded shale.
  // Use elevation for the bedding to keep ledges visible on sheer slopes.
  vec2 uv=vec2(dot(detail.xy,vec2(.284,-.162)),1.18*z+.271*detail.y+.102*detail.x);
  vec4 ribs=texture2D(rockMap,uv+vec2(.036*seam.b,.031*fault.g),-.33)-.5;
  float glacier=smoothstep(.72,.93,n.z)*(1.-smoothstep(.0,.28,crest));
  vec3 chips=vec3((fault.rg*vec2(1.,.45))*r,0.)+vec3(.6*bed.r+.23*bed.g-.34*seam.r,-.52*bed.r+.47*seam.r,bed.g+.69*seam.g);
  vec3 N=normalize(n+(chips*(.229+.82*steep)+steep*vec3(ribs.r,-.64*ribs.g,ribs.g)*.514)*(1.-.56*exact));
  float drift=.57*n.z+.43*N.z+.071*(z-3.22)+.032*crest-.29*edge-.126*(1.-smoothstep(1.48,2.77,z));
  float aa=.042+.49*fwidth(drift);
  float snow=smoothstep(.624-aa,.624+aa,drift);
  // The cover map follows the local east/south axes of sky_alpine.py.
  // Fade into the procedural snow line beyond the satellite footprint.
  vec2 chart=(vec2(geo.x,-geo.y)+7.)/28.;
  float inner=mapped*(1.-smoothstep(.405,.50,max(abs(chart.x),abs(chart.y))));
  vec3 land=texture2D(coverMap,chart+.5).rgb;
  // IGN aerial luminance. Concentrate texels on the valley directly
  // below the aircraft. Outside the survey, retain the satellite cover.
  vec2 spot=vec2(.5,.435)+atan(vec2(geo.x+7.,10.-geo.y)/vec2(4.2,5.))/vec2(2.26,2.09);
  vec2 inside=min(spot,1.-spot);
  float sharp=fine*smoothstep(.002,.047,min(inside.x,inside.y));
  float local=sharp*(texture2D(detailMap,spot,-.29).r-.502);
  vec4 grove=texture2D(rockMap,detail.xy*.63+.03*z)-.5;
  // Snow persists on the north faces and glacier tongues. Where the
  // Sentinel swath ends, carry the *same* tree and snow lines to the
  // horizon so low valleys don't become white beyond a survey edge.
  float forest=smoothstep(.22,.88,land.r+.30*grove.r+.18*grove.a-.48*local);
  float settlement=inner*smoothstep(.15,.80,land.b)*(1.-smoothstep(1.46,1.77,z));
  float tone=land.g;
  float firn=smoothstep(.57,.81,tone)*smoothstep(1.41,1.9,z);
  float upper=inner*smoothstep(2.38,2.88,z);
  float lower=inner*(1.-smoothstep(2.42,2.91,z));
  float slopeHeight=z+.22*n.y-.08*edge;
  float valleyLand=1.-smoothstep(1.94,2.56,slopeHeight);
  float pasture=smoothstep(.54,.91,n.z)*(1.-smoothstep(1.79,2.23,slopeHeight));
  forest=mix(pasture,forest,inner);
  snow*=mix(smoothstep(1.925,2.379,slopeHeight+.153*bed.b+.08*grove.r),1.,inner);
  snow=mix(snow,max(firn,snow*smoothstep(1.95,3.14,z)*(1.-forest)),lower);

  // Use measured ice extent to split the broad snow line into rock ribs
  // and glacier tongues. Keep winter snow on gentler accumulation slopes.
  float mantle=smoothstep(.23,.77,land.b+.26*fault.a+.26*bed.r);
  float natural=mix(.43*snow+.35*glacier,.74+.26*snow,mantle);
  snow=mix(snow,clamp(natural,0.,1.),upper*.48);
  float serac=clamp(tone-.458-.19*mantle,-.34,.31);
  float relief=.891+.451*crest+.122*edge+(.16+.174*steep)*(fault.a+bed.a+seam.a)*(1.-.52*exact);
  float ambient=.49+.49*N.z+.39*crest+.14*max(0.,-.83*n.y+.54*n.x);
  ambient-=.26*hollow;
  relief-=.165*hollow;
  float shade=sunshine(geo.xy,dem);
  float sunlit=max(0.,dot(N,incidence));
  float alpenglow=smoothstep(2.438+sweep*1.13,3.356+sweep*1.12,z);
  vec3 ice=vec3(.349,.529,.774)*ambient;
  // Crevasses collect blue skylight in the icefalls. Most of the
  // broad accumulation slopes stay clean, including the sun-facing cap.
  float icefall=mantle*upper*glacier*smoothstep(.017,.187,1.-n.z);
  float seamLine=1.-smoothstep(-.28,-.107,ribs.b+.16*fault.b+.22*seam.b);
  float gouge=glacier*(1.-smoothstep(-.42,-.19,bed.b+.14*fault.b))+.7*seamLine*icefall;
  gouge+=max(hollow,0.)*mantle*1.1;
  ice-=gouge*vec3(.15,.093,.076);
  vec3 stone=vec3(.085,.096,.167)*(.57+.82*ambient);
  vec3 col=mix(stone,ice,snow);
  col+=vec3(.15,.047,.067)*alpenglow*(.1+.76*snow)*N.z;
  vec3 gold=mix(vec3(1.,.586,.295),vec3(1.,.235,.218),sweep);
  vec3 direct=gold*(.45+.89*sqrt(sunlit))*mix(.34,1.,snow)+vec3(.13,.14,.21)*snow;
  col=mix(col,direct,alpenglow*shade*smoothstep(.0,.32,sunlit));

  float noon=sunlit*shade;
  float moon=max(0.,dot(N,vec3(-.869,0.,.495)))*(1.-smoothstep(.31,.43,dem.b));
  // Snow reflects adjacent slopes even below the direct shadow line.
  float skyBounce=smoothstep(.03,.61,incidence.z);
  vec3 snowfield=mix(vec3(.303,.412,.616),vec3(.371,.477,.67),skyBounce)*ambient+
    mix(vec3(1.11,.708,.413),vec3(.872,.791,.651),skyBounce)*noon;
  vec3 cliff=vec3(.084,.106,.161)*ambient+vec3(.336,.277,.198)*noon;
  vec3 neutral=mix(cliff,snowfield,snow);
  col=mix(col,neutral,day);
  vec3 moonlight=mix(vec3(.056,.09,.143),vec3(.236,.392,.626),snow)*ambient+
    mix(vec3(.336,.277,.198),vec3(.951,.8,.586),snow)*moon;
  col=mix(col,moonlight*vec3(.169,.268,.406),night);

  // Distinguish the sunlit meadows, dark fir stands, scree and alluvial
  // beds. Break up each stand at its actual aerial reflectance boundary.
  float treeLine=1.-smoothstep(1.83,2.24,slopeHeight-.09*grove.b+.08*grove.r);
  float stand=mix(clamp(.78-.42*grove.b,0.,1.),1.-smoothstep(.242,.493,tone+.63*local+.064*grove.b),inner);
  float wood=treeLine*forest*stand;
  float light=mix(shade,1.-smoothstep(.31,.43,dem.b),night);
  vec2 groundUV=(detail.xy-.013*(orientation()*d.xy)/max(-d.z,.68))*1.953125;
  vec4 tree=texture2D(crownMap,groundUV,-.24);
  float cedar=clamp(.19+.89*tree.g+.066*grove.r+.15*grove.b,0.,1.);
  vec3 fir=mix(vec3(.073,.131,.128),vec3(.223,.255,.132),tree.b);
  fir*=(.15+.34*ambient+.5*mix(noon,moon,night)+.77*tree.r*tree.a*light)*(.31+1.11*cedar);
  vec3 grass=mix(vec3(.328,.326,.208),vec3(.199,.27,.184),clamp(.49+.82*grove.b+.34*bed.b,0.,1.));
  vec3 scree=vec3(.352,.324,.279)*(.83+.27*grove.g+.16*seam.r+.18*fault.r);
  vec3 lowland=mix(scree,grass,forest)*(.36*ambient+.91*mix(noon,moon,night)+.13);
  lowland=mix(lowland,fir,wood);
  lowland*=1.+grove.r*.28+grove.a*.55+grove.g*.26;
  lowland=mix(lowland*vec3(.447,.53,.824)+vec3(.021,.027,.063),lowland,day);
  lowland*=mix(vec3(1.),vec3(.29,.335,.46),night);
  col=mix(col,lowland,mix(valleyLand,lower,inner)*(1.-snow));
  // Cool skylight picks out the shoulder of an open ridge.
  float rim=max(.0,crest)*smoothstep(1.47,2.11,z)*(1.-snow);
  col+=rim*vec3(.133,.169,.259)*(1.-night);
  col*=relief-.14*gouge+steep*(.196*ribs.a+.211*ribs.g+.2*ribs.b)*(1.-.86*wood);
  col+=icefall*vec3(.004,.043,.059)*(.22+.78*day);
  col+=mantle*upper*nearIce*vec3(.033,.087,.121)*(.38+.62*day)*(1.-night)*
    smoothstep(.5,.91,n.z)*(1.-.86*noon);
  col*=1.+upper*(.77*serac+.122*seam.g+.069*bed.r);
  // Preserve the sun-facing snow fields without clipping to flat white.
  vec3 shoulder=max(col-.814,vec3(0.));
  col-=day*shoulder*shoulder/(shoulder+.173);
  col-=upper*mantle*max(.0,-serac)*vec3(.058,.024,.002);
  col*=1.+lower*(tone-.29-.47*firn)*(1.67-.83*sharp);
  col*=1.+local*mix(1.55,.61,smoothstep(1.76,3.8,z));
  float road=smoothstep(.081,.45,local)*lower*(1.-snow)*smoothstep(.6,.95,n.z);
  col+=road*vec3(.196,.184,.174)*(.23+.77*day)*(1.-.78*night);

  // Resolve the roof mask into sparse, fixed lights. Broaden the core
  // with distance to preserve energy when a bulb falls below one pixel.
  vec2 block=r*geo.xy*57.;
  float filterWidth=clamp(.56*length(fwidth(block)),.073,.42);
  if(settlement>.001){
    // Pale bare ground can resemble houses from orbit. Within the IGN
    // survey keep local bulbs only near actual building footprints.
    vec2 sq=(geo.xy-vec2(-6.,7.6))/22.;
    float known=villages*(1.-smoothstep(.405,.473,max(abs(sq.x),abs(sq.y))));
    float occupied=textureLod(villageMap,sq+.5,1.35).r;
    settlement*=mix(1.,.046+.954*smoothstep(.022,.285,occupied),known);
    vec4 parcel=fract(textureLod(rockMap,(floor(block)+.5)/512.,0.)*vec4(13.,47.,17.,23.));
    vec2 offset=parcel.rg-.5;
    vec2 delta=fract(block)-.5-.79*offset;
    float r2=dot(delta,delta);
    float lamp=exp(-r2/(filterWidth*filterWidth))*(.135/filterWidth);
    vec3 bulbs=mix(vec3(1.,.49,.18),vec3(1.,.79,.55),.5+offset.x);
    float power=(lamp*3.6+.58*exp(-r2*28.))*smoothstep(.41,.9,parcel.b);
    float lamps=night+.48*(1.-day-night);
    // The survey supplies actual lamp positions. Keep the procedural
    // towns beyond its boundary, tapering their light at cell edges.
    float falloff=smoothstep(.0,.166,.5-max(abs(fract(block).x-.5),abs(fract(block).y-.5)));
    float distant=(1.-known*illuminated);
    float resolved=power*falloff*falloff;
    col+=bulbs*settlement*(.13+distant*resolved/(1.+.87*resolved))*lamps;
    col+=day*settlement*vec3(.24,.215,.185)*mix(smoothstep(.18,.67,parcel.a)-.27,local,sharp);
    col+=night*settlement*smoothstep(.17,.46,local)*vec3(.477,.245,.092);
  }

  // Light from the valley floor scatters through low mist. Spread the
  // neighbourhood glow about actual occupancy, not all pale surfaces.
  vec2 homes=(geo.xy-vec2(-6.,7.6))/22.;
  float settlementLight=villages*(1.-day)*(.36+.64*night)*
    (1.-smoothstep(.405,.473,max(abs(homes.x),abs(homes.y))))*(1.-smoothstep(1.48,1.94,z));
  if(settlementLight>.001){
    float inner=textureLod(villageMap,homes+.5,1.3).r;
    float outer=textureLod(villageMap,homes+.5,3.8).r;
    float scatter=inner*(.046+.087*road+.116*max(local,.0))+.077*outer;
    col+=settlementLight*vec3(1.,.532,.224)*scatter;
  }

  // Keep the near cliffs crisp while successive ridges fade into haze.
  vec3 fogCol=mix(vec3(.355,.408,.609),vec3(.91,.467,.509),smoothstep(17.,48.,range));
  fogCol=mix(fogCol,mix(vec3(.444,.643,.881),vec3(.69,.839,.989),smoothstep(13.,48.,range)),day);
  fogCol=mix(fogCol,vec3(.046,.089,.195),night);
  float haze=.036+.318*smoothstep(5.,30.,range)+.39*smoothstep(18.,51.,range);
  haze+=(.04+.169*smoothstep(7.,29.,range))*(1.-smoothstep(1.7,3.66,z));
  col=mix(col,fogCol,clamp(haze,0.,1.));

  // Snow dust caught in the saddles. The plume is fixed to the upper
  // slopes while its leading edge drifts independently of the observer.
  float catchment=smoothstep(2.94,3.53,z)*(1.-smoothstep(3.64,4.52,z))*
    smoothstep(7.,13.,range)*(1.-smoothstep(21.,31.,range));
  if(catchment>.001){
    vec3 advect=detail*vec3(.024,.033,.103)+vec3(-snowTime*.0013,snowTime*.0008,.0);
    float curl=fbm(advect);
    float powder=catchment*smoothstep(.46,.656,curl)*(.73-.46*crest);
    vec3 scatter=mix(vec3(.864,.554,.528),vec3(.907,.94,.995),day)*
        mix(vec3(1.),vec3(.065,.137,.321),night);
    col=mix(col,scatter,.44*powder);
  }

  col=airLayer(col,detail,ray);
  // Fade into distant foothills and the horizon.
  float flatten=smoothstep(30.,49.,range);
  float gap=1.-smoothstep(.016,.093,-d.z);
  col=mix(col,mix(vec3(.821,.457,.456),fogCol,day+night),clamp(flatten*.24+gap*.04,0.,.86));
  gl_FragColor=vec4(col,amount*(1.-smoothstep(44.,51.,range)));
}
