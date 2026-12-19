// Calibrated to the 10.72 km observer in scripts/skyway/daylight.cpp.
// The same ray evaluator supplies the camera and the paint reflection probe.
uniform sampler2D scattered,transport,midnight,anvil,leaders;
uniform vec3 sun,moon,strike,cloudFill,cloudBeam,veilColor;
uniform vec4 climate,solar;
uniform vec4 phenomena,bank;
uniform vec3 skies,ages,bowSun,eclipseSun;
uniform float sunRadius;
uniform sampler2D bankView;
uniform vec3 discharge; // angular scale, seconds from peak, landing offset
uniform float sidereal,leader,morning,chartMix,stormDepth;
uniform mat3 equator;
uniform bool probe;
const float tau=6.28318530718;

// Keep the Earth tangent and golden hour densely sampled. Interpolate the
// two adjacent solar elevations without reading into the next tile.
vec3 lookupAir(vec2 field,float layer){
  vec2 cell=vec2(mod(layer,8.),floor(layer*.125));
  vec2 corner=vec2(96.,128.)*cell+vec2(.5);
  vec2 st=(corner+field*vec2(95.,127.))/vec2(768.,1024.);
  return textureLod(scattered,st,0.).rgb;
}
vec3 skyLight(vec3 d,float horizontal){
  vec2 st=sqrt(clamp(vec2(.5-.5*horizontal,(d.z+.0575)/1.0575),0.,1.));
  float layer=floor(solar.y);
  vec3 air=mix(lookupAir(st,layer),lookupAir(st,min(63.,layer+1.)),solar.y-layer);
  return (exp2(air*9.)-1.)/64.;
}
vec3 filmSky(vec3 v){
  v=max(v,vec3(0.));
  vec3 curve=v*(1.9*v+.17)/(v*(1.83*v+.79)+.14);
  return sqrt(clamp(curve,0.,1.));
}
float skyHash(vec2 p){
  vec3 c=fract(p.xyx*vec3(.1031,.1030,.0973));
  c+=dot(c,c.yzx+33.33);
  return fract((c.x+c.y)*c.z);
}
vec3 faintStars(vec3 d){
  // Stereographic projection from the south pole. Preserve the angular
  // diameter of each source while integrating sub-pixel stars at wide FOV.
  float cs=cos(sidereal),sn=sin(sidereal);
  vec2 p=mat2(cs,sn,-sn,cs)*d.xy*(354./(1.+d.z));
  vec2 cell=floor(p);
  float q=skyHash(cell);
  vec2 center=vec2(skyHash(cell+7.13),skyHash(cell+71.8));
  vec2 delta=fract(p)-(.16+.68*center);
  float footprint=clamp(length(dFdx(p))*.51,.039,.22);
  float mag=pow(q,43.);
  float a=dot(delta,delta)/(.00055+.0032*mag+footprint*footprint);
  float power=(.38*exp(-a*1.6)+.042*exp(-a*.16))*(.085+mag);
  return power*mix(vec3(.8,.88,1.),vec3(1.,.86,.68),center.y)*min(1.7,.109/footprint);
}
// Resolve the brightest sources individually even in a long lens.
// Smaller points spread into a soft pixel at wide field of view. Smooth
// the diffuse background separately, keeping both tied to the same sky.
vec3 stars(vec3 d){
  if(d.z<-.09)return vec3(0.);
  vec3 faint=faintStars(d);
  if(chartMix<=.0001)return faint;
  vec3 e=equator*d;
  // Match the stereographic pair and equator overlap in sky_stars.py.
  float radius=251./(1.+abs(e.z));
  vec2 cell=vec2(e.z>=0.?256.:768.,256.)+radius*e.xy;
  ivec2 address=ivec2(floor(cell))+ivec2(0,1024);
  vec3 record=floor(texelFetch(leaders,address,0).rgb*255.+.5);
  vec2 delta=(record.xy-96.)/64.-fract(cell);
  delta*=162.975/radius;
  float power=floor(record.z*.25)/63.;
  float hue=mod(record.z,4.)/3.;
  float width=max(length(dFdx(d)),length(dFdy(d)))*162.975;
  float blur=clamp(.6*width,.024,.395);
  float peak=.031+.018*power+.039*power*power;
  float scale=peak*peak+blur*blur;
  float r=dot(delta,delta)/scale;
  vec3 tone=mix(vec3(.563,.756,1.),vec3(1.,.693,.439),hue);
  tone+=vec3(.118,.133,.141)*(1.-abs(hue*2.-1.));
  float magnitude=pow(power,1.3)*min(3.,.299/sqrt(scale));
  float core=.98*exp(-r*.96)+.064*exp(-r*.128);
  vec3 mapped=tone*magnitude*core;
  // The Milky Way is a narrow band. Keep the two wrap pixels and fade
  // its low surface brightness into the surrounding sky well off-axis.
  float latitude=dot(e,vec3(-.872209,-.225777,.433909));
  float band=1.-smoothstep(.357,.606,abs(latitude));
  if(band>.0001){
    float x=dot(e,vec3(-.122385,-.758146,-.640497));
    float y=dot(e,vec3(.473576,-.611751,.633630));
    vec2 at=vec2(384.+766.*atan(y,x)/tau,1664.+asin(latitude)*(256./1.316));
    vec3 dust=textureLod(leaders,at/vec2(1024.,1792.),0.).rgb;
    float noise=textureLod(vapor,4.1*e+3.01,0.).x-.5;
    float glow=band*(.946+noise*.424);
    mapped+=dust*glow*vec3(.151,.145,.164)+faint*(.56*glow*dust.b);
  }
  return mix(faint,mapped+faint*.255,chartMix);
}
vec3 nocturne(vec3 d,vec3 color,vec3 chartLight){
  float air=smoothstep(-.006,.145,d.z);
  if(d.z<-.008)return color;
  float r=length(d-moon);
  float blur=clamp(fwidth(r),.000045,.0019);
  color+=chartLight*air;
  color+=vec3(.64,.79,1.)*(.074/(1.+r*r*144.)+.36/(1.+r*r*11200.));
  if(r<.012){
    vec3 n=(d-moon)/.0067;
    vec3 coord=n*.027+.3;
    float mare=textureLod(vapor,coord,0.).r*.7+textureLod(vapor,coord*4.8,0.).r*.3;
    float fall=sqrt(max(0.,1.-dot(n,n)));
    float rim=1.-smoothstep(.0067-blur,.0067+blur,r);
    vec3 disk=vec3(1.,.991,.93)*(.61+mare*.45+fall*.17);
    if(chartMix>.0001){
      vec3 right=normalize(vec3(moon.y,-moon.x,0.));
      vec3 top=cross(right,moon);
      vec2 p=vec2(dot(n,right),-dot(n,top));
      vec2 uv=vec2(896.,1664.)+127.*clamp(p,vec2(-1.),vec2(1.));
      float stepPx=max(length(dFdx(p)),length(dFdy(p)))*128.;
      float level=clamp(log2(max(1.,stepPx))-.39,0.,4.);
      float map=textureLod(leaders,uv/vec2(1024.,1792.),level).r;
      vec3 reflectance=vec3(1.,.974,.906)*(.484+.537*map+.098*fall);
      disk=mix(disk,reflectance,chartMix);
    }
    color=mix(color,disk,rim);
  }
  return color;
}

// A moving cloud deck. Vertical perspective is independent of the bearing
// of the lamp or the stars. All three illumination paths share this flow.
vec2 coordsFor(vec3 d){
  return vec2(.5-atan(d.y,d.x)/tau,acos(clamp(d.z,-1.,1.))*.31830988618);
}
vec3 sampleLayer(sampler2D source,vec2 at){
  vec2 dx=dFdx(at),dy=dFdy(at);
  dx.x-=floor(dx.x+.5);dy.x-=floor(dy.x+.5);
  return textureGrad(source,at,dx,dy).rgb;
}
// Project wisps of shadow back to the setting sun. The direction is
// continuous all the way around the disc, including at the azimuth seam.
// The same humidity field moves across the light in the reflection probe.
float sunFan(vec3 ray,float distance){
  vec3 lateral=normalize(vec3(-sun.y,sun.x,0.));
  vec3 vertical=cross(sun,lateral);
  vec2 slope=vec2(dot(ray,lateral),dot(ray,vertical));
  vec2 unit=slope/max(.0001,length(slope));
  // Look up cloud transmission on a shell between the sun and the eye.
  // Extend it into the air, attenuating where a nearby cloud is opaque.
  vec3 sampleRay=normalize(sun+.097*(unit.x*lateral+unit.y*vertical));
  vec2 projection=coordsFor(sampleRay);
  if(solar.w<0.)projection.x=1.-projection.x;
  vec3 paths=textureLod(transport,projection,0.).rgb;
  vec3 p=vec3(.39+.083*unit,.15+.0037*time);
  float thick=.52*textureLod(vapor,p,0.).r+.3*textureLod(vapor,p*3.39+.32,0.).r+
    .18*textureLod(vapor,p*7.61+.82,0.).r;
  float shaft=smoothstep(.259,.731,thick+.132*(paths.r-paths.g));
  float spread=smoothstep(.009,.083,distance)*(1.-smoothstep(.19,.698,distance));
  float column=smoothstep(-.034,.137,-slope.y);
  return spread*column*(shaft-.22);
}

// Preserve cloud ridges at small viewing angles. The three octaves
// describe folds of the same volume at successively smaller scales.
// Attach the folds to the moving deck, never to the lens or the Sun.
vec3 cloudPath(vec3 d,vec2 st){
  vec3 paths=sampleLayer(transport,st);
  float near=smoothstep(.031,.163,-d.z);
  float angle=max(length(dFdx(d)),length(dFdy(d)));
  if(near>.001){
    vec3 p=d*vec3(3.683,3.588,8.48)+.175;
    float low=textureLod(vapor,p,0.).x-.5;
    float mid=textureLod(vapor,p*2.611+.5,0.).x-.5;
    float high=textureLod(vapor,p*6.831+.835,0.).x-.5;
    float v=.58*low+.31*mid*(1.-smoothstep(.00073,.00287,angle))
      +.151*high*(1.-smoothstep(.00039,.00113,angle));
    vec2 px=1./vec2(textureSize(transport,0));
    vec2 bend=vec2(1.52*mid+2.99*low,v*7.9);
    vec3 centre=textureLod(transport,st+px*bend,0.).rgb;
    // Recover local contrast without drawing hard dark borders around
    // the brighter cloud tops. Bound the slope at isolated city gaps.
    vec3 sides=textureLod(transport,st+px*vec2(.71,1.42),0.).rgb+
      textureLod(transport,st-px*vec2(.71,1.42),0.).rgb;
    vec3 slope=clamp(2.*paths-sides,vec3(-.25),vec3(.25));
    vec3 contrast=.38*slope+(centre-paths)*.54;
    float gain=(1.-smoothstep(.00052,.00341,angle))*near;
    paths+=gain*(contrast+v*(.029+abs(slope)*.387));
  }
  return clamp(paths,vec3(0.),vec3(1.));
}
vec3 clearAir(vec3 ray,vec3 d,vec2 st,vec3 air,float facing){
  vec3 paths=cloudPath(d,st);
  paths*=paths;
  float day=solar.x;
  float warm=solar.z;
  float down=-ray.z;
  float layer=smoothstep(.03,.065,down);
  float low=exp(-max(.0,ray.z+.035)*16.);
  float forward=pow(max(0.,facing),6.);
  float twilight=1.-smoothstep(.0,.11,sun.z);
  float haze=smoothstep(.04,.44,down);
  vec3 sky=air*(.65+.52*warm);
  // A diffuse term for secondary scattering in the troposphere.
  sky+=cloudFill*(.034+.092*low);
  sky+=cloudBeam*vec3(1.,.67,.65)*low*(.024+.11*warm);
  // A cool, high cirrus layer opens the morning. The evening light
  // travels through a deeper layer of haze beneath it.
  float band=1.-smoothstep(-.032,.128,ray.z);
  vec3 early=vec3(.62,.95,1.51)+vec3(.44,-.09,-.26)*band;
  vec3 late=vec3(.96,.54,.74)+vec3(.45,-.04,-.20)*band;
  sky*=mix(vec3(1.),mix(late,early,morning),warm);
  float cirrus=paths.g*(1.-smoothstep(.013,.031,down));
  sky+=cirrus*(cloudFill*.52+cloudBeam*(.29+forward*.47));
  if(layer>0.){
    float direct=mix(paths.r,paths.b,day);
    float scatter=pow(max(0.,facing),3.)*warm;
    float cusp=smoothstep(.119,.638,direct)*(1.-smoothstep(.32,.748,paths.g));
    vec3 shade=mix(vec3(1.),vec3(.733,.743,.984),warm*(1.-morning*.68));
    vec3 billows=cloudFill*(paths.g+.05)*shade+cloudBeam*direct*(1.+forward*.65);
    billows+=cusp*scatter*vec3(.59,.329,.064);
    billows*=.946+.093*direct;
    vec3 hazeColor=cloudFill*(.54-.48*haze)+cloudBeam*(.029+.05*forward)*(1.-haze);
    float limb=exp(-max(.0,down-.038)*21.);
    vec3 distant=mix(hazeColor,sky,limb);
    sky=mix(sky,billows+distant,layer);
  }
  float r=length(ray-sun);
  float w=clamp(fwidth(r),.000045,.0017);
  float halo=1./(1.+r*r*42.);
  float visible=smoothstep(-.068,-.031,sun.z)*(1.-smoothstep(.029,.073,down));
  vec3 beam=mix(vec3(1.,.978,.941),vec3(1.,.298+.22*morning,.084+.151*morning),twilight);
  sky+=beam*(halo*halo*(.42+.69*warm)+2.32/(1.+r*r*870.))*visible;
  vec3 tone=filmSky(sky);
  // Amber light fans through breaks in the distant bank. Suppress the
  // extra path when the nearer, volumetric bank already supplies it.
  float show=warm*smoothstep(-.079,-.027,sun.z)*(1.-.84*bank.z);
  if(r<.70&&show>.001){
    float softness=1.-smoothstep(.32,.74,paths.g);
    float intensity=show*sunFan(ray,r)*(.18+.82*softness);
    tone+=vec3(.232,.173,.091)*intensity;
  }
  // The disc is smaller than the bloom and stays stationary above the
  // translating mist, right down to its disappearance at the curved limb.
  float core=(1.-smoothstep(.0058-w,.0058+w,r));
  float soft=1./(1.+r*r*6100.);
  tone+=vec3(1.,.83,.64)*visible*(core+(.29+.15*warm)*soft);
  return min(tone,vec3(1.));
}
// The depth chart uses the same rays and volume as the storm panorama.
// R is eye distance over 26 km. G and B measure local exposure and
// density, weighted by the share of the light that reaches the viewer.
vec3 stormLight(vec3 ray,vec3 bearing){
  vec2 st=coordsFor(bearing);
  vec3 front=sampleLayer(anvil,st);
  float night=climate.z;
  float warm=solar.z;
  float angle=max(length(dFdx(ray)),length(dFdy(ray)));
  vec3 cell=vec3(.39,.5,.5);
  float structure=0.;
  if(stormDepth>.0001){
    cell=textureLod(bankView,st,0.).rgb;
    // Sharpen lit rims on the lobes. Displace the finest scale of the
    // panorama only, with the noise field fixed to the moving cloud.
    vec3 loc=bearing*vec3(3.9,3.8,5.91);
    float v=.56*(textureLod(vapor,loc+.41,0.).x-.5)
      +.31*(textureLod(vapor,loc*2.7+.315,0.).x-.5)
      +.13*(textureLod(vapor,loc*7.7+.19,0.).x-.5);
    float fine=1.-smoothstep(.0008,.0032,angle);
    float edge=cell.g-.435*cell.b-.186;
    vec2 px=1./vec2(textureSize(anvil,0));
    vec3 centre=textureLod(anvil,st+px*vec2(v*2.965,v*6.86),0.).rgb;
    vec3 flanks=textureLod(anvil,st-px*vec2(.71,1.52),0.).rgb+
      textureLod(anvil,st+px*vec2(.71,1.52),0.).rgb;
    vec3 prec=.467*clamp(2.*front-flanks,vec3(-.16),vec3(.16));
    structure=stormDepth*fine*(.554*edge+.38*v);
    front+=stormDepth*fine*(prec+.53*(centre-front));
    front=max(vec3(.004),front*(1.+.282*structure));
  }
  float light=dot(front,vec3(.25,.62,.13));
  float hot=smoothstep(.16,.76,light);
  float sunward=pow(max(0.,dot(ray,sun)),4.);
  vec3 cloud=front*mix(vec3(1.13,1.15,1.14),vec3(.26,.34,.52),night);
  cloud*=vec3(1.,1.-.20*warm,1.-.36*warm);
  cloud+=vec3(.45,.16,.08)*warm*hot*(.46+.76*sunward);
  if(climate.w>.001){
    // Project the discharge onto a vertical plane at the storm's bearing.
    vec3 right=normalize(vec3(strike.y,-strike.x,0.));
    vec3 up=cross(right,strike);
    float facing=dot(ray,strike);
    vec2 p=vec2(dot(ray,right),-dot(ray,up))/(max(.25,facing)*discharge.x);
    vec2 uv=p+vec2(.5,.19);
    // Let the middle of the leader bend with the cell without moving
    // either contact point. Vary that bend across successive storms.
    float bend=sin(leader*9.237)*.116;
    uv.x-=bend*smoothstep(.04,.46,uv.y)*(1.-smoothstep(.48,.97,uv.y));
    float t=discharge.y;
    float base=exp(-dot(p,p*vec2(8.,18.)));
    vec2 gap=p-vec2(.02,.31);
    float veil=exp(-dot(gap,gap*vec2(20.,4.)));
    vec2 foot=p-vec2(discharge.z,.69);
    float pool=exp(-dot(foot,foot*vec2(16.,47.)));
    float haze=0.;
    float arc=0.;
    float visibility=1.;
    float local=1.;
    float bounce=0.;
    if(stormDepth>.0001&&facing>.55){
      // Anchor both ends at the cloud surface. The channel emerges from
      // behind the upper shelf and descends back into the lower deck.
      vec3 drift=bearing-ray;
      vec3 lower=strike+discharge.x*(discharge.z*right-.69*up);
      float a=textureLod(bankView,coordsFor(normalize(strike+drift)),0.).r;
      float b=textureLod(bankView,coordsFor(normalize(lower+drift)),0.).r;
      float burial=.108*(1.-smoothstep(.065,.265,uv.y))+.152*smoothstep(.706,.948,uv.y);
      float depth=mix(min(a,.72),min(b,.71),smoothstep(.29,.83,uv.y));
      float stepIn=cell.r-depth;
      float reach=1./(1.+stepIn*stepIn*59.);
      float through=smoothstep(-.068,.060,stepIn+.048-burial+.018*structure);
      float occlusion=(.094+.906*through)*(1.-.19*cell.b);
      visibility=mix(1.,occlusion,stormDepth);
      float exposed=smoothstep(.006,.849,cell.g+.364*structure);
      float edge=.266+.973*exposed+.198*cell.b;
      local=mix(1.,(.155+1.348*reach)*edge,stormDepth);
      bounce=stormDepth*(.52+.48*night)*reach*edge*edge*
        (.29*base+.173*pool+.016*veil+.037*exp(-dot(gap,gap)*1.62));
    }
    if(facing>.65&&all(greaterThan(uv,vec2(0.)))&&all(lessThan(uv,vec2(1.)))){
      if(mod(leader,8.)>3.5)uv.x=1.-uv.x;
      vec2 tile=vec2(mod(leader,2.),mod(floor(leader*.5),2.));
      vec2 ink=(tile+uv)*512./vec2(textureSize(leaders,0));
      vec3 bolt=textureLod(leaders,ink,0.).rgb;
      float scatter=textureLod(leaders,ink,4.).b;
      float bloom=textureLod(leaders,ink,5.75).b;
      float edge=max(abs(uv.x-.5),abs(uv.y-.5));
      float mist=1.-smoothstep(.429,.50,edge);
      float reach=smoothstep(uv.y-.17,uv.y+.03,(t+.155)*7.5);
      float forks=exp(-max(0.,t)*4.7);
      float core=.15+.85*smoothstep(-.075,.01,t);
      float transmission=(1.-.38*hot)*(1.-.57*smoothstep(.77,.949,uv.y));
      arc=(bolt.r*2.83*core+bolt.g*1.76*forks)*reach*transmission*mist*visibility;
      haze=(bolt.b*.58+scatter*1.07+bloom*(.67+2.31*light))*reach*transmission*mist;
      haze*=.63*visibility+.37*local;
    }
    // Light leaks through thinner veils and catches the denser cloud edges.
    float pulse=climate.w*smoothstep(.55,.88,facing);
    float rim=smoothstep(.08,.47,light)*(1.-smoothstep(.49,.85,light));
    float sheet=(.13+1.12*rim)*(.44*base+.36*pool+.17*veil);
    sheet+=night*(.1*base+.17*pool+.13*veil)*(.5+light);
    // Compress the broad illumination before adding the hot core. Keep
    // shadow detail inside a bright cell, especially in the daytime.
    vec3 fill=vec3(.485,.597,1.22)*sheet*local+vec3(.47,.601,1.31)*haze;
    fill+=vec3(.429,.425,1.22)*bounce;
    cloud+=(1.-min(cloud,.997))*(1.-exp(-1.425*pulse*fill));
    cloud+=pulse*vec3(.831,.931,1.083)*arc;
  }
  return min(vec3(1.),cloud);
}
vec3 sunlit(vec3 ray,float travel,vec3 air,vec3 chartLight){
  float height=max(.0,-ray.z-.038);
  vec3 d=normalize(ray+vec3(-travel,0.,0.)*height);
  vec2 st=coordsFor(d);
  vec3 base=vec3(0.);
  if(climate.y<.9999){
    if(climate.z<.9999){
      vec2 mapped=vec2(solar.w<0.?1.-st.x:st.x,st.y);
      base=clearAir(ray,d,mapped,air,dot(ray,sun));
    }
    if(climate.z>.0001){
      vec3 city=sampleLayer(midnight,st);
      base=mix(base,nocturne(ray,city,chartLight),climate.z);
    }
  }
  if(climate.y>.0001){
    // High towers drift against the moving undercast even above the horizon.
    vec3 q=normalize(d+vec3(-1.,0.,0.)*(.064*travel));
    vec3 storm=stormLight(ray,q);
    base=mix(base,storm,climate.y);
  }
  return base;
}
// COAST
// SCENES

// Fan the scattered light out from the actual solar disc. Rays are fixed
// in the sky even when a visitor turns the camera under the wing.
vec3 cloudBreak(vec3 color,vec3 ray){
  if(bank.z<.001)return color;
  vec4 fog=texture2D(bankView,.5+.5*corner);
  color=sqrt(color*color*(1.-fog.a)+2.*fog.rgb*fog.rgb);
  float r=length(sun-ray);
  if(r<1.){
    vec2 slope=vec2(ray.x*sun.y-ray.y*sun.x,ray.z-sun.z);
    float angle=atan(slope.y,-slope.x);
    float energy=exp(-4.3*r)*smoothstep(.0,.075,r)*smoothstep(-.05,.121,-slope.y);
    float shift=phenomena.y*.00075;
    float field=.83*textureLod(vapor,vec3(angle*.432,.64,.367+shift),0.).r
      +.54*textureLod(vapor,vec3(angle*.96,.02,.768+shift),0.).r
      +.25*textureLod(vapor,vec3(angle*1.72,.22,.46),0.).r-.45;
    float shafts=energy*clamp(field,.0,1.)*.235*(1.+.48*fog.a);
    color+=bank.z*cloudBeam*(shafts+.033/(1.+r*r*130.))*(1.-smoothstep(.6,1.,r));
  }
  return color;
}
vec3 solarSphere(vec3 ray,float s,float phase,float pan){
  float horizontal=clamp(dot(ray.xy,sun.xy)/max(.00001,length(ray.xy)*length(sun.xy)),-1.,1.);
  vec3 air=skyLight(ray,horizontal);
  // The stars don't translate with the clouds. Resolve them once across
  // both halves of a panorama blend and all active weather layers.
  vec3 chartLight=vec3(0.);
  if((climate.z>.0001&&climate.y<.9999)||skies.x>.0001||skies.z>.0001)
    chartLight=stars(ray);
  vec3 color=vec3(0.);
  int passes=pan>.0001?2:1;
  for(int i=0;i<passes;i++){
    float path=i==0?s:s-sign(phase)*.705;
    color=mix(color,sunlit(ray,path,air,chartLight),i==0?1.:pan);
  }
  color=metropolis(ray,color);
  color=polar(ray,color);
  if(skies.x>.0001)color=mix(color,twilightRidge(ray,color,chartLight),skies.x);
  if(skies.y>.0001)color=mix(color,sunshower(ray,color),skies.y);
  if(skies.z>.0001)color=mix(color,skyEclipse(ray,color,chartLight),skies.z);
  return color;
}
