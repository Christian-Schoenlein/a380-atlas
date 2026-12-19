// Same shape for the bent skins, the visible lenses and their halos.
// The root is fixed. The second mode has a node near 80% of the span.
// An engine, including its rotating fan, rides a single rigid tangent.
uniform vec3 gust;
void bendWing(inout vec3 p,inout vec3 n,float station){
  float side=sign(p.y);
  float span=station>0.?station:abs(p.y);
  float f=max(0.,(span-6.60)/33.27606);
  float dz=f*f*dot(gust.xy,vec2(1.30-.30*f,4.-5.*f));
  float slope=side*f*dot(gust.xy,vec2(2.60-.90*f,8.-15.*f))/33.27606;
  float c=inversesqrt(1.+slope*slope);
  mat2 rotation=mat2(c,slope*c,-slope*c,c);
  vec2 pivot=vec2(side*span,4.632+.0817*(span-6.6)+3.09*f);
  p.yz=pivot+rotation*(p.yz-pivot)+vec2(-.139*side*dz,dz);
  n.yz=rotation*n.yz;
}
