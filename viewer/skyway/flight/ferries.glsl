varying vec3 ray,screen;
varying vec2 km,deck;
varying vec4 hull;

#ifdef BOAT_VERTEX
attribute vec4 course;
attribute float size;
uniform float passage;
uniform sampler2D courseData;
vec4 channel(float s){
  float t=clamp(s,0.,1.)*511.;
  int i=min(510,int(t));
  int k=int(course.x);
  return mix(texelFetch(courseData,ivec2(i,k),0),texelFetch(courseData,ivec2(i+1,k),0),t-float(i));
}
void main(){
  float along=fract(course.w+passage*course.z/course.y)*course.y;
  float span=min(320.+2.77*size,.38*course.y);
  float tail=max(0.,position.x-1.)*span/27.;
  // Keep the entire hull in a single tangent plane.
  vec4 point=channel((along-tail)/course.y);
  float fore=clamp(1.-position.x,0.,2.);
  float width=(.44*size+11.+.278*tail)*position.y;
  float local=(fore-1.)*size;
  km=(point.xy+point.zw*local+vec2(-point.w,point.z)*width)*.001;
  deck=vec2(tail-local,width);
  float ramp=smoothstep(.0,.6*size+39.,min(along,course.y-along));
  hull=vec4(size,span,ramp,along);
  mat2 bearing=mat2(chart.z,-chart.w,chart.w,chart.z);
  vec2 delta=bearing*(km-chart.xy);
  ray=vec3(delta,.002-survey.x-dot(delta,delta)/12742.)-.001*cameraPosition;
  gl_Position=projectionMatrix*vec4(mat3(viewMatrix)*ray,1.);
  screen=gl_Position.xyw;
  gl_Position.z=gl_Position.w-.002*max(2.4,survey.z);
}
#else
uniform float dusk;
uniform vec4 bank;
uniform sampler2D bankView;
uniform highp sampler3D vapor;
void main(){
  vec3 d=normalize(ray);
  float dist=length(ray);
  float size=hull.x,span=hull.y;
  float night=climate.z;
  float warm=solar.z;
  vec2 pixel=max(vec2(.07),fwidth(deck));
  float width=.127*size;
  float x=deck.x,y=abs(deck.y);
  float t=x/size;
  float behind=clamp(t-.35,0.,1.);
  float depth=clamp((x-.35*size)/span,0.,1.);
  float life=hull.z*smoothstep(.0,.17,hull.w/span-depth);
  float alpha=structures.x*approachWeight(km,d)*climate.x*life*(1.-dusk);
  alpha*=1.-.86*skies.y;
  if(alpha<.001)discard;
  float noise=textureLod(vapor,vec3(km*1.572,.53),0.).r;
  float fine=textureLod(vapor,vec3(km*4.74,.35+time*.021),0.).r;
  float chop=.63*noise+.37*fine;
  // Prop wash and two diverging bow waves with a broken outer crest.
  float halfAngle=.192+.095*chop;
  float side=width+max(0.,x)*halfAngle;
  float jitter=depth*(chop-.5)*size*.62;
  float breadth=1.96+.041*size+.021*x;
  float f=max(pixel.y,.17*pixel.x);
  float band=1.-smoothstep(-.48*f,.58*f,abs(y-side+jitter)-breadth);
  band*=min(1.,2.*breadth/f)*(.22+.78*chop);
  float jet=width*(.68+behind*.61)+max(x,0.)*.065;
  float bubbles=1.-smoothstep(.0,jet*2.+.45*f,abs(deck.y+.61*jitter));
  float wave=.62*band*(1.-depth)+bubbles*(.27+.66*chop)*min(1.,1.37*jet/f);
  wave*=smoothstep(-.21,.56,t)*(1.-smoothstep(.19,1.,depth));
  float beam=width*(1.-.91*smoothstep(.19,.53,-t));
  vec2 edge=vec2(abs(x)-.505*size,y-beam);
  vec2 cover=1.-smoothstep(-pixel*.54,pixel*.54,edge);
  cover*=min(vec2(1.),vec2(size,2.*beam)/pixel);
  float ship=cover.x*cover.y;
  if(ship+wave<.001)discard;
  if(bank.z>.001)alpha*=1.-texture2D(bankView,.5+.5*screen.xy/screen.z).a;
  alpha*=(1.-cumulus(d).g);
  float fog=groundFog(dist);
  vec3 foam=mix(vec3(.86,.959,1.),vec3(.183,.29,.376),night);
  float tint=smoothstep(82.,90.,size)*(1.-smoothstep(100.,120.,size));
  float cargo=step(124.,size);
  float rim=smoothstep(.47,.86,y/width);
  vec3 roof=mix(vec3(.944,.961,.93),vec3(.918,.355,.043),tint*rim);
  if(cargo>.0){
    float box=smoothstep(.08,.27,abs(fract(7.5*t)-.5));
    vec3 goods=mix(vec3(.626,.206,.113),vec3(.154,.307,.412),step(.5,fract(3.75*t)));
    roof=mix(vec3(.243,.28,.325),goods,.93*box);
    roof=mix(roof,vec3(.87,.86,.776),smoothstep(.25,.34,t));
  }else{
    float glass=smoothstep(.15,.199,abs(t))*(1.-smoothstep(.27,.34,abs(t)));
    roof*=1.-.68*glass*(1.-smoothstep(.51,.89,y/width));
  }
  float light=1.-smoothstep(-.058,.083,sun.z);
  vec3 water=foam*mix(vec3(1.),vec3(.979,.625,.371),warm*(1.-night));
  vec3 color=mix(roof,vec3(.156,.237,.369),night);
  float bulbs=.56+.57*rim+.44*smoothstep(.21,.41,abs(t));
  color+=light*mix(vec3(.738,.889,1.),vec3(1.,.582,.19),tint)*bulbs*(1.-.71*cargo);
  color=mix(water,color,smoothstep(.04,.44,ship));
  color=mix(color,mix(groundHaze(),vec3(.077,.149,.223),night),fog*.74);
  gl_FragColor=vec4(color,alpha*min(1.,.84*wave+ship));
}
#endif
