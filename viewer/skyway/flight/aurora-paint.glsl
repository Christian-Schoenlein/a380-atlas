if(phenomena.z>.001){
    // Temper the moonlit flank so cabin lights read from either side.
    direct*=1.-.88*phenomena.z*smoothstep(.0,.56,-n.y);
    float altitude=smoothstep(-.09,.21,reflect(-eye,n).z);
    float sweep=.5+.5*cos(phenomena.w*.48-assembled.x*.084);
    vec3 radiance=vec3(.009,.049,.048)*(.58+sweep*.85);
    float rim=1.-nv;
    float strip=pow(max(0.,dot(vec2(abs(n.y),n.z),vec2(.601,.799))),9.);
    skySpec+=phenomena.z*(radiance*altitude*(.18+.41*rim*rim)*smoothstep(-.3,.1,n.z)
      +strip*(.35+.59*sweep)*vec3(.013,.05,.034));
    fill+=phenomena.z*radiance*max(0.,.125+.24*n.z)*ambient;
  }
