// The same parcel must line up in direct view, its shadow and its
// reflection. Height and spans in metres. Bearing in milliradians.
attribute vec4 parcel,section;
bool faceted(){
  return parcel.x==-1647.&&parcel.y==-633.&&section.x==58.;
}
vec3 block(out mat2 building,out float t,out vec2 wall){
  float a=section.z*.001;
  building=mat2(cos(a),sin(a),-sin(a),cos(a));
  vec3 p=position;
  bool twist=faceted();
  // One World Trade Center. Let every lower edge meet the midpoint
  // above it and every upper edge meet the corner below. Turn the
  // diagonal on the two opposite faces to keep all eight facets flat.
  if(twist&&abs(normal.y)>.5)p.xz=vec2(-p.z,p.x);
  t=p.z+.5;
  float z=mix(section.x,section.y,t);
  wall=p.xy*parcel.zw;
  vec2 local=wall*mix(1.,mod(section.w,512.)/256.,t);
  if(twist&&t>.5)local=mat2(1.,1.,-1.,1.)*p.xy*32.33;
  return vec3(parcel.xy+building*local,z)*.001;
}
