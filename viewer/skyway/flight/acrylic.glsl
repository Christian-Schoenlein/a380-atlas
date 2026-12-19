// Fine light from the cabin is reflected by the outer pressure pane
// and the inner acrylic separately, using the curved normal at each hit.
uniform float layer,cabinRow,cabinLight;
uniform sampler2D cabinView;
varying vec3 local,V,normalWorld;
void main(){
  vec3 n=normalize(cabin>.5?normalWorld:vec3(0.,1.,-.521-.302*local.z));
  vec3 v=normalize(V);
  vec3 r=reflect(-v,n);
  float y=abs(r.z-.58+.083*r.x);
  float light=.018+.087*exp(-y*y*54.)+.064*exp(-y*y*2180.);
  vec3 tint=vec3(.734,.769,.793);
  if(cabin>.5){
    float night=weather.x*weather.z;
    float incidence=clamp(dot(v,n),.0,1.);
    float grazing=pow(1.-incidence,4.);
    float graze=smoothstep(.15,.83,1.-incidence);
    vec3 neutral=mix(tint,vec3(.264,.324,.52),night);
    tint=neutral+vec3(.18,.35,.64)*weather.w;
    // The first pass is the distant surface. Both rays move with
    // the visitor's eye and converge on the same reflected seat.
    if(cabinRow>=0.){
      vec3 ray=normalize(vec3(r.x,r.y*sign(n.y),r.z)+
        vec3(local.x,-.075+.067*layer,local.z)*1.13);
      vec2 uv=vec2(.5+atan(ray.x,ray.y)*.15915494,acos(clamp(ray.z,-1.,1.))*.31830989);
      uv.y=.25*(cabinRow+clamp(uv.y,.016,.984));
      vec3 glow=texture2D(cabinView,uv).rgb;
      float sun=smoothstep(-.116,-.005,sunlight.z)*(1.-smoothstep(.056,.361,sunlight.z));
      vec3 warmth=mix(vec3(.981,.969,.972),vec3(1.,.769,.548),.8*sun+.47*night);
      vec3 room=pow(glow,vec3(1.14))*warmth;
      // The window liner shadows the lower edge of the cabin. The
      // skylight over the seats stays visible when the cabin dims.
      float lamps=smoothstep(.76,.966,glow.g);
      float level=.89-night*(.432-.369*lamps);
      level*=1.-.39*weather.y;
      float opacity=(.019+.026*layer+.046*graze+.088*grazing)*(.87+1.79*night);
      opacity*=cabinLight*(.92-.24*skies.y-.26*skies.z);
      vec3 reflected=room*level;
      light*=1.-.26*cabinLight;
      float cover=opacity*(.76-.42*night)+light;
      tint=(tint*light+reflected*opacity)/cover;
      light=cover;
    }
    // A small breather near the base of the inner pane. Resolve the
    // drilled edge in metres and let it merge into the glass at distance.
    if(layer>.5){
      vec2 p=local.xz-vec2(0.,-.131);
      float dist=length(p);
      float px=clamp(fwidth(dist),.000104,.012);
      float rim=1.-smoothstep(.00009,.00032+.63*px,abs(dist-.00136));
      float hole=1.-smoothstep(.00124-.5*px,.00124+.5*px,dist);
      float power=(.49*hole+.59*rim)*min(1.,.00058/px);
      vec3 acrylic=vec3(.075,.078,.099)+(.75-.521*night)*rim*clamp(.5-p.y*411.+p.x*103.,0.,1.);
      tint=mix(tint,acrylic,clamp(power/(light+.001),0.,1.));
      light=max(light,power);
    }
  }
  gl_FragColor=vec4(tint,clamp(light,0.,1.));
}
