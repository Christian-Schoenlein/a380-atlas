  // Broaden the low sun along the wing's rolled finish. The reflection
  // follows the eye, while the slight waviness stays on the metal.
  if(byWindow>.001){
    float gold=smoothstep(-.068,-.014,sunDirection.z)*(1.-smoothstep(.045,.235,sunDirection.z));
    gold*=byWindow*climate.x*(1.-climate.z)*(1.-climate.y)*(1.-climate.y);
    float cover=phenomena.x*exp(-sq((phenomena.y+12.)*.031));
    gold*=1.-.68*cover;
    float span=abs(assembled.y);
    if(gold>.001){
      vec3 ray=reflect(-eye,n);
      float az=clamp(dot(ray.xy,sunDirection.xy)/max(.001,length(ray.xy)*length(sunDirection.xy)),0.,1.);
      float stripe=sin(span*1.3);
      float ripple=.23*sin(dot(assembled.xz,vec2(2.1,3.8))+span*2.7)+.115*sin(span*9.72+stripe);
      float trail=(.94+.085*stripe+.15*ripple)*exp(-abs(ray.z-sunDirection.z)*2.1)*pow(az,410.);
      float crisp=pow(az,1520.)*(ripple+.345)*smoothstep(6.,32.,span);
      float soft=pow(max(0.,dot(ray,sunDirection)),19.);
      skySpec+=vec3(1.,.395,.082)*gold*(.16*soft+1.22*trail+2.35*trail*trail*trail+3.1*crisp)*max(0.,n.z);
      vec3 bounce=vec3(.83,.258,.086)*gold;
      float angular=max(dot(normalize(sunDirection-vec3(0.,0.,.08)),ray),0.);
      skySpec+=bounce*(pow(angular,48.)*.38+pow(angular,418.)*.91+pow(1.-nv,3.)*.21);
      float flank=max(0.,dot(n,normalize(vec3(.19,-sign(assembled.y),-.01))));
      fill+=bounce*(.054*flank+.047*max(0.,-n.z))*ambient;
      direct*=1.+1.14*gold;
      fill*=1.+vec3(.13,.04,.04)*gold;
    }
  }
