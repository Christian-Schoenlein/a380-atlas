uniform vec3 pulse; // red beacon, paired white pulse, live sky weight

float lightPool(vec3 toLamp,vec3 normal){
  float rr=.017+dot(toLamp,toLamp);
  float incidence=max(.0,dot(normal,toLamp))*inversesqrt(rr);
  return incidence*.061/(.061+rr);
}

// A small spill on the nearby panels, in the same aircraft frame as
// the physical lenses. Stop as soon as the sockets leave the fuselage.
vec3 lampReturn(vec3 normal){
  vec3 p=assembled,result=vec3(.0);
  float wing=abs(p.y);
  if(wing>38.1&&p.x>47.){
    vec3 n=vec3(normal.x,sign(p.y)*normal.y,normal.z);
    p.y=wing;
    vec3 nav=assembled.y<0.?vec3(.281,.002,.001):vec3(.001,.17,.052);
    float forward=lightPool(vec3(49.21,39.634,10.05)-p,n);
    float aft=lightPool(vec3(51.17,39.582,10.04)-p,n);
    result=nav*forward+vec3(.43,.48,.56)*aft*pulse.y;
  }
  if(pulse.x>.001&&abs(p.x-24.3)<2.57&&wing<1.6){
    float red=.0;
    if(p.z>9.75){
      red=lightPool(vec3(24.558,-.242,10.942)-p,normal)
        +lightPool(vec3(25.107,.204,10.942)-p,normal);
    }else if(p.z<2.8){
      red=lightPool(vec3(23.553,0.,1.776)-p,normal);
    }
    result=vec3(.574,.006,.003)*red*pulse.x;
  }
  return result*pulse.z;
}
