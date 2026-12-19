uniform highp sampler2D rockMap,coverMap,detailMap;
uniform float mapped,fine;

float fbm(vec3 p){
 return .55*textureLod(vapor,p,0.).x+.3*textureLod(vapor,p*2.83,0.).x+.15*textureLod(vapor,p*7.33,0.).x;
}

void main(){
  vec4 dem=samplePeak(geo.xy);
  vec3 d=normalize(ray);
  float range=length(ray);
  vec2 du=vec2(.022,0.);
  vec3 n=normalize(vec3(level(geo.xy-du.xy)-level(geo.xy+du.xy),level(geo.xy-du.yx)-level(geo.xy+du.yx),.044));
  float z=altitude(dem);

  // Expose the vertical fractures through thin snow. Tilt a second
  // set across the contours for shelves along the cliff faces.
  mat2 r=mat2(.8,.6,-.6,.8);
  vec4 fault=texture2D(rockMap,r*geo.xy*vec2(.34,.21)+.065*z)-.5;
  vec4 bed=texture2D(rockMap,vec2(.27*geo.x-.15*geo.y,z*.39+.11*geo.x)+fault.b*.016)-.5;
  vec4 seam=texture2D(rockMap,vec2(.56*geo.y-.3*geo.x,.24*geo.x+.74*z)+.015*bed.b)-.5;
  float edge=.63*fault.b+.42*bed.b+.39*seam.b-.12;
  float crest=dem.a-.45;
  float steep=1.-smoothstep(.59,.96,n.z);
  float glacier=smoothstep(.72,.93,n.z)*(1.-smoothstep(.0,.28,crest));
  vec3 chips=vec3((fault.rg*vec2(1.,.45))*r,0.)+vec3(.6*bed.r+.23*bed.g-.34*seam.r,-.52*bed.r+.47*seam.r,bed.g+.69*seam.g);
  vec3 N=normalize(n+chips*(.23+.72*steep));
  float drift=.57*n.z+.43*N.z+.071*(z-3.22)+.032*crest-.29*edge-.126*(1.-smoothstep(1.48,2.77,z));
  float aa=.068+.55*fwidth(drift);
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
  vec4 grove=texture2D(rockMap,geo.xy*.63+.03*z)-.5;
  float forest=smoothstep(.22,.88,land.r+.36*grove.r+.22*grove.a-.52*local);
  float settlement=inner*smoothstep(.15,.80,land.b)*(1.-smoothstep(1.46,1.77,z));
  float tone=land.g;
  float firn=smoothstep(.57,.81,tone)*smoothstep(1.41,1.9,z);
  float upper=inner*smoothstep(2.38,2.88,z);
  float lower=inner*(1.-smoothstep(2.42,2.91,z));
  snow=mix(snow,max(firn,snow*smoothstep(1.95,3.14,z)*(1.-forest)),lower);

  // Use measured ice extent to split the broad snow line into rock ribs
  // and glacier tongues. Keep winter snow on gentler accumulation slopes.
  float mantle=smoothstep(.23,.77,land.b+.26*fault.a+.26*bed.r);
  float natural=mix(.43*snow+.35*glacier,.74+.26*snow,mantle);
  snow=mix(snow,clamp(natural,0.,1.),upper*.48);
  float serac=clamp(tone-.458-.19*mantle,-.34,.31);
  float relief=.854+.339*crest+.113*edge+(.13+.106*steep)*(fault.a+bed.a+seam.a);
  float ambient=.49+.49*N.z+.39*crest+.14*max(0.,-.83*n.y+.54*n.x);
  float shade=1.-smoothstep(.01,.27,dem.b-.096*edge);
  float sunlit=max(0.,-.98*N.x+.022*N.z);
  float alpenglow=smoothstep(2.69+sweep*.98,3.37+sweep*1.12,z);
  vec3 ice=vec3(.393,.535,.738)*ambient;
  float gouge=glacier*(1.-smoothstep(-.42,-.19,bed.b+.14*fault.b));
  ice-=gouge*vec3(.15,.093,.076);
  vec3 stone=vec3(.114,.129,.19)*(.68+.62*ambient);
  vec3 col=mix(stone,ice,snow);
  col+=vec3(.15,.047,.067)*alpenglow*(.1+.76*snow)*N.z;
  vec3 gold=mix(vec3(1.,.586,.295),vec3(1.,.235,.218),sweep);
  vec3 direct=gold*(.45+.89*sqrt(sunlit))*mix(.34,1.,snow)+vec3(.13,.14,.21)*snow;
  col=mix(col,direct,alpenglow*shade*smoothstep(.0,.32,sunlit));

  float noon=max(0.,dot(N,vec3(-.869,0.,.495)))*(1.-smoothstep(.51,.78,dem.b));
  vec3 snowfield=vec3(.28,.413,.63)*ambient+vec3(.78,.68,.501)*noon;
  vec3 cliff=vec3(.079,.111,.16)*ambient+vec3(.298,.254,.198)*noon;
  vec3 neutral=mix(cliff,snowfield,snow);
  col=mix(col,neutral,day);
  col=mix(col,neutral*vec3(.169,.268,.406),night);

  vec3 lowland=mix(vec3(.33,.309,.29),vec3(.114,.175,.094),forest);
  lowland*=.35*ambient+.99*noon+.18;
  lowland*=1.+grove.r*.37+grove.a*.62+grove.g*.18;
  lowland=mix(lowland*vec3(.47,.52,.78)+vec3(.032,.035,.075),lowland,day);
  lowland*=mix(vec3(1.),vec3(.34,.42,.56),night);
  col=mix(col,lowland,lower*(1.-snow));
  col*=relief-.14*gouge;
  col*=1.+upper*(.77*serac+.122*seam.g+.069*bed.r);
  // Preserve the sun-facing snow fields without clipping to flat white.
  vec3 shoulder=max(col-.814,vec3(0.));
  col-=day*shoulder*shoulder/(shoulder+.173);
  col-=upper*mantle*max(.0,-serac)*vec3(.058,.024,.002);
  col*=1.+lower*(tone-.29-.47*firn)*(1.67-.83*sharp);
  col*=1.+local*mix(1.69,.537,smoothstep(1.76,3.8,z));
  float road=smoothstep(.09,.43,local)*lower*(1.-snow);
  col+=road*vec3(.31,.28,.25)*(.23+.77*day)*(1.-.78*night);

  // Resolve the roof mask into sparse, fixed lights. Broaden the core
  // with distance to preserve energy when a bulb falls below one pixel.
  vec2 block=r*geo.xy*57.;
  float filterWidth=clamp(.56*length(fwidth(block)),.073,.42);
  if(settlement>.001){
    vec4 parcel=fract(textureLod(rockMap,(floor(block)+.5)/512.,0.)*vec4(13.,47.,17.,23.));
    vec2 offset=parcel.rg-.5;
    vec2 delta=fract(block)-.5-.79*offset;
    float r2=dot(delta,delta);
    float lamp=exp(-r2/(filterWidth*filterWidth))*(.135/filterWidth);
    vec3 bulbs=mix(vec3(1.,.49,.18),vec3(1.,.79,.55),.5+offset.x);
    float power=(lamp*3.6+.58*exp(-r2*28.))*smoothstep(.41,.9,parcel.b);
    col+=bulbs*settlement*(.13+power)*(night+.48*(1.-day-night));
    col+=day*settlement*vec3(.24,.215,.185)*mix(smoothstep(.18,.67,parcel.a)-.27,local,sharp);
    col+=night*settlement*smoothstep(.17,.46,local)*vec3(.645,.315,.099);
  }

  vec3 fogCol=mix(vec3(.33,.369,.56),vec3(.875,.496,.535),smoothstep(9.,42.,range));
  fogCol=mix(fogCol,vec3(.60,.755,.91),day);
  fogCol=mix(fogCol,vec3(.046,.089,.195),night);
  float haze=.038+.32*smoothstep(6.,31.,range)+.38*smoothstep(17.,47.,range);
  haze+=(.15+.04*smoothstep(8.,27.,range)-.111*lower)*(1.-smoothstep(1.7,3.66,z));
  col=mix(col,fogCol,clamp(haze,0.,1.));

  // Snow dust caught in the saddles. The plume is fixed to the upper
  // slopes while its leading edge drifts independently of the observer.
  float catchment=smoothstep(2.94,3.53,z)*(1.-smoothstep(3.64,4.52,z))*
    smoothstep(7.,13.,range)*(1.-smoothstep(21.,31.,range));
  if(catchment>.001){
    vec3 advect=geo*vec3(.024,.033,.103)+vec3(-snowTime*.0013,snowTime*.0008,.0);
    float curl=fbm(advect);
    float powder=catchment*smoothstep(.46,.656,curl)*(.73-.46*crest);
    vec3 scatter=mix(vec3(.864,.554,.528),vec3(.907,.94,.995),day)*
        mix(vec3(1.),vec3(.065,.137,.321),night);
    col=mix(col,scatter,.44*powder);
  }

  // Valley mist below the hanging glaciers.
  if(z<3.12){
    float c=cos(eyeGeo.w),s=sin(eyeGeo.w);
    vec3 cam=eyeGeo.xyz+vec3(mat2(c,s,-s,c)*cameraPosition.xy,cameraPosition.z)*.001;
    vec3 p=mix(cam,geo,(cam.z-1.92)/(cam.z-z));
    float wet=fbm(p*vec3(.013,.012,.02));
    float small=fbm(p*vec3(.084,.083,.12));
    float tide=1.49+1.23*(wet-.44)+.39*(small-.48);
    float valley=1.-smoothstep(tide-.66,tide+.56,z);
    vec3 veil=mix(vec3(.26,.33,.52),vec3(.728,.65,.81),.47*small+.59*wet);
    veil=mix(veil,vec3(.565,.672,.834)+.27*wet+.25*small,day);
    veil*=mix(vec3(1.),vec3(.084,.128,.247),night);
    // Detached wisps drift above the low fog with their own parallax.
    vec3 w=mix(cam,geo,(cam.z-2.37)/(cam.z-z));
    float vaporBand=smoothstep(.525,.73,fbm(w*vec3(.021,.012,.01))+.13*(small-.5));
    float mist=.58*valley+.37*vaporBand*(1.-smoothstep(2.24,2.52,z));
    col=mix(col,veil,mist*(1.-.77*lower));
  }
  // Fade into distant foothills and the horizon.
  float flatten=smoothstep(30.,49.,range);
  float gap=1.-smoothstep(.016,.093,-d.z);
  col=mix(col,mix(vec3(.821,.457,.456),fogCol,day+night),clamp(flatten*.24+gap*.04,0.,.86));
  gl_FragColor=vec4(col,amount*(1.-smoothstep(44.,51.,range)));
}
