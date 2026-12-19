// Fine streaks run in the chord direction with the airflow. Keep the
// surface stable at grazing angles by removing unresolved frequencies.
float streaks(vec2 at){
  vec2 u=fract(at);
  u=u*u*(3.-2.*u);
  vec2 cell=floor(at);
  vec4 v=vec4(cell.x,cell.x+1.,cell.x,cell.x+1.);
  vec4 t=vec4(cell.y,cell.y,cell.y+1.,cell.y+1.);
  vec4 a=fract((v+16.)*.1321);
  vec4 b=fract((t+4.)*.3171);
  vec4 field=fract((a+b+1.)*(a*b*37.31+12.79));
  return mix(mix(field.x,field.y,u.x),mix(field.z,field.w,u.x),u.y)-.5;
}

// A 14 mm flush head can subtend anything from ten pixels to a fraction
// of one. Filter both axes in aircraft space before repeating the rows.
// These are impressions in the finish, not additional projected geometry.
float recess(float distance,float extent,float px){
  float w=max(.0004,px);
  return clamp((extent+.5*w-abs(distance))/w,0.,min(1.,2.*extent/w));
}
float countersunk(vec2 q,vec2 span){
  vec2 width=sqrt(span*span+vec2(.000042));
  vec2 p=q/width;
  float seal=exp(-1.37*dot(p,p))*min(1.,.000064/(width.x*width.y));
  // A light return from the opposite shoulder of the shallow dimple.
  return seal*(.52-.82*p.x-.72*p.y);
}

float capDetail(vec2 p,float radius,vec2 px,vec3 sun){
  float d=length(p);
  vec2 dir=p/max(.0001,d);
  float glare=dot(sun.xy,dir);
  float w=length(dir*px)+.00085;
  float disk=recess(d,radius,w);
  float groove=recess(d-radius+.006,.0044,w);
  float edge=recess(d-radius+.0145,.0029,w);
  float hub=recess(d,.37*radius,w);
  float catchRing=recess(d-.37*radius,.0031,w);
  // Fold a single octant onto the eight screws of the outer flange.
  vec2 v=abs(p);
  vec2 axes=vec2(max(v.x,v.y),min(v.x,v.y));
  if(axes.y>.41421356*axes.x)axes=vec2(axes.x+axes.y,axes.x-axes.y)*.70710678;
  float fastener=countersunk(axes-vec2(radius*.8,0.),vec2(length(px)*.707));
  float lever=recess(p.x-.006,.010,px.x)*recess(p.y,radius*.285,px.y);
  float latch=recess(p.x-.006,.0028,px.x)*recess(p.y,radius*.248,px.y);
  return .11*disk+.83*groove+(.24+.54*glare)*edge+
    .34*hub+.58*catchRing+.95*fastener-.465*lever+.37*latch;
}

float upperCover(vec3 p,float reach,inout float coverage){
  float y=abs(p.y);
  float at=clamp((y-4.4)*(511./32.96),.0,510.999);
  int index=1226+int(at);
  vec4 a=texelFetch(finishData,ivec2(0,index),0);
  vec4 b=texelFetch(finishData,ivec2(0,index+1),0);
  vec4 c=mix(a,b,fract(at));
  vec4 e=texelFetch(finishData,ivec2(1,index),0);
  float aft=mix(e.x,texelFetch(finishData,ivec2(1,index+1),0).x,fract(at));
  vec2 joint=texelFetch(finishData,ivec2(2,index),0).xy;
  vec2 q=vec2(p.x,y);
  vec2 dq=dFdx(q),dr=dFdy(q);
  vec2 px=sqrt(dq*dq+dr*dr+vec2(.000001));
  float nearEdge=min(min(y-4.41,37.30-y),min(p.x-c.w,aft-p.x));
  float area=smoothstep(-.02,.022,nearEdge);
  vec3 rail=p.x-c.xyz;
  vec3 grad=(b.xyz-a.xyz)*(511./32.96);
  vec3 dist=rail*inversesqrt(vec3(1.)+grad*grad);
  vec3 x=dFdx(rail),z=dFdy(rail);
  vec3 scale=sqrt((x*x+z*z)/(1.+grad*grad)+.000001);
  float pos=clamp((p.x-c.w)/(aft-c.w),0.,1.);
  float gap=y-joint.x-joint.y*pos;
  float across=0.,rivet=0.,trim=0.;
  float phase=fract(y*12.5+.383)-.5;
  float fade=1.-smoothstep(.028,.074,px.y);
  for(int j=0;j<3;j++){
    float s=dist[j],w=scale[j];
    float centre=recess(s,.0025,w);
    float line=recess(s-.0058,.0022,w);
    float track=recess(s,.047,w);
    // Filleted sealant, a shallow tooling mark and two staggered rows.
    trim+=.33*centre-.195*line+.033*track;
    float offset=s>.0?phase:fract(phase+1.)-.5;
    rivet+=countersunk(vec2(abs(s)-.028,offset*.08),vec2(w,px.y))*fade;
  }
  float sx=fract(p.x*12.5+.18)-.5;
  float skip=1.-smoothstep(.028,.076,px.x);
  across+=.36*recess(gap,.0022,px.y)-.19*recess(gap-.0052,.0023,px.y);
  float off=gap>.0?sx:fract(sx+1.)-.5;
  across+=.84*countersunk(vec2(abs(gap)-.023,off*.08),px.yx)*skip;
  float edge=abs(min(p.x-c.w,aft-p.x));
  float railWidth=max(.001,length(px*vec2(.82,.56)));
  float walk=.49*recess(edge,.0058,railWidth)-.21*recess(edge-.009,.0023,railWidth);
  walk+=.78*countersunk(vec2(edge-.032,phase*.08),vec2(railWidth,px.y))*fade;
  // Along the narrow rolled joints, dirt and polishing vary with use.
  // Keep the untreated border and the painted walkway distinct.
  vec2 flow=vec2(q.x,q.y-.029*q.x);
  float lacquer=streaks(flow*vec2(1.63,9.1));
  float polish=streaks(flow*vec2(5.61,42.7))*(1.-smoothstep(.007,.032,px.y));
  float wear=1.-smoothstep(.0,.15,abs(gap));
  float lines=area*(trim+.75*rivet+across)+walk;
  lines+=(.06+.078*wear)*lacquer+.046*polish;
  lines+=area*(.008+.021*wear);
  lines+=(.15+.12*polish)*exp(-21.*edge);
  lines+=.125*exp(-16.*abs(gap))*(.62+lacquer)*area;
  vec2 cap=q-e.yz;
  // A faint fan of streaks aft of each recessed fitting.
  float trail=smoothstep(.03,.16,cap.x)*(1.-smoothstep(.14,1.08,cap.x));
  float streak=abs(cap.y-.037*cap.x)/e.w;
  lines+=trail*(.062+.102*polish+.092*lacquer)*(1.-smoothstep(.29,1.32,streak));
  float reveal=(1.-smoothstep(.022,.116,length(px)))*(1.-smoothstep(e.w+.012,e.w+.064,length(cap)));
  if(reveal>.0){
    vec3 sun=sunDirection*vec3(1.,sign(p.y),1.);
    coverage*=1.-reveal*reach;
    lines=mix(lines,capDetail(cap,e.w,px,sun),reveal);
  }
  return reach*clamp(lines,-.4,.91);
}
