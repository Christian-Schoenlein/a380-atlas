// Paired vertices along each sampled path. Sample the same metre grid
// and elevation as the travelling lights, including on divided roads.
varying vec3 ray,mark;
varying vec4 paving;
#ifdef ROAD_VERTEX
uniform sampler2D harbour,routeMap;
void main(){
  int i=int(position.x);
  vec4 a=texelFetch(routeMap,ivec2(i%256,i/256),0);
  vec2 dir=normalize(a.zw);
  vec2 pt=a.xy+position.y*vec2(dir.y,-dir.x);
  vec2 xy=.001*pt-vec2(23.3,1.6);
  vec2 r=mat2(chart.z,-chart.w,chart.w,chart.z)*(xy-chart.xy);
  float relief=max(0.,textureLod(harbour,harbourUV(xy),2.64).a*1.02-.384);
  ray=vec3(r,relief-survey.x-dot(r,r)/12742.)-.001*cameraPosition;
  gl_Position=projectionMatrix*vec4(mat3(viewMatrix)*ray,1.);
  gl_Position.z=gl_Position.w-.002*max(2.4,survey.z);
  mark=vec3(position.y,abs(position.y),position.z*30.);
  paving=vec4(xy,1.-smoothstep(10200.,14380.,length(a.xy)),.5+.5*dir.x*dir.y);
}
#else
uniform sampler2D approach;
uniform vec3 structures;
void main(){
  float lateral=abs(mark.x),width=mark.y;
  vec3 d=normalize(ray);
  float weight=approachWeight(paving.xy,d)*climate.x*structures.z;
  weight*=paving.z*(1.-smoothstep(7.6,14.7,length(ray)));
  weight*=smoothstep(.032,.198,sun.z)*(1.-skies.y)*(1.-dusk);
  float shade=cumulus(normalize(d+vec3(sun.xy,0.)*.195)).g;
  weight*=pow(max(0.,1.-cumulus(d).g),2.32);
  if(bank.z>.001)weight*=1.-texture2D(bankView,gl_FragCoord.xy/screenSize).a;
  vec2 uv=.5+atan((paving.xy+vec2(23.3,1.6))/8.)*vec2(.43478261,-.43478261);
  vec2 soil=texture2D(approach,uv).rg;
  // Do not paint over the tree tops alongside the road.
  weight*=1.-smoothstep(.14,.68,soil.r)*.88;
  float px=max(.18,fwidth(mark.x));
  float segment=max(.2,fwidth(mark.z));
  float edge=width-lateral;
  float curb=1.-smoothstep(.03,px+.16,abs(edge-.63));
  float paint=1.-smoothstep(0.,px,abs(mod(mark.x+1.79,3.58)-1.79));
  float dash=mix(1.-smoothstep(2.-.42*segment,2.+.42*segment,abs(mod(mark.z,12.)-6.)),
                 .33,smoothstep(3.,11.,segment));
  float median=1.-smoothstep(.0,.32+px,lateral);
  float wide=step(6.7,width);
  float apron=1.-smoothstep(.2,1.48+px*.4,edge);
  float strip=mix(paint*dash,median,.45*wide);
  float white=(.287*curb+.19*strip)/(.63+px);
  float warm=wide*median*.124/(.51+px);
  float surface=.302+.019*paving.w+.19*(soil.g-.42)+white;
  vec3 asphalt=vec3(surface+warm,surface+.54*warm,surface+.011);
  asphalt*=1.-.39*shade;
  asphalt*=1.-.43*apron;
  asphalt=mix(asphalt,groundHaze(),groundFog(length(ray)));
  gl_FragColor=vec4(asphalt,weight*(.81-.21*apron));
}
#endif
