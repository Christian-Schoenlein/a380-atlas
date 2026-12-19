// Coordinates are attached to the aircraft, including each individual
// engine's cant and the flexed wings. See scripts/skyway/panels.py.
uniform int chart;
uniform mat4 pod;
uniform float pylon;
centroid varying vec4 sheet;
void wash(vec2 uv,vec4 rect,float section,float blend){
  vec2 texel=rect.xy+clamp(rect.zw*uv,vec2(1.),rect.zw-1.);
  sheet=vec4(texel,section,blend);
}
vec4 tile(vec2 at, vec4 rect){
  vec2 texel=rect.xy+clamp(rect.zw*at,vec2(4.),rect.zw-4.);
  return vec4(texel/vec2(4096.,3072.),1.,0.);
}
vec4 panelChart(vec3 p,int code,vec3 n){
  sheet=vec4(0.);
  if(chart==9){
    vec3 local=(pod*vec4(p,1.)).xyz;
    if(code==67)return vec4(local,-1.);
    mat3 basis=mat3(modelMatrix)*transpose(mat3(pod));
    if(code==57)return vec4(basis[0],-.25);
    if(code==65||code==66){
      // Leading-edge sweep and chord as in src/machinery.py.
      float span=clamp((length(local.yz)-.403)/1.072,0.,1.);
      float bend=sin(3.14159265*span);
      float lead=1.433+.085*bend-.047*sin(6.2831853*span)+.024*span;
      float chord=(local.x-lead)/(.495*(1.-.39*span+.097*bend));
      vec3 mouth=vec3(.21,0.,0.)-local;
      sheet.xyz=basis[0];
      return vec4(basis*mouth,-2.-max(.0,chord));
    }
    return vec4(0.);
  }
  float port=p.y<0.?1.:0.;
  float x=p.x,y=abs(p.y),z=p.z;
  if((chart==1||chart==8)&&(code==28||code==29||code==31)){
    vec2 uv=vec2((y-2.)/38.5,(x-17.35-.722*y)/(20.65-.36*y));
    wash(uv,vec4(port*512.,384.,512.,176.),n.z,smoothstep(.35,.8,abs(n.z)));
    vec4 result=tile(uv,vec4(0.,0.,3072.,640.));
    result.w=chart==8?2.:1.;
    return result;
  }
  if(chart==2&&(code==28||code==29||code==7)){
    vec2 uv=vec2(y/15.5,(x-56.5-.74*y)/(11.5-.34*y));
    wash(uv,vec4(port*512.,736.,256.,112.),n.z,smoothstep(.35,.8,abs(n.z)));
    return tile(uv,vec4(3072.,0.,1024.,640.));
  }
  if(chart==3&&(code==52||code==59||code==50)){
    vec3 local=(pod*vec4(p,1.)).xyz;
    vec2 uv=vec2((local.x+.18)/6.58,.5+atan(local.z,abs(local.y))/3.20);
    vec3 localN=mat3(pod)*n;
    float outer=dot(localN.yz,local.yz)/max(.01,length(local.yz));
    wash(uv,vec4(384.+pylon*160.,944.,160.,104.),local.y,smoothstep(.5,.91,outer));
    return tile(uv,vec4(3072.,640.,768.,640.));
  }
  if((chart==4||chart==7)&&(code==0||code==1)){
    float center=6.35+clamp((x-51.)/19.,0.,1.)*1.86;
    vec2 uv=vec2((x+.5)/72.,.5+atan(z-center,y)/3.20);
    vec2 radial=vec2(p.y,z-center);
    float outer=dot(n.yz,radial)/max(.01,length(radial));
    wash(uv,vec4(0.,chart==7?192.:0.,1024.,192.),1.,smoothstep(.21,.6,outer));
    return tile(uv,vec4(0.,chart==7?1920.:1280.,4096.,640.));
  }
  if(chart==5&&(code==0||code==11)){
    vec2 uv=vec2((x-15.)/33.,atan(y,5.64-z)/1.69);
    vec2 radial=vec2(p.y,z-5.64);
    float outer=dot(n.yz,radial)/max(.01,length(radial));
    wash(uv,vec4(port*512.,848.,512.,96.),1.,smoothstep(.28,.65,outer));
    return tile(uv,vec4(0.,2560.,2640.,512.));
  }
  if(chart==6&&code==1){
    vec2 uv=vec2((x-53.-.802*(z-10.))/(17.56-.70*(z-10.)),(z-9.4)/15.23);
    wash(uv,vec4(0.,944.,192.,208.),n.y,smoothstep(.33,.68,abs(n.y)));
    return tile(uv,vec4(2640.,2560.,1456.,512.));
  }
  return vec4(0.);
}
