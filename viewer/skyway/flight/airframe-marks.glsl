// Cut the 1.72-turn stripe from the same x stations and 56 mm axial
// width as fan_parts in src/machinery.py. Integrate across one pixel:
// distant hubs retain the mean paint coverage instead of sparkling.
float spinnerPaint(vec3 p){
  const float turns=1.72;
  const float pitch=turns/.469;
  const float halfWidth=.028*pitch;
  vec3 dx=dFdx(p),dy=dFdy(p);
  vec2 slope=vec2(-p.z,p.y)/(2.*PI*max(.0001,dot(p.yz,p.yz)));
  vec2 angleStep=vec2(dot(dx.yz,slope),dot(dy.yz,slope));
  float phase=atan(p.z,p.y)/(2.*PI);
  float station=(p.x-.731)*pitch;
  float turn=phase+floor(station-phase+.5);
  float dist=abs(station-turn);
  float w=max(.001,length(vec2(dx.x,dy.x)*pitch-angleStep)+.059*rotorExposure);
  float coverage=clamp((halfWidth+.5*w-dist)/w,0.,min(1.,2.*halfWidth/w));
  float tip=max(.001,length(angleStep)*.55);
  float ends=smoothstep(-tip,tip,min(turn,turns-turn));
  float average=2.*halfWidth*smoothstep(-w,w,min(station,turns-station));
  return mix(ends*coverage,average,smoothstep(.55,1.04,w));
}

// The coarse volume probes cannot resolve the aperture between individual
// blades. Estimate the solid angle of the nacelle mouth from each point on
// the fan, so the titanium catches a moving arc of the sky inside the duct.
vec3 fanReturn(vec3 mouth,vec3 n,vec3 eye){
  float range=length(mouth);
  vec3 axis=mouth/range;
  float cone=range*inversesqrt(range*range+1.5*1.5);
  float arc=smoothstep(cone-.43,cone+.13,dot(axis,reflect(-eye,n)));
  float diffuse=max(0.,dot(n,axis))*(1.-cone);
  vec3 ambient=mix(groundGain,skyGain,.5+.49*axis.z);
  float chord=-frame.w-2.;
  float pixel=min(.46,max(.009,fwidth(chord)));
  float edge=(1.-smoothstep(.0,.052+.52*pixel,chord))*(.047/(.047+.52*pixel));
  float broad=(1.-smoothstep(.018,.28,chord));
  float reach=.29+.71*max(0.,dot(-sheet.xyz,eye));
  return ambient*(vec3(.053,.056,.061)*diffuse+vec3(.021,.024,.031)*arc
    +vec3(.143,.15,.167)*reach*(edge+.172*broad));
}

// At 22 radians/second a 1/94 s exposure covers 89% of a blade pitch.
// Integrate that part against the azimuthal mean instead of making the
// 24-blade fan strobe or appear to reverse at different refresh rates.
vec3 exposeFan(vec3 paint,vec3 mouth,vec3 shaft){
  vec3 radial=shaft*dot(mouth,shaft)-mouth;
  float span=smoothstep(.403,1.475,length(radial));
  vec3 fill=mix(groundGain,skyGain,.5-.33*radial.z);
  float sun=max(0.,dot(-shaft,sunDirection));
  float diffuse=1.+.54*span-.31*radial.z-.107*radial.y;
  vec3 mean=vec3(.0136,.0145,.016)*fill*diffuse;
  mean*=1.+.41*climate.x*(1.-smoothstep(.0,.32,sunDirection.z));
  mean+=sunlight*sun*max(.0,.54-.31*dot(sunDirection,radial))*.017;
  return mix(paint,mean,rotorExposure*.894);
}

// The barrel atlas uses the angle about z=6.35 m. Across the radome the
// entire section can lie below that point, folding the four strike strips
// over each other. Use the actual nose axis and fit the paths in skin.py
// in this local polar chart. The outer joint and rivets are real geometry.
float noseStrips(vec3 p){
  float x=p.x;
  vec2 section=vec2(abs(p.y),p.z-4.78442);
  float angle=atan(section.y,max(.0001,section.x));
  vec4 strip=vec4(-.8322,-.18928,.37311,.94897)
    +x*(vec4(.02478,.02491,.29656,.28613)
    +x*(vec4(0.,0.,-.57725,-.3569)+x*vec4(0.,0.,.26663,.13984)));
  vec4 dist=(angle-strip)*length(section);
  vec4 width=max(fwidth(dist),vec4(.001));
  vec4 end=vec4(1.1673,1.2144,1.2625,1.2998);
  float dx=max(.001,.55*fwidth(x));
  vec4 coverage=min(vec4(1.),.0074/width)*exp(-3.4*dist*dist/(.000048+width*width));
  vec4 trim=smoothstep(vec4(-dx),vec4(dx),min(end-x,vec4(x-.178)));
  return .245*dot(coverage,trim);
}
