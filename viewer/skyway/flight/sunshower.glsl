float normalFalloff(float z,float s){return exp(-z*z/(s*s));}
vec3 prism(float a){
  float red=normalFalloff(a-.013,.0125);
  float green=normalFalloff(a+.0003,.0122);
  float blue=normalFalloff(a+.0139,.0128);
  return vec3(1.42*red+.091*green+.304*blue,.96*green+.105*red+.075*blue,1.05*blue+.24*green);
}
vec3 sunshower(vec3 d,vec3 prev){
  // Looking away from the sun, towards the receding rain curtain.
  float t=ages.y;
  float run=fract(time/44.+.5)-.5;
  float pan=smoothstep(.207,.5,abs(run));
  vec3 wind=vec3(.107,0.,0.);
  vec3 layer=normalize(d-wind*run);
  vec3 cloud=sampleLayer(anvil,coordsFor(layer));
  if(pan>.0001){
    vec3 incoming=normalize(d-wind*(run-.5*sign(run)));
    cloud=mix(cloud,sampleLayer(anvil,coordsFor(incoming)),pan);
  }
  float lit=dot(cloud,vec3(.265,.64,.095));
  float sway=dot(normalize(d.xy+1e-8),vec2(.658,.753));
  vec3 storm=vec3(.072,.113,.163)+cloud*vec3(.616,.765,.903);
  float water=exp(-abs(d.z+.04)*5.);
  vec3 base=mix(storm,prev,.087+.19*smoothstep(.22,.62,d.z));
  base=mix(base,vec3(.537,.626,.76),(.026+.164*water));
  // Rain fades into the lower deck, with mica-like specular hits at the break.
  float cell=textureLod(vapor,d*vec3(.085,.089,.164)+vec3(.2,.76,.19),0.).x;
  float floorLight=smoothstep(.07,.24,-d.z+cell*.101);
  vec3 deck=mix(vec3(.147,.184,.284),prev*vec3(1.065,.97,.894),.35+.64*smoothstep(.314,.774,cell));
  base=mix(base,deck,.86*floorLight);
  float warmth=pow(clamp(.64-.81*sway+.17*cell,0.,1.),4.);
  vec3 key=vec3(1.,.693,.384)*warmth;
  base+=key*(.236+.116*lit+.257*floorLight)*(1.-smoothstep(-.02,.16,d.z));
  float drift=d.x+.17*d.z+.123*d.y-.084*time;
  vec3 q=vec3(drift*.94,.58,d.z*.077);
  float curtain=.55*textureLod(vapor,q*.2,0.).x+.26*textureLod(vapor,q*.99,0.).x+.19*textureLod(vapor,q*4.3,0.).x;
  float streaks=smoothstep(.35,.693,curtain)*(.118+.22*lit)*water;
  base=mix(base,vec3(.63,.675,.712)+key*.123,streaks);
  // Primary, inverted secondary, Alexander's dark band.
  float angle=acos(clamp(-dot(d,bowSun),-1.,1.));
  float a=angle-.7206;
  float inner=1.-smoothstep(-.013,.018,a);
  float litArc=.22+.78*smoothstep(.046,.59,t);
  float avail=clamp(.53+.54*curtain+.05*cell,.2,.96)*litArc;
  float outer=smoothstep(.14,.213,a);
  float gap=clamp(1.-inner-outer,.0,1.);
  vec3 spread=vec3(.87,.968,1.)*.054*inner;
  vec3 spectrum=.209*prism(a*1.52)+.051*prism((.178-a)*.89);
  float arcGain=(1.05-.57*lit)*(.83+.17*t);
  float scale=1.-smoothstep(.231,.44,-d.z);
  float edge=smoothstep(.0,.11,d.z)*.22;
  vec3 clear=max(vec3(.0),base*(1.-gap*.14*avail)-.022*gap);
  vec3 sunlight=vec3(.996,.92,.913);
  vec3 color=clear+(spread*sunlight+spectrum*arcGain)*avail*scale*(1.-edge);
  color=((color-.39)*1.122+.373)*vec3(.98,1.,1.014);
  float amber=1.-smoothstep(.025,.435,bowSun.z);
  color*=mix(vec3(1.),vec3(1.06,.782,.701),amber);
  color+=amber*key*.22*water;
  return clamp(color,vec3(.01),vec3(1.));
}
