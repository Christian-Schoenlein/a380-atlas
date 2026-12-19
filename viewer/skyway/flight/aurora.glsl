// Use the same 48-voxel volume as the clouds. Explicit LOD works even
// where the horizon clips a fragment quad.
float polarNoise(float x,float t,float seed){
  return textureLod(vapor,vec3(x/48.,t/48.,seed),0.).r-.5;
}
vec3 polar(vec3 ray,vec3 color){
  if(phenomena.z<.001||ray.z<.002||ray.z>.78)return color;
  float r=inversesqrt(1.-ray.z*ray.z);
  float z=ray.z*r;
  // Chord distance from the forward bearing gives both flight directions
  // a view of the same curtains without a seam behind the aircraft.
  float a=-sqrt(2.03-dot(ray.xy,vec2(1.999,.056))*r)-.16;
  float t=phenomena.w*.072;
  float x=a+.073*sin(t*1.6)+.04*sin(t*.71);
  vec3 emission=vec3(0.);
  // Each folded sheet has a sharp green base and a diffuse violet crown.
  for(int j=0;j<3;j++){
    float s=float(j);
    float h=x+.51*s;
    float base=.119+.072*sin(h*9.41+.42*t+1.33)+.037*sin(h*14.94-t+.56)+.012*sin(h*35.4+1.1);
    float warp=polarNoise(h*36.,t,.3);
    float st=z-base-.006*warp-s*.053;
    float temp=.65+.32*warp+.36*cos(h*18.+.012*t);
    float phase=h+.034*sin(h*36.+t)+.007*cos(h*92.)+.002*warp;
    float y=phase+.10*st;
    float rays=polarNoise(y*260.,t*2.,.414)*.21+polarNoise(y*105.,t,.314)*.37+polarNoise(y*43.,t,.11)*.87;
    float intensity=max(.14,.68+1.4*rays)*(.75+.23*cos(y*60.+t*2.7));
    float green=exp(-16.*abs(st-.016))*smoothstep(-.029,.022,st);
    float red=smoothstep(.025,.147,st)*exp(-9.8*abs(st-.052));
    float blue=.065*exp(-2400.*st*st);
    vec3 spectral=green*vec3(.116,.91,.478)+red*vec3(.499,.052,.77)+blue*vec3(.58,.41,.83);
    emission+=intensity*spectral*(1.3*temp/(1.+s*.87));
    emission+=vec3(.03,.07,.092)*exp(-18.*abs(st))/(1.+s*.7);
  }
  vec3 airmass=vec3(.018,.021,.039)*exp(-abs(z-.158)*8.);
  // Cool the background while retaining the existing moon and stars.
  float fade=smoothstep(.02,.10,z)*(1.-smoothstep(.26,.65,z));
  vec3 sky=color*mix(vec3(1.),vec3(.576,.646,.925),fade*(1.-smoothstep(.15,.43,color.r)));
  vec3 glow=smoothstep(.002,.106,z)*(emission+airmass);
  return mix(color,sky+glow*max(vec3(0.),1.-color),phenomena.z*smoothstep(.007,.018,length(ray-moon)));
}
