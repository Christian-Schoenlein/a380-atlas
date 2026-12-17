varying vec2 corner;
uniform mat3 axes;
uniform float time;
uniform bool belly;
uniform sampler2D globe,weather;
const float pi=3.14159265359;
vec3 highSky(vec3 ray,float travel){
 vec3 d=normalize(ray+vec3(-travel,.026*travel,0.)*max(0.,-ray.z-.038));
 vec2 st=vec2(.5+atan(d.y,-d.x)/(1.125*pi),(acos(clamp(d.z,-1.,1.))/pi-.25)/.75);
 return texture2D(globe,st).rgb;
}
vec2 chart(vec2 p){
 return (p.yx+vec2(10.,14.))/vec2(20.,24.);
}
// The belly camera looks down through a moving field of cumulus. The
// cloud bake stores optical thickness, solar illumination and altitude.
// Intersect the relief along the actual ray rather than scrolling a photo.
vec3 lowerSky(vec3 dir,float below){
 vec2 eye=vec2(-.244*time,-.18);
 vec2 slope=dir.xy/below;
 vec2 ground=chart(eye+10.72*slope);
 vec3 coast=texture2D(weather,ground*.713+.39).rgb;
 vec3 shoal=texture2D(weather,ground*3.1).rgb;
 float strat=texture2D(weather,ground*5.2+.65).g;
 vec3 ocean=mix(vec3(.139,.26,.377),vec3(.292,.352,.419),coast.r*.72+.28*shoal.r);
 ocean=mix(ocean,vec3(.68,.69,.79),smoothstep(.42,.91,strat)*shoal.r);
 float shade=texture2D(weather,ground+vec2(-.162,-.205)).r;
 ocean*=1.-shade*.27;
 vec2 uv=chart(eye+6.6*slope);
 vec2 sun=vec2(-.565,-.821);
 vec2 stepRay=slope.yx/vec2(20.,24.);
 // Use a low-frequency profile for the intersection. Full-frequency
 // heights include holes in the cloud deck and would tear the fine edges.
 float z=4.12;
 for(int i=0;i<4;i++){
  vec3 top=textureLod(weather,uv+stepRay*(4.12-z),6.12).rgb;
  float surface=7.65*top.b/max(top.r,.45);
  z=mix(z,4.12+clamp(surface-4.12,-1.6,1.6)*.31,.54);
 }
 vec2 sampleUV=uv+stepRay*(4.12-z);
 vec3 layer=texture2D(weather,sampleUV).rgb;
 float cover=smoothstep(.02,.84,layer.r);

 float alt=clamp(layer.b/max(layer.r,.24),0.,1.);
 vec3 c=mix(vec3(.289,.346,.478),vec3(.699,.71,.791),alt);
 c+=vec3(.59,.401,.246)*layer.g;
 c+=vec3(.047,.031,.023)*dot(slope,sun.yx);
 vec3 result=mix(ocean,c,cover);
 return mix(vec3(.718,.728,.812),result,smoothstep(.15,.83,below));
}
void main(){
 vec3 ray=normalize(axes*vec3(corner,-1.));
 float below=-ray.z;
 vec3 c=vec3(0.);
 if(!belly&&below<.83){
  float phase=fract(time/36.+.5)-.5;
  float t=phase*1.22;
  c=highSky(ray,t);
  if(abs(phase)>.26)c=mix(c,highSky(ray,t-sign(phase)*.61),smoothstep(.26,.5,abs(phase)));
 }
 if(belly||below>.53)c=mix(c,lowerSky(ray,below),belly?1.:smoothstep(.53,.83,below));
 c*=1.005-.064*dot(corner,corner);
 gl_FragColor=vec4(c,1.);
}
