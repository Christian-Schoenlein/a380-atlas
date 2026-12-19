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
uniform float sidereal,leader,morning;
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
vec3 stars(vec3 d){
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
vec3 nocturne(vec3 d,vec3 color){
  float air=smoothstep(-.006,.145,d.z);
  if(d.z<-.008)return color;
  float r=length(d-moon);
  float blur=clamp(fwidth(r),.000045,.0019);
  color+=stars(d)*air;
  color+=vec3(.64,.79,1.)*(.074/(1.+r*r*144.)+.36/(1.+r*r*11200.));
  if(r<.012){
    vec3 n=(d-moon)/.0067;
    vec3 coord=n*.027+.3;
    float mare=textureLod(vapor,coord,0.).r*.7+textureLod(vapor,coord*4.8,0.).r*.3;
    float fall=sqrt(max(0.,1.-dot(n,n)));
    float rim=1.-smoothstep(.0067-blur,.0067+blur,r);
    vec3 disk=vec3(1.,.991,.93)*(.61+mare*.45+fall*.17);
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
vec3 clearAir(vec3 ray,vec2 st,vec3 air,float facing){
  vec3 paths=sampleLayer(transport,st);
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
  if(down<.03){
    sky+=paths.g*(cloudFill*.52+cloudBeam*(.29+forward*.47));
  }
  if(layer>0.){
    float direct=mix(paths.r,paths.b,day);
    vec3 billows=cloudFill*(paths.g+.05)+cloudBeam*direct*(1.+forward*.65);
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
  // The disc is smaller than the bloom and stays stationary above the
  // translating mist, right down to its disappearance at the curved limb.
  float core=(1.-smoothstep(.0058-w,.0058+w,r));
  tone+=vec3(1.,.83,.64)*visible*(core+(.29+.15*warm)/(1.+r*r*6100.));
  return min(tone,vec3(1.));
}
vec3 stormLight(vec3 ray,vec3 front){
  float night=climate.z;
  float warm=solar.z;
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
    float t=discharge.y;
    float base=exp(-dot(p,p*vec2(9.,19.)));
    vec2 gap=p-vec2(.02,.31);
    float veil=exp(-dot(gap,gap*vec2(23.,5.)));
    vec2 foot=p-vec2(discharge.z,.69);
    float pool=exp(-dot(foot,foot*vec2(19.,59.)));
    float haze=0.;
    float arc=0.;
    if(facing>.65&&all(greaterThan(uv,vec2(0.)))&&all(lessThan(uv,vec2(1.)))){
      vec2 cell=vec2(mod(leader,2.),floor(leader*.5));
      vec2 st=(cell+uv)*.5;
      vec3 bolt=textureLod(leaders,st,0.).rgb;
      float scatter=textureLod(leaders,st,4.).b;
      float bloom=textureLod(leaders,st,5.75).b;
      float edge=max(abs(uv.x-.5),abs(uv.y-.5));
      float mist=1.-smoothstep(.42,.50,edge);
      float reach=smoothstep(uv.y-.17,uv.y+.03,(t+.155)*7.5);
      float forks=exp(-max(0.,t)*3.2);
      float core=.15+.85*smoothstep(-.075,.01,t);
      float transmission=1.-.52*hot;
      transmission*=1.-.74*smoothstep(.78,.97,uv.y);
      arc=(bolt.r*2.7*core+bolt.g*1.76*forks)*reach*transmission*mist;
      haze=(bolt.b*.66+scatter*1.1+bloom*(.64+2.7*light))*reach*transmission*mist;
    }
    // Light leaks through thinner veils and catches the denser cloud edges.
    float pulse=climate.w*smoothstep(.55,.88,facing);
    float rim=smoothstep(.08,.47,light)*(1.-smoothstep(.49,.85,light));
    float sheet=(.13+1.16*rim)*(.47*base+.46*pool+.17*veil);
    sheet+=night*(.13*base+.24*pool+.17*veil)*(.5+light);
    cloud+=pulse*(vec3(.65,.71,1.)*sheet+vec3(.51,.61,1.)*haze+vec3(.94,.97,1.)*arc);
  }
  return min(vec3(1.),cloud);
}
vec3 sunlit(vec3 ray,float travel,vec3 air){
  float height=max(.0,-ray.z-.038);
  vec3 d=normalize(ray+vec3(-travel,.026*travel,0.)*height);
  vec2 st=coordsFor(d);
  vec3 base=vec3(0.);
  if(climate.y<.9999){
    if(climate.z<.9999){
      vec2 mapped=vec2(solar.w<0.?1.-st.x:st.x,st.y);
      base=clearAir(ray,mapped,air,dot(ray,sun));
    }
    if(climate.z>.0001){
      vec3 city=sampleLayer(midnight,st);
      base=mix(base,nocturne(ray,city),climate.z);
    }
  }
  if(climate.y>.0001){
    // High towers drift against the moving undercast even above the horizon.
    vec3 q=normalize(d+vec3(-1.,.115,0.)*(.064*travel));
    vec3 storm=stormLight(ray,sampleLayer(anvil,coordsFor(q)));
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
  vec3 color=sunlit(ray,s,air);
  if(pan>.0001)color=mix(color,sunlit(ray,s-sign(phase)*.705,air),pan);
  color=metropolis(ray,color);
  color=polar(ray,color);
  if(skies.x>.0001)color=mix(color,twilightRidge(ray,color),skies.x);
  if(skies.y>.0001)color=mix(color,sunshower(ray,color),skies.y);
  if(skies.z>.0001)color=mix(color,skyEclipse(ray,color),skies.z);
  return color;
}
