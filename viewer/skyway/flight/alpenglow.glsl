vec3 twilightRidge(vec3 d,vec3 prev,vec3 chartLight){
  float t=ages.x;
  float zone=d.z+.038;
  float glow=exp(-abs(zone)*12.);
  float gold=exp(-abs(zone)*36.);
  float height=smoothstep(-.02,.224,zone);
  vec3 low=mix(vec3(1.,.51,.24),vec3(.864,.213,.32),t);
  vec3 high=mix(vec3(.081,.203,.542),vec3(.035,.078,.231),t);
  vec3 tint=mix(vec3(.264,.307,.603),high,height);
  vec3 c=mix(tint,vec3(1.,.44,.492),glow*.84);
  c=mix(c,low,gold);
  c+=gold*vec3(.17,.18,.19);
  c=mix(c,prev,.17*smoothstep(-.037,.047,d.z));
  c+=chartLight*height*(.17+.59*t);
  // A low crescent above the departing light.
  vec3 lunar=normalize(vec3(.6479,-.7617*solar.w,.093));
  vec3 left=normalize(vec3(lunar.y,-lunar.x,0.));
  vec3 top=cross(left,lunar);
  vec2 p=vec2(dot(d,left),dot(d,top))/.0094;
  float r=length(p);
  float aa=clamp(fwidth(r),.001,.25);
  float sil=(1.-smoothstep(1.-aa,1.+aa,r))*step(0.,dot(d,lunar));
  float cover=smoothstep(.979-aa,1.016+aa,length(p+vec2(.184,-.146)));
  float silver=sil*cover;
  c=mix(c,c*vec3(.69,.7,.85)+vec3(.05,.037,.021),sil);
  c+=silver*vec3(1.,.94,.83);
  c+=step(0.,dot(d,lunar))*vec3(.216,.184,.174)*(.17/(1.+.037*r*r)+.37/(1.+r*r));
  float band=smoothstep(.016,.047,d.z)*(1.-smoothstep(.085,.213,d.z));
  vec3 q=d*vec3(.187,.125,1.78)+vec3(.1,0.,.016);
  float f=.62*textureLod(vapor,q,0.).x+.25*textureLod(vapor,q*2.7+.3,0.).x+.13*textureLod(vapor,q*6.79+.8,0.).x;
  c+=band*smoothstep(.493,.691,f)*vec3(.149,.067,.023)*(1.-.86*t);
  return c;
}
