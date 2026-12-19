// Looking across the cockpit, the light through the far panes moves
// behind the near pillars. Intersect the ray with three planes fitted
// to the exported glazing from src/outlines.py. Coordinates in metres.
float throughCab(vec3 eye){
  float side=sign(assembled.y);
  vec3 p=vec3(assembled.x,-abs(assembled.y),assembled.z);
  vec3 d=vec3(-eye.x,side*eye.y,-eye.z);
  const mat3 glass=mat3(-.6698,-.4703,-.4519, .3434,.6856,.7580, .6584,.5557,.4703);
  vec3 t=(vec3(3.3137,3.4014,2.9671)-glass*p)/max(vec3(.001),glass*d);
  vec3 x=p.x+t*d.x, y=p.y+t*d.y, z=p.z+t*d.z;
  vec3 bottom=vec3(6.898+.023*y.x,max(6.766,6.927-.508*(x.y-2.52)),6.756+.155*(x.z-3.25));
  vec3 top=vec3(7.267+.105*y.x,7.37,7.384);
  vec3 inboard=vec3(y.x-.091,x.y-2.525-.732*max(.0,z.y-6.952),x.z-3.255);
  vec3 outboard=vec3(.86-.335*(z.x-6.925)-y.x,3.072-x.y,3.71-x.z);
  vec3 u=max(vec3(.0),.044-min(z-bottom,top-z));
  vec3 v=max(vec3(.0),.044-min(inboard,outboard));
  vec3 edge=.044-sqrt(u*u+v*v);
  vec3 width=clamp(.65*fwidth(edge),vec3(.009),vec3(.093));
  vec3 pane=smoothstep(-width,width,edge)*step(vec3(.0),y);
  float visible=max(max(pane.x,pane.y),pane.z);

  // The head restraints and shoulder bolsters occlude part of the view
  // through the sliding side panes. Use their stations from cockpit.py.
  vec2 seatT=(vec2(-.646,.646)-p.y)/max(.001,d.y);
  vec2 seatX=abs(p.x+d.x*seatT-3.50),seatZ=p.z+d.z*seatT-7.11;
  vec2 padding=vec2(.105,.129)+.157*abs(d.xz)/max(.1,d.y);
  vec2 shoulder=.037*(1.-smoothstep(vec2(-.21),vec2(-.09),seatZ));
  vec2 front=max(vec2(.0),seatX-padding.x+.072-shoulder);
  vec2 topEdge=max(vec2(.0),seatZ-padding.y+.072);
  vec2 seat=max(-seatT,sqrt(front*front+topEdge*topEdge)-.072);
  float block=min(seat.x,seat.y);
  float softness=clamp(fwidth(block),.018,.092);
  return visible*smoothstep(-softness,softness,block)*smoothstep(.15,.43,d.y);
}

vec3 deckGlass(vec3 current,vec3 reflection,vec3 eye,float rim,float lamps){
  float height=clamp((assembled.z-6.817)/.544,.0,1.);
  float shield=1.-smoothstep(.938,1.51,abs(assembled.y));
  // Map-light return fades to the dark header. Reflections, cabin
  // transmission and the instrument return all pass through the laminate.
  float panel=(.23+.82*(1.-height))*(.47+.72*shield);
  vec3 backing=lamps*vec3(.024,.135,.17)*(1.-rim);
  vec3 original=current+backing;
  float weight=climate.x*(1.-observer)*(1.-dispersion)*(1.-windscreen)*(1.-opened);
  if(weight<.001)return original;
  vec3 coat=mix(reflection,vec3(dot(reflection,vec3(.27,.63,.1))),.18);
  coat*=vec3(.514,.74,.72)*(.25+.245*height);
  vec3 result=current+coat+backing*panel;
  float farPanes=throughCab(eye);
  if(farPanes>.0){
    vec2 uv=vec2(.5-atan(-eye.y,-eye.x)*(.5/PI),acos(clamp(-eye.z,-1.,1.))/PI);
    vec3 clear=textureLod(atmosphere,uv,3.).rgb*vec3(.73,.88,.84);
    result=mix(result,clear,farPanes*(.318-.235*rim));
  }
  return mix(original,result,weight);
}
