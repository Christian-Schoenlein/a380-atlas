// Integrate a finite, widening wake in the engine's frame (metres).
// Its back face remains visible when an orbit takes the eye inside.
uniform highp sampler3D frost;
uniform float time,amount,phase;
uniform vec3 outlet,lightColor,sun,shine;
uniform mat3 basis;
varying vec3 at;
flat varying vec2 depth;

// Clip the segment to an expanding cone. Solve at the closest point on
// the axis to avoid subtracting two large numbers at grazing incidence.
// Only the positive nappe is in range after clipping to the two end caps.
bool segment(vec3 o,vec3 d,inout float lo,inout float hi){
  if(abs(d.x)>.00001){
    float start=(.3-o.x)/d.x,end=(168.-o.x)/d.x;
    lo=max(lo,min(start,end));
    hi=min(hi,max(start,end));
  }else if(o.x<.3||o.x>168.)return false;
  if(hi<=lo)return false;
  float pivot=clamp(-dot(o.yz,d.yz)/max(.000001,dot(d.yz,d.yz)),lo,hi);
  vec3 p=o+pivot*d;
  float outer=1.42+.076*p.x,slope=.076*d.x;
  float a=dot(d.yz,d.yz)-slope*slope;
  float b=dot(p.yz,d.yz)-outer*slope;
  float c=dot(p.yz,p.yz)-outer*outer;
  float delta=b*b-a*c;
  if(delta<=0.)return a<0.;
  float q=-b-(b<0.?-1.:1.)*sqrt(delta);
  float r=pivot+q/((a<0.?-1.:1.)*max(abs(a),.00000001));
  float s=pivot+c/q;
  if(a<0.){
    if(d.x>0.)lo=max(lo,max(r,s));
    else hi=min(hi,min(r,s));
  }else{
    lo=max(lo,min(r,s));
    hi=min(hi,max(r,s));
  }
  return hi>lo;
}

void main(){
  vec3 o=basis*(cameraPosition-outlet);
  vec3 beam=at-o;
  float hi=length(beam);
  vec3 d=beam/hi;
  // Convert the perspective near plane into a distance along this ray.
  float invCosine=hi*gl_FragCoord.w;
  float lo=invCosine*depth.y/(depth.x-1.);
  if(!segment(o,d,lo,hi))discard;
  float span=hi-lo;
  vec3 beamLight=basis*sun;
  float weight=0.,sunny=0.,shroud=0.;
  // Divide by log radius, not by distance. This puts extra samples in
  // the narrow end of a long axial ray and integrates ds / radius without
  // cutting the plume into bright discs. Use the limit for side views.
  float r0=.48+.032*(o.x+d.x*lo);
  float slope=.032*span*d.x/r0;
  bool axial=abs(slope)>.002;
  float curve=log(1.+slope);
  float scale=(axial?curve/slope:1.-.5*slope)/r0;
  for(int j=0;j<7;j++){
    float u=(float(j)+.5)/7.;
    if(axial)u=(exp(curve*u)-1.)/slope;
    float t=lo+u*span;
    vec3 loc=o+d*t;
    float s=loc.x;
    float radius=.48+.032*s;
    // Cooling exhaust starts transparent. Coherent eddies move out
    // with the plume, rolling into finer swirls towards the perimeter.
    float scroll=s-29.*time;
    vec3 code=vec3(phase+scroll*.0021,loc.yz*.00781);
    vec2 wobble=vec2(texture(frost,code).r,texture(frost,code+vec3(.317,.392,.097)).r)-.5;
    float develop=smoothstep(.8,35.,s);
    vec2 q=loc.yz/radius-.84*wobble*develop;
    vec3 curl=code*3.18+vec3(.0,wobble*.048);
    float swirl=texture(frost,curl).r-.5;
    float fine=texture(frost,curl*2.83).r-.5;
    float gather=swirl*.78+fine*.354;
    float dist=dot(q,q);
    float local=1.-smoothstep(.02,1.38+gather*1.79,dist);
    float falloff=smoothstep(1.,16.,s)*(1.-smoothstep(74.,168.,s));
    // Let the nearest ice disperse instead of whitening the whole
    // screen when orbiting through an engine axis.
    falloff*=smoothstep(11.,52.,t);
    float n=local*falloff*max(.01,.84+.59*wobble.y+gather*1.49);
    weight+=n;
    sunny+=smoothstep(-.51,.49,dot(q,beamLight.yz)+.72*gather+.36*wobble.y)*n;
    shroud+=u*n;
  }
  if(weight<.00005)discard;
  float tau=span*scale*weight/7.;
  float density=tau/(1.+.438*tau);
  float nearEye=smoothstep(1.,18.,length(o.yz));
  float alpha=(1.-exp(-.53*density))*amount*mix(.51,1.,nearEye);
  float sunlit=sunny/weight;
  float backLight=pow(max(0.,dot(d,beamLight)),6.);
  vec3 scatter=shine/(1.+shine);
  vec3 tone=mix(lightColor*vec3(.69,.748,.998),lightColor*vec3(1.,.995,.962),sunlit);
  tone+=scatter*(.068+.308*sunlit+.25*backLight);
  gl_FragColor=vec4(tone,alpha);
  // Test at the leading part of the ice distribution. Testing the
  // back face instead would cut a trail off against the wing or tail.
  float hit=lo+.6*span*shroud/weight;
  gl_FragDepth=.5*(1.-depth.x+depth.y*invCosine/hit);
}
