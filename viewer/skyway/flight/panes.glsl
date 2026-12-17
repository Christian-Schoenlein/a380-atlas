// The cabin light emerging from a point on the glass depends on two
// angles. Each texel neighbourhood spans the pane in X/Z. Four hardware
// taps interpolate across angles without bleeding into another cabin.
uniform sampler2D paneLight;
centroid varying vec4 frame;
vec3 windowSample(vec2 site,vec2 origin,vec2 dims,vec2 angle){
  vec2 stepUV=dims/vec2(510.,732.);
  vec2 a=(origin+floor(angle))*stepUV+(.5+(dims-1.)*site)/vec2(510.,732.);
  vec2 t=fract(angle);
  vec3 row1=mix(textureLod(paneLight,a,0.).rgb,textureLod(paneLight,a+vec2(stepUV.x,0.),0.).rgb,t.x);
  vec3 row2=mix(textureLod(paneLight,a+vec2(0.,stepUV.y),0.).rgb,textureLod(paneLight,a+stepUV,0.).rgb,t.x);
  return mix(row1,row2,t.y);
}
vec3 windowLight(vec3 look, float s){
  vec3 ex=normalize(vec3(1.,frame.x,0.));
  vec3 ez=normalize(s*vec3(frame.x,-1.,frame.y));
  vec3 d=look*mat3(ex,s*cross(ez,ex),ez);
  vec2 st=.5+.5*vec2(d.x+d.y,d.x-d.y)/max(dot(abs(d),vec3(1.)),.001);
  float i=floor(-printUV.z-.5);
  vec2 site=clamp(printUV.xy,0.,1.);
  vec2 tile=vec2(mod(i,17.),floor(i/17.));
  vec2 angle=22.*st-.5-frame.zw;
  float weight=i<101.?0.:1.-smoothstep(.59,.99,max(abs(angle.x-1.),abs(angle.y-1.)));
  vec3 color=vec3(0.);
  if(weight<1.)color=windowSample(site,tile*5.,vec2(6.,8.),clamp(st*5.-.5,0.,3.999));
  if(weight>0.){
    vec2 inset=vec2(mod(i-101.,17.),floor((i-101.)/17.));
    vec3 close=windowSample(site,3.*inset+vec2(0.,480./14.),vec2(10.,14.),clamp(angle,0.,1.999));
    color=mix(color,close,weight);
  }
  return (exp2(15.*color)-1.)/1024.;
}
