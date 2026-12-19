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
vec3 windowLight(vec3 look, float s, out vec3 d){
  vec3 ex=normalize(vec3(1.,frame.x,0.));
  vec3 ez=normalize(s*vec3(frame.x,-1.,frame.y));
  d=look*mat3(ex,s*cross(ez,ex),ez);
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
// From the pressure pane down to the inside rim in skin.py. At a
// shallow angle the sill occults the far part of the cabin. Project it
// in the local window frame and integrate the rim over the pixel.
float reveal(vec3 ray,float level){
  vec2 slope=ray.xy/max(.31,ray.z);
  vec2 uv=printUV.xy-.5;
  vec2 inset=uv+slope*vec2(.285,.207);
  vec2 delta=max(abs(inset)-vec2(.024,.126),vec2(.0));
  float r=length(delta*vec2(2.2,2.85));
  vec2 pixel=max(vec2(.001),fwidth(uv));
  float near=1.-smoothstep(.091,.39,max(pixel.x,pixel.y));
  float w=clamp(fwidth(r)*.59,.035,.43);
  float aperture=1.-smoothstep(1.-w,1.+w,r);
  // Infer a lowered shade for the dimmest rows. The textile is 101 mm
  // inside the hull, with its pull at 131 mm, as in cabin_motion.py.
  float closed=.945*(1.-smoothstep(.17,.409,level));
  float tip=.474-.987*closed;
  float lip=uv.y+.288*slope.y-tip;
  float blind=.5+.5*clamp(lip/(.5*pixel.y+.006),-1.,1.);
  float rail=clamp((.015+.5*pixel.y-abs(lip))/pixel.y,0.,min(1.,.03/pixel.y));
  vec2 tab=abs(uv+slope*vec2(.505,.372)-vec2(.0,tip+.014));
  vec2 trim=1.-smoothstep(vec2(.19,.025)-pixel,vec2(.19,.025)+pixel,tab);
  float nearLight=(.345+.735*aperture)*(1.-.884*blind)*(1.-.39*rail)*(1.-.71*trim.x*trim.y);
  return mix(1.-.884*closed,nearLight,near);
}
