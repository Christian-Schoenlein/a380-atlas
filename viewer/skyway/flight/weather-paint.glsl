  // Match the aircraft response to the visible sky. All weights reach
  // zero outside the flight views, including in the opening sequence.
  // Backlit lacquer catches a much wider part of the coloured sky
  // than the direct sun. Resolve that low horizon analytically so the
  // reflection stays with the curved surface between probe updates.
  float dusk=climate.x*(1.-byWindow)*(1.-climate.y)*(1.-climate.z);
  dusk*=smoothstep(-.071,-.014,sunDirection.z)*(1.-smoothstep(.043,.235,sunDirection.z));
  dusk*=1.-max(max(skies.x,skies.y),skies.z);
  dusk*=1.-.74*bank.z;
  if(dusk>.001&&chart!=9){
    vec3 sunTint=vec3(1.,.044,.044)+vec3(0.,sunlight.yz/max(.44,sunlight.x));
    vec3 ray=reflect(-eye,n);
    float aim=max(0.,dot(ray,sunDirection));
    float low=pow(aim,21.);
    float crown=pow(1.-nv,3.)*smoothstep(.26,.94,-dot(eye,sunDirection));
    float horizon=exp(-79.*sq(ray.z+.065));
    // Average the sun lobe over the same normal cone as the BRDF.
    float lobe=1./(1.+455.*slope);
    float halo=.282*low+2.64*lobe*pow(aim,177.*lobe)+.31*crown;
    halo+=horizon*(.064+.306*aim*aim)*(.38+.64*finish.g);
    float cover=.55+.45*smoothstep(-.33,.67,n.z);
    // The thin film is on the continuous panels and lacquered decals.
    // Avoid bright single-pixel glints on recessed screws and seals.
    float enamel=(printUV.z>.5||frame.z>.5)?1.:smoothstep(.0,.205,finish.b);
    halo*=.018+.982*enamel*smoothstep(.32,.82,ambient);
    skySpec+=sunTint*dusk*halo*cover*(1.-.78*hit.w);
    vec3 clouds=mix(sunTint,vec3(1.,.55,.63),.39);
    float bounce=.008+.076*max(.0,-n.z)+.027*sq(1.-abs(n.z));
    clouds+=vec3(.0,.129,.306);
    fill+=clouds*dusk*bounce*ambient;
  }
  if(skies.x>.001){
    vec3 glaze=vec3(1.,.287,.138);
    float bright=pow(max(0.,dot(n,normalize(vec3(-.2,.72*sign(sunDirection.y),.69)))),18.);
    skySpec+=skies.x*glaze*(.31+.64*(1.-ages.x))*(.34*pow(1.-nv,3.)+.105*bright);
    fill+=skies.x*vec3(.015,.006,.02)*ambient;
  }
  if(skies.y>.001){
    float rain=skies.y;
    vec3 shine=vec3(1.,.764,.481);
    float sweep=smoothstep(-14.,29.,ages.y*125.-assembled.x+.28*assembled.y-12.);
    direct*=mix(1.,mix(.162,1.31,sweep),rain);
    fill*=mix(vec3(1.),mix(vec3(.45,.64,.838),vec3(.86,.939,1.03),sweep),rain);
    skySpec*=mix(1.,.86+.44*sweep,rain);
    skySpec+=shine*rain*sweep*pow(1.-nv,3.)*.075*max(.0,n.z);
    r=max(.031,r*(1.-.12*rain));
    if(byWindow>.5&&abs(assembled.y)>3.96){
      float wet=textureLod(moisture,assembled*vec3(.032,.16,.17),0.).r;
      float reflected=exp(-481.*pow(abs(n.x-.038*sign(ourNormal.z)),2.));
      fill*=mix(vec3(1.),vec3(.58,.68,.75),rain);
      direct*=1.-.21*rain;
      skySpec+=rain*vec3(.13,.21,.33)*(.37+wet)*smoothstep(.53,1.,n.z);
      skySpec+=shine*rain*(reflected*.14)*(.49+.47*wet);
    }
  }
  if(skies.z>.001){
    float eclipse=skies.z*climate.z;
    float penumbra=pow(1.-nv,4.);
    float ridge=pow(abs(dot(n,normalize(vec3(.015,.483*sign(eye.y),.886)))),13.);
    skySpec+=eclipse*(vec3(.146,.148,.258)*penumbra+vec3(.014,.032,.062)*ridge);
    fill*=mix(vec3(1.),vec3(.517,.755,.923),eclipse);
    fill+=vec3(.013,.014,.025)*eclipse*ambient;
    float glint=exp(-abs(1.48*pow(abs(ages.z*2.-1.),3.)-.063)*29.);
    skySpec+=skies.z*glint*vec3(.158,.234,.405)*ridge*max(.0,n.z)*max(0.,.8-abs(n.x));
  }
