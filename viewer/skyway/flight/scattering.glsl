// Shared by the environment and aircraft. Integrate up to the actual hit
// point for each solid surface. Neither a silhouette nor a screen-space
// mask can put one engine in cloud and the other in the clear on an orbit.
uniform highp sampler3D moisture;
uniform vec4 bank; // course sign, clearance, opacity, lateral offset
uniform vec3 shadeColor,fillColor,beamColor;
vec4 integrateBank(vec3 eyePos,vec3 ray,vec3 lamp,float limit){
  vec3 p=eyePos-vec3(35.+phenomena.y,bank.w,-11.+bank.y);
  p.y*=bank.x;
  vec3 v=ray*vec3(1.,bank.x,1.);
  const vec3 halfSize=vec3(82.,94.,37.);
  // Intersect the actual path with the bounds even when looking from
  // inside the vapour or looking perfectly level across a window sill.
  vec3 inv=mix(vec3(-1.),vec3(1.),step(vec3(0.),v))/max(abs(v),vec3(.00001));
  vec3 mid=-p*inv,extent=halfSize*abs(inv);
  vec3 enter=mid-extent,leave=mid+extent;
  float first=max(.0,max(enter.x,max(enter.y,enter.z)));
  float last=min(limit,min(leave.x,min(leave.y,leave.z)));
  float lengthIn=last-first;
  if(lengthIn<.01)return vec4(0.);
  float dt=lengthIn/float(BANK_STEPS);
  float cosine=clamp(dot(ray,lamp),.0,1.);
  float glare=.33+.52*pow(cosine,17.);
  vec3 entry=.5+.5*(p+v*first)/halfSize;
  vec3 stride=.5*v*dt/halfSize;
  vec3 at=entry+stride*(.5+.64*(fract(52.9820789*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))))-.5));
  vec4 sum=vec4(.0);
  float depth=.155*dt*bank.z;
  for(int j=0;j<BANK_STEPS;j++){
    vec4 k=textureLod(moisture,at,0.);
    float x=depth*k.r;
    // Keep interpolation linear in water content near the atmosphere's edge.
    sum+=k*((1.-sum.r)*depth/(1.+x*(.5+.084*x)));
    if(sum.r>.996)break;
    at+=stride;
  }
  float lit=mix(sum.g,sum.a,smoothstep(.04,.67,lamp.z));
  vec3 radiance=shadeColor*sum.r+fillColor*sum.b+beamColor*(glare*lit);
  return vec4(radiance,min(1.,sum.r));
}
