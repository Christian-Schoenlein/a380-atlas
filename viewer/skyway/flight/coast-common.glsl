// A curved ground plane, an independent layer of broken cloud and a
// separate light map. The chart uses local UTM east and north in km.
uniform sampler2D overcast;
uniform vec4 chart;  // sub-aircraft point and heading
uniform vec3 survey; // altitude, weight and near plane

vec2 harbourUV(vec2 km){
  return .5+atan(km/21.)*vec2(.390625,-.390625);
}
vec3 cloudSheet(vec3 ray,float distance){
  vec2 ahead=vec2(ray.x,ray.y*solar.w);
  vec3 p=normalize(vec3(ahead-vec2(distance,0.)*max(0.,-ray.z),ray.z));
  vec2 uv=vec2(.5-atan(p.y,p.x)/tau,asin(clamp(-p.z,0.,1.))*.636619772);
  uv.x+=.105;
  return textureLod(overcast,uv,0.).rgb;
}
// Overlapping runs both move aft at the same speed. Host the blend
// in the upper air, never in the street map or the building coordinates.
vec3 cumulus(vec3 ray){
  float run=fract(time/33.+.5)-.5;
  float pan=smoothstep(.196,.5,abs(run));
  vec3 deck=cloudSheet(ray,run*1.17);
  if(pan>.0001)deck=mix(deck,cloudSheet(ray,(run-sign(run)*.5)*1.17),pan);
  return deck;
}
// In golden light preserve the tall foreground clouds of the original
// sunset. Feed both the direct view and the skyline the same optical path.
float cloudWindow(vec3 ray,float travel){
  vec3 d=normalize(ray+vec3(-travel,0.,0.)*max(0.,-ray.z-.038));
  vec2 uv=vec2(.5-solar.w*atan(d.y,d.x)/tau,acos(clamp(d.z,-1.,1.))*.31830988618);
  float thickness=textureLod(transport,uv,0.).g;
  return smoothstep(.305,.628,thickness);
}
float approachWeight(vec2 xy,vec3 ray){
  float down=-ray.z;
  float warmth=solar.z*(1.-climate.z);
  float cloud=0.;
  if(warmth>.001){
    float phase=fract(time/54.+.5)-.5;
    float s=phase*1.41;
    float pan=smoothstep(.2,.5,abs(phase));
    cloud=cloudWindow(ray,s);
    if(pan>.0001)cloud=mix(cloud,cloudWindow(ray,s-sign(phase)*.705),pan);
  }
  return survey.y*(1.-smoothstep(49.,67.,max(abs(xy.x),abs(xy.y))))*
    smoothstep(.074,.159,down)*(1.-warmth*(.154+.846*cloud));
}
float groundFog(float dist){return 1.-exp(-.030*max(0.,dist-3.1));}
vec3 groundHaze(){
  vec3 tone=mix(vec3(.621,.737,.869),vec3(.968,.539,.436),solar.z);
  return tone*(.56+.44*smoothstep(-.091,.02,sun.z));
}
