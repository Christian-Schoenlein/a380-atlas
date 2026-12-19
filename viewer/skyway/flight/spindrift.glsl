// Slice a wind-aligned ellipsoid perpendicular to the eye in unit
// volume space. The depth test lets real ice and snow hide each layer.
varying vec3 flow;
varying float fadeSnow;
#ifdef SLICE
const mat2 wind=mat2(.92388,.38268,-.38268,.92388);
const vec3 axes=vec3(.85,.24,.191);
void main(){
  vec3 peak=vec3(-.022,-.031,4.803);
  vec3 offset=vec3(.566,.0,.054);
  vec3 centre=peak+vec3(wind*offset.xy,offset.z);
  mat2 along=transpose(orientation());
  vec2 p=along*(centre.xy-valley)-eyeGeo.xy;
  p.x-=56.*floor((p.x+28.)/56.);
  vec3 sight=vec3(p,centre.z-eyeGeo.z)-cameraPosition*.001;
  vec3 k=normalize(vec3(transpose(wind)*orientation()*sight.xy,sight.z)/axes);
  vec3 u=normalize(cross(k,abs(k.z)>.999?vec3(0.,1.,0.):vec3(0.,0.,1.)));
  vec3 v=cross(u,k);
  vec3 local=axes*(u*position.x+v*position.y+k*position.z);
  flow=local+offset;
  ray=sight+vec3(along*wind*local.xy,local.z);
  fadeSnow=amount*(1.-smoothstep(15.,22.,length(sight)));
  gl_Position=projectionMatrix*vec4(mat3(viewMatrix)*ray,1.);
  gl_Position.z=gl_Position.w-.002*nearPlane;
}
#else
void main(){
  float x=flow.x;
  vec2 q=flow.yz-vec2(.014*sin(7.*x),.141*(1.-exp(-3.36*max(0.,x)))-.048*x*x);
  vec2 wd=vec2(.049,.031)+vec2(.099,.106)*max(.0,x);
  float mask=dot(q/wd,q/wd);
  if(mask>3.1||x<-.143||x>1.396)discard;
  vec3 p=vec3(x-.039*snowTime,q.x,flow.z);
  vec3 a=p*vec3(.071,.147,.206);
  float stir=textureLod(vapor,a+vec3(0.,.0047*snowTime,.024),0.).r;
  float roll=textureLod(vapor,a*2.83+vec3(.13,.0,-.103),0.).r;
  float flecks=textureLod(vapor,a*7.376,0.).r;
  float wisp=textureLod(vapor,a*vec3(5.2,12.3,17.2),0.).r;
  float field=.41*stir+.32*roll+.19*flecks+.08*wisp;
  float fluff=smoothstep(.267,.605,field-.093*mask-.119*x);
  float lift=smoothstep(-.105,.056,x)*(1.-smoothstep(.173,1.336,x));
  float opacity=fluff*lift*(1.-smoothstep(.1,2.77,mask));
  vec3 scatter=mix(vec3(1.,.855,.796),vec3(.94,.987,1.),day);
  scatter=mix(scatter,vec3(.161,.255,.409),night);
  gl_FragColor=vec4(scatter,fadeSnow*.279*opacity);
}
#endif
