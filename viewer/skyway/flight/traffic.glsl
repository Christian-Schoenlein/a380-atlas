attribute vec3 car;  // speed in route steps/s, lane offset, intensity
uniform sampler2D harbour,routeMap;
uniform vec2 localMaps;
uniform vec3 structures;

vec4 waypoint(int i){
  return texelFetch(routeMap,ivec2(i%256,i/256),0);
}
void main(){
  float along=mod(position.z+time*car.x,position.y);
  int i=int(position.x)+int(floor(along));
  vec4 a=waypoint(i),b=waypoint(i+1);
  // Cubic interpolation keeps heading and position continuous on curves.
  float t=fract(along);
  vec2 stepXY=b.xy-a.xy;
  vec2 slope=mix(a.zw,b.zw,t);
  vec2 dir=normalize(slope)*sign(car.x);
  vec2 p=mix(a.xy,b.xy,t)+t*(1.-t)*mix(a.zw-stepXY,stepXY-b.zw,t);
  p+=car.y*vec2(dir.y,-dir.x);
  vec2 xy=.001*p-vec2(23.3,1.6);
  mat2 bearing=mat2(chart.z,-chart.w,chart.w,chart.z);
  vec2 relative=bearing*(xy-chart.xy);
  float relief=max(0.,textureLod(harbour,harbourUV(xy),2.64).a*1.02-.384);
  vec3 ray=vec3(relative,relief+.001-survey.x-dot(relative,relative)/12742.)-.001*cameraPosition;
  vec3 eye=mat3(viewMatrix)*ray;
  gl_Position=projectionMatrix*vec4(eye,1.);
  gl_Position.z=gl_Position.w-.002*max(2.4,survey.z);
  gl_PointSize=1.;
  printSize=vec4(0.);
  emission=body=vec2(0.);
  float w=gl_Position.w;
  if(max(abs(gl_Position.x),abs(gl_Position.y))>w*1.05||w<=.01)return;

  vec3 d=normalize(ray);
  float light=approachWeight(xy,d)*climate.x*structures.z;
  light*=(1.-cumulus(d).g)*(1.-.81*skies.y)*(1.-dusk);
  if(bank.z>.001)light*=1.-textureLod(bankView,.5+.5*gl_Position.xy/w,0.).a;
  // Fade at the ends of each route before wrapping back to its start.
  light*=smoothstep(0.,3.2,min(along,position.y-along));
  light*=1.-smoothstep(10900.,14400.,length(p));
  light*=1.-smoothstep(7.,15.4,length(ray));

  vec2 heading=bearing*dir;
  vec3 viewDir=mat3(viewMatrix)*vec3(heading,0.);
  float ppm=.0005*screenSize.y*projectionMatrix[1].y/w;
  vec2 axis=(viewDir.xy+viewDir.z*eye.xy/w)*min(.98,ppm)*3.94;
  float width=1.04+.48*min(ppm,1.);
  gl_PointSize=ceil(2.*length(axis)+6.*width);
  printSize=vec4(axis,gl_PointSize,1./width);
  float facing=smoothstep(-.45,.45,-dot(d.xy,heading));
  // At low resolution both ends would merge into one pink pixel.
  // Let the side facing the viewer dominate until the car resolves.
  vec2 visible=mix(vec2(facing,1.-facing),vec2(1.),smoothstep(.085,.218,ppm));
  // In daylight a roof occupies much less than a pixel at the wider
  // window angles. Integrate its area and let it vanish with distance.
  float roof=fract(.19424*position.z+.2717*position.x);
  float size=length(axis);
  float brightness=mix(.09,.87,smoothstep(.33,.86,roof));
  float shade=cumulus(normalize(d+vec3(sun.xy,0.)*.195)).g;
  body=vec2(light*smoothstep(.032,.198,sun.z)*min(.88,size*size*.61),brightness*(1.-.49*shade));
  light*=localMaps.x*(1.-smoothstep(-.046,.028,sun.z));
  emission=light*car.z*smoothstep(.009,.229,ppm)*visible*vec2(.28+.743*facing,.89-.695*facing);
}
