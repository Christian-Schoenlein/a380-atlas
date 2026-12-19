// Resolve the narrow quays over the regional chart. Distort a projection
// of the mirrored skyline along the line of sight where it reaches water.
uniform highp sampler3D vapor;
uniform sampler2D harbour,streets,quays;
uniform vec2 localMaps;
uniform float quayMix;
varying vec3 ray,screen;
varying vec2 km;

vec3 riverLight(vec2 along,float slope,vec2 ripples){
  vec2 crossway=vec2(-along.y,along.x);
  float shear=.03/max(.21,slope);
  vec2 displacement=along*(ripples.x-.5)*shear+crossway*(ripples.y-.5)*.032;
  vec2 uv=waterfront(km+displacement);
  vec2 lamps=textureLod(cityLight,uv,.74).ba;
  vec2 halo=textureLod(cityLight,uv,2.52).ba;
  vec2 signal=(.64*lamps+.36*halo);
  return vec3(1.,.51,.19)*signal.x+vec3(.39,.631,1.)*signal.y;
}

void main(){
  vec2 uv=waterfront(km);
  vec2 border=min(uv,1.-uv);
  vec3 d=normalize(ray);
  float mask=climate.x*approachWeight(km,d)*structures.x*(1.-dusk);
  mask*=smoothstep(.0,.104,min(border.x,border.y))*(1.-.81*skies.y);
  if(mask<.001)discard;
  float opacity=cumulus(d).g;
  mask*=pow(max(0.,1.-opacity),1.92);
  if(bank.z>.001)mask*=1.-texture2D(bankView,.5+.5*screen.xy/screen.z).a;
  if(mask<.001)discard;

  vec2 map=harbourUV(km);
  vec2 dx=dFdx(map),dy=dFdy(map);
  vec3 raw=textureGrad(harbour,map,.91*dx,.91*dy).rgb;
  float sea=smoothstep(.15,.64,raw.b-raw.r);
  vec2 photo=vec2(.5,.46);
  if(quayMix>.0001){
    photo=textureGrad(quays,vec2(uv.x,1.-uv.y),dFdx(uv)*vec2(.79,-.79),dFdy(uv)*vec2(.79,-.79)).rg;
    sea=mix(sea,smoothstep(.52,.813,photo.r),quayMix);
  }
  float day=smoothstep(-.04,.29,sun.z);
  float night=climate.z;
  float warm=solar.z;
  float fog=groundFog(length(ray));
  float window=1.-smoothstep(-.052,.096,sun.z);
  float blocked=shelter(km,0.);
  float close=roofAt(km,1.15),around=roofAt(km,2.48);
  float enclosure=.54*smoothstep(1.,26.,close)+.46*smoothstep(3.,46.,around);
  float shade=cumulus(normalize(d+vec3(sun.xy,.0)*.195)).g;
  float shadow=blocked*(1.-shade)*smoothstep(.015,.202,sun.z);
  vec3 haze=groundHaze();
  vec3 stone=vec3(.504,.491,.462);
  float grass=1.-smoothstep(.119,.418,photo.r);
  vec3 color=mix(stone,vec3(.199,.31,.14),grass)+.89*(photo.g-.479);
  color=max(vec3(.03),color);
  color*=mix(vec3(1.),vec3(1.09,.61,.547),warm)*(.62+.38*day);
  color*=1.-.28*shade-.505*shadow;
  color*=1.-.46*enclosure;
  color=mix(color,haze,fog*(.714-.259*enclosure));
  // Preserve the main street light map. Contact shadows and the fine
  // survey should not brighten unlit neighbourhoods at twilight.
  float amount=quayMix*(1.-window)*.918;
  if(window>.001&&localMaps.x>.001&&sea<.998){
    // Retain the wide glow of the street chart. At close range, break
    // it up with roof contrast and darken the foot of each building.
    float falloff=enclosure;
    float lamp=textureGrad(streets,map,.67*dx,.67*dy).r;
    float gold=textureLod(streets,map,2.4).r;
    float reflectance=clamp(.24+1.6*photo.g-.54*grass,.19,1.27);
    vec3 street=vec3(.041,.062,.105)+vec3(1.,.618,.374)*(.75*lamp+.39*gold);
    street*=reflectance*(1.-.44*falloff);
    float weight=quayMix*window*localMaps.x*.413;
    color=mix(color,street,weight/max(.0001,weight+amount));
    amount+=weight;
  }
  if(sea>.004){
    vec2 along=normalize(mat2(chart.z,chart.w,-chart.w,chart.z)*d.xy);
    float slope=-d.z/max(.08,length(d.xy));
    vec2 wind=mat2(.91,-.415,.415,.91)*km;
    // Ripples stay in metres on the chart, including under a bank.
    float slow=textureLod(vapor,vec3(wind*vec2(.134,.426),.718),0.).r;
    float fast=textureLod(vapor,vec3(wind*vec2(.45,1.31),.119+time*.0013),0.).r;
    float lines=textureLod(vapor,vec3(wind*vec2(1.03,3.8),.371+time*.0028),0.).r;
    float wave=.35*slow+.37*fast+.28*lines;
    vec3 mirror=reflect(d,vec3(0.,0.,1.));
    float spec=dot(mirror,sun);
    float ice=.31+.76*wave;
    vec3 water=mix(vec3(.025,.16,.189),vec3(.103,.222,.29),fog);
    water*=.65+.54*wave;
    water*=mix(vec3(1.),vec3(1.24,.68,.728),warm);
    float sheen=(.27*exp(18.*(spec-1.))+1.68*exp(156.*(spec-1.)))*ice;
    water+=sheen*mix(vec3(.741,.889,1.),vec3(1.,.55,.243),warm);
    water=mix(water*(1.-.26*shade-.313*shadow),haze,fog*.83);
    float steepness=1.-smoothstep(.26,.65,slope);
    vec3 towers=riverLight(along,slope,vec2(fast,lines));
    float shine=.33+.79*wave+.87*lines;
    water-=vec3(.049,.046,.039)*length(towers)*shine;
    if(localMaps.x>.0001&&(night>.0001||window>.0001)){
      vec2 farUV=harbourUV(km+along*(.115+.286*fast+.15*lines));
      float lamps=textureLod(streets,farUV,2.7).r;
      float far=textureLod(streets,harbourUV(km+along*(.32+slow*1.08)),3.3).r;
      vec3 back=vec3(.019,.053,.092)+vec3(.017,.041,.08)*fog;
      back*=.76+.375*wave;
      back+=vec3(.079,.067,.054)*lamps;
      vec3 pool=vec3(.935,.547,.264)*(.23*lamps+.192*far);
      vec3 gleam=mix(pool,.87*pool+.424*towers,steepness);
      gleam*=localMaps.x*shine*(.079+.357*fast+.54*lines);
      water=mix(water+.61*window*gleam,back+gleam,night);
      // Bridges and harbour approaches have their own point sources.
      float lane=textureLod(streets,map,1.3).r;
      water+=vec3(1.,.612,.297)*lane*window*(.037+.128*lines);
    }
    color=mix(color,water,sea/max(.0001,mix(amount,1.,sea)));
    amount=mix(amount,1.,sea);
  }
  gl_FragColor=vec4(color,amount*mask);
}
