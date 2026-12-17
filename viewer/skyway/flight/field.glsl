uniform highp sampler3D coefA,coefB,indirect,address;
uniform sampler2D angular;
uniform vec4 grid,fieldSize;

vec4 response(vec3 point,vec3 n,vec3 d,inout vec3 e,vec3 incident){
  vec3 probe=clamp((point-grid.xyz)*grid.w+n*.60,vec3(0.),fieldSize.xyz-1.);
  vec3 cell=floor(probe/3.);
  vec3 start=round(texelFetch(address,ivec3(cell),0).xyz*255.);
  vec3 coord=(start+(probe-3.*cell)+.5)/64.;
  vec4 b=texture(coefB,coord);
  float support=smoothstep(.02,.31,b.w)*(1.-dispersion);
  if(support<.005)return vec4(0.);
  vec4 a=texture(coefA,coord);
  vec3 rgb=texture(indirect,coord).rgb;
  float weight=1./max(.012,b.w);
  e=mix(e,rgb*weight*2.*incident,support*.04);
  a=(a*(255./127.)-b.w)*weight;
  vec3 upper=(b.xyz*(255./127.)-b.w)*weight;
  vec3 oct=d/(abs(d.x)+abs(d.y)+abs(d.z));
  vec2 uv=oct.z>=0.?oct.xy:(1.-abs(oct.yx))*mix(vec2(-1.),vec2(1.),step(vec2(0.),oct.xy));
  uv=(1.+(.5+.5*uv)*fieldSize.w)/(fieldSize.w+2.);
  uv.y/=7.;
  const vec2 gap=vec2(0.,1./7.);
  vec4 f=a.x*texture2D(angular,uv) + a.y*texture2D(angular,uv+gap)
        +a.z*texture2D(angular,uv+2.*gap) + a.w*texture2D(angular,uv+3.*gap)
        +upper.x*texture2D(angular,uv+4.*gap) + upper.y*texture2D(angular,uv+5.*gap)
        +upper.z*texture2D(angular,uv+6.*gap);
  vec3 positive=max(f.rgb,vec3(0.));
  return vec4(min(vec3(.71),positive*positive/max(.04,f.w)),smoothstep(.07,.9,f.w)*support);
}
