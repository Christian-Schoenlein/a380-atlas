// Ray integral across a cold expanding wake, in metres along the thrust axis.
// Shape and illumination are attached to the nacelle, never to the screen.
uniform highp sampler3D frost;
uniform float time,amount,phase;
uniform vec3 outlet;
uniform vec3 lightColor;
uniform mat3 basis;
varying vec3 at;

void main(){
  vec3 o=basis*(cameraPosition-outlet);
  vec3 d=normalize(at-o);
  float planar=max(.00001,dot(d.yz,d.yz));
  float c=-dot(o.yz,d.yz)/planar;
  vec3 p=o+d*c;
  float x=p.x;
  if(x<=-8.||x>198.)discard;
  float r=.71+.036*max(x,0.);
  float extent=r*inversesqrt(planar);
  // p is the closest point on the view ray to the engine axis. No
  // sample can contribute outside the maximum radius plus both noise
  // bounds, even at the most oblique view. Skip all fifteen 3D taps.
  float span=abs(d.x)*1.28*extent;
  float outer=1.82*(.745+.031*min(x+span,168.));
  if(x+span<.2||x-span>168.||dot(p.yz,p.yz)>outer*outer)discard;
  float sum=0.,graze=0.;
  float seed=phase;
  for(int j=0;j<5;j++){
    float u=.64*(float(j)-2.);
    vec3 loc=p+d*(u*extent);
    float s=loc.x;
    float radius=.745+.031*max(s,0.);
    float scroll=s-time*39.;
    vec3 code=vec3(scroll*.00184+seed,loc.yz*.0083);
    vec2 wobble=vec2(texture(frost,code).r,texture(frost,code+vec3(.38,.4,0.)).r)-.5;
    float noise=texture(frost,code*4.17).r-.5;
    vec2 q=loc.yz/radius-.44*wobble*smoothstep(2.,39.,s);
    float d2=dot(q,q);
    float local=1.-smoothstep(.02,1.82+noise*.82,d2);
    float falloff=smoothstep(.2,5.9,s)*(1.-smoothstep(68.,168.,s));
    sum+=local*falloff*(1.+.45*noise+.23*wobble.x);
    graze+=clamp(q.y,.0,1.)*local;
  }
  float depth=sum*min(1.37,inversesqrt(planar))*.252;
  float alpha=(1.-exp(-depth))*amount;
  vec3 tone=mix(vec3(.864,.903,.989),vec3(1.,.997,.989),.66+.31*graze);
  gl_FragColor=vec4(tone*lightColor,alpha);
}
