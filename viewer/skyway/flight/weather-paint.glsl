  // Match the aircraft response to the visible sky. All weights reach
  // zero outside the flight views, including in the opening sequence.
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
