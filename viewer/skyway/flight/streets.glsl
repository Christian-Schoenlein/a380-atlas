// Positions are in half-metre steps from the centre of the suburban
// mosaic. Streets and buildings share the same elevation correction.
varying vec3 line;
varying vec3 at;
flat varying float seed;
varying vec2 block;
#ifdef PAVEMENT
attribute vec4 segment;
uniform highp sampler2D harbour;
void main(){
  vec2 a=segment.xy*.5,b=segment.zw*.5;
  float span=length(b-a);
  vec2 axis=(b-a)/max(span,.5);
  vec2 across=vec2(axis.y,-axis.x);
  float s=position.x*(span+4.);
  vec2 local=(a+b)*.5+axis*s+across*position.y*14.;
  vec2 km=local*.001-vec2(23.3,1.6);
  vec2 r=mat2(chart.z,-chart.w,chart.w,chart.z)*(km-chart.xy);
  float h=max(0.,textureLod(harbour,harbourUV(km),2.64).a*1.02-.384);
  line=vec3(r,h-survey.x-dot(r,r)/12742.)-.001*cameraPosition;
  gl_Position=projectionMatrix*vec4(mat3(viewMatrix)*line,1.);
  gl_Position.z=gl_Position.w-.002*max(2.4,survey.z);
  seed=fract(dot(a,vec2(.10226,.023571)));
  at=vec3(s,position.y*14.,span*.5);
  block=km;
}
#else
uniform sampler2D approach,bankView;
uniform vec4 bank;
uniform vec3 skies;
uniform float wards,dusk;
uniform vec2 resolution;
void main(){
  vec3 d=normalize(line);
  vec2 local=block+vec2(23.3,1.6);
  vec2 uv=.5+atan(local/8.)*vec2(.43478261,-.43478261);
  vec2 soil=texture2D(approach,uv).rg;
  float distance=length(line);
  float visible=wards*(1.-smoothstep(8.9,10.53,length(local)));
  visible*=approachWeight(block,d)*climate.x*(1.-dusk)*(1.-skies.y);
  visible*=(1.-smoothstep(8.9,13.8,distance))*(1.-smoothstep(.15,.83,soil.r)*.90);
  float px=max(.19,fwidth(at.y));
  float along=max(.19,fwidth(at.x));
  float across=abs(at.y);
  float corner=at.z-abs(at.x);
  float width=4.9+.38*seed;
  float edge=width-across;
  float curb=1.-smoothstep(.0,.54+.32*px,abs(edge));
  float path=smoothstep(.04,.7+.38*px,-edge);
  float junction=1.-smoothstep(1.,4.7,corner);
  float weathered=(soil.g-.42)*.309+seed*.043;
  vec3 asphalt=vec3(.269,.277,.287)+weathered;
  asphalt+=.129*curb;
  asphalt=mix(asphalt,vec3(.48,.469,.451)+.75*weathered,path);
  asphalt*=1.-.176*smoothstep(4.23,4.87,across)*(1.-path);
  // A pair of parking lanes, with breaks by junctions. Fade vehicle
  // detail to the mean once a parking bay is narrower than a pixel.
  float bay=at.x*.139+sign(at.y)*7.657;
  float key=fract(sin(floor(bay)*1.21+seed*512.)*241.);
  float z=fract(bay)-.5;
  float car=1.-smoothstep(.78-.36*px,1.+.42*px,abs(across-3.52));
  car*=1.-smoothstep(.237-.032*along,.31+.042*along,abs(z));
  car*=smoothstep(.58,.68,key)*smoothstep(3.,7.,corner)*(1.-smoothstep(2.4,6.6,max(along,px)));
  vec3 paint=mix(vec3(.118,.152,.174),vec3(.794,.802,.803),smoothstep(.78,.89,key));
  paint=mix(paint,vec3(.54,.18,.114),smoothstep(.963,1.,key));
  asphalt=mix(asphalt,paint*(.64+.46*smoothstep(-.21,.05,z)),car);
  asphalt*=1.-.41*cumulus(normalize(d+vec3(sun.xy,0.)*.195)).g;
  asphalt=mix(asphalt,groundHaze(),groundFog(distance));
  visible*=pow(max(0.,1.-cumulus(d).g),2.32);
  if(bank.z>.001)visible*=1.-texture2D(bankView,gl_FragCoord.xy/resolution).a;
  float opacity=mix(.765,.48,path);
  opacity*=1.-smoothstep(5.96-.3*px,7.+px,across);
  opacity*=1.-.58*junction*path;
  gl_FragColor=vec4(asphalt,visible*opacity);
}
#endif
