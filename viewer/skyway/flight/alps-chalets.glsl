varying vec3 site;
varying vec3 finish;
varying vec3 surface;
#ifdef ROOFS
attribute vec4 parcel;
void main(){
  // IGN metres and half metres. Keep the two 8-bit pairs packed while
  // culling entire groups in JS. Shift both the roof and the footing.
  vec2 sides=vec2(mod(parcel.z,256.),mod(floor(parcel.z/256.),256.))*.5;
  float eaves=mod(parcel.w,256.)*.25;
  float pitch=min(sides.y*.29,4.7)*(1.-smoothstep(15.,25.,sides.y));
  float theta=floor(parcel.w/256.)*(3.14159265/256.);
  mat2 ridge=mat2(cos(theta),sin(theta),-sin(theta),cos(theta));
  vec2 centre=parcel.xy*.001;
  vec4 dem=readPeak(centre);
  float z=altitude(dem)+.129*(dem.a-.45);
  site=vec3(ridge*(position.xy*sides),position.z==0.?-17.:eaves+pitch*(position.z-1.));
  surface=vec3(position.xy*sides,0.);
  if(position.z<0.){
    vec2 side=abs(vec2(cos(theta),sin(theta)));
    float reach=eaves*(.29+1.41*day);
    site.xy=ridge*(position.xy*(sides+2.6+side*reach))+vec2(.5*reach,0.);
    vec4 floorSample=readPeak(centre+site.xy*.001);
    site.z=1000.*(altitude(floorSample)+.129*(floorSample.a-.45)-z)+2.;
    surface=vec3(position.xy,1.);
  }
  geo=vec3(centre,z)+site*.001;
  vec2 p=transpose(orientation())*(geo.xy-valley)-eyeGeo.xy;
  p.x-=56.*floor((p.x+28.)/56.);
  ray=vec3(p,geo.z-eyeGeo.z)-cameraPosition*.001;
  float tag=mod(dot(parcel.xy,vec2(13.,47.)),1571.);
  finish=vec3(tag/1571.,fract(tag*.037),1.-smoothstep(.51,.78,dem.b));
  gl_Position=projectionMatrix*vec4(mat3(viewMatrix)*ray,1.);
  gl_Position.z=gl_Position.w-.002*nearPlane;
}
#else
void main(){
  vec3 n=normalize(cross(dFdx(site),dFdy(site)));
  float r=length(ray);
  float lit=max(0.,dot(n,vec3(-.869,0.,.495)))*finish.z;
  float alpha=amount*(1.-smoothstep(10.,16.,r));
  if(surface.z>.5){
    float edge=max(abs(surface.x),abs(surface.y));
    float opacity=day*finish.z*.37*(1.-smoothstep(.336,.5,edge));
    if(opacity<.002)discard;
    gl_FragColor=vec4(.047,.063,.078,opacity*alpha);
    return;
  }
  float roof=step(.51,n.z);
  // Slate, red tile, rendered walls and a few bright metal roofs.
  vec3 slate=mix(vec3(.218,.225,.245),vec3(.397,.281,.206),smoothstep(.55,.88,finish.x));
  slate=mix(slate,vec3(.615,.604,.588),smoothstep(.91,.993,finish.y));
  vec3 wall=vec3(.753,.676,.579)*(.64+.36*finish.y);
  vec3 c=mix(wall,slate,roof)*(.48+1.06*lit)*(.78+.46*finish.x);
  vec2 slateUV=surface.xy*vec2(.397,.25);
  vec2 skylight=abs(fract(slateUV*.47)-.5);
  float aa=clamp(length(fwidth(slateUV))*.14,.021,.41);
  float hatch=1.-smoothstep(.103-aa,.103+aa,max(skylight.x,skylight.y));
  c*=1.-roof*hatch*.391;
  c=mix(c*vec3(.423,.493,.702)+vec3(.043,.047,.085),c,day);
  c*=mix(vec3(1.),vec3(.193,.24,.355),night);
  float warm=step(.28,finish.y)*(1.-day)*(.39+.61*night);
  // Random dark apartments interrupt the illuminated rows. When a
  // window is smaller than a sample, preserve its mean radiance.
  vec2 room=vec2((surface.x+surface.y)*.305,site.z*.314);
  vec2 delta=abs(fract(room)-.5);
  float width=clamp(length(fwidth(room))*.39,.051,1.);
  float lamp=fract(dot(floor(room),vec2(.418,.831))+finish.y);
  float litRoom=(1.-smoothstep(.236-width,.236+width,max(delta.x,delta.y)))*step(.36,lamp);
  litRoom=mix(litRoom,.172,smoothstep(.35,1.,width));
  c+=mix(vec3(1.,.415,.115),vec3(1.,.801,.604),finish.x)*warm*(1.-roof)*(.088+1.82*litRoom);
  float haze=.081+.31*smoothstep(5.,17.,r);
  vec3 fog=mix(vec3(.346,.395,.557),vec3(.617,.754,.893),day);
  c=mix(c,mix(fog,vec3(.063,.106,.205),night),haze);
  c=airLayer(c,groundPoint(ray),ray);
  gl_FragColor=vec4(c,alpha);
}
#endif
