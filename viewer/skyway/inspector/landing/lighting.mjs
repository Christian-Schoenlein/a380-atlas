import cabinet from './cabinet.json' with {type:'json'}

const [front,trim,face,back]=cabinet.x,[rack,crest]=cabinet.depth
const lipX=front+rack,trimX=trim+crest,faceX=face+crest

// The directional and close-range fields store light in the original
// surface frame. Pull contact positions back to those coordinates. Keep
// fixture directions and view-dependent highlights in the new frame.
const mapping=`
  vec4 landingLight(vec3 p,vec3 n){
    vec4 q=vec4(p,1.);
    float a=abs(p.y);
    if(p.x>11.5&&p.x<=${back}&&a<.86&&p.z>=7.899&&p.z<=10.075){
      // The newly exposed strip of carpet was shadowed by the old
      // plinth. Continue the lit approach to the new toe recess.
      if(p.z<7.92&&n.z>.65){
        float u=clamp((p.x-11.5)/(${lipX}-11.5),0.,1.);
        q.x=mix(11.5+u*(${front}-11.5),p.x,smoothstep(.665,.825,a));
      }else if(p.x>=12.18&&a<.778){
        // Invert the cabinet map before looking up the original probes.
        // This keeps the lit shelf and fine shadows aligned to the books.
        float t=clamp((${back}-p.x)/(${back}-${trimX}),0.,1.);
        if(a>${cabinet.flat})q.y=sign(p.y)*(${cabinet.flat}+(a-${cabinet.flat})/(1.-${cabinet.taper}*t));
        if(p.x<${lipX})q.x=p.x-${rack};
        else if(p.x<${trimX})q.x=${front}+(p.x-${lipX})*${(trim-front)/(trimX-lipX)};
        else if(p.x<${faceX})q.x=p.x-${crest};
        else q.x=${back}+(p.x-${back})*${(back-face)/(back-faceX)};
      }
      return q;
    }
    if(p.x<5.55||p.x>10.946||a>1.23||p.z<5.13||p.z>8.74)return q;

    // Widen the small illuminated strip of carpet rather than exposing
    // black samples from underneath either old flight. Feather the sides
    // where it joins the uninterrupted transverse aisle by doors 1L/R.
    if(p.z<5.16&&n.z>.8){
      if(p.x>6.29&&p.x<7.61){
        float t=clamp((p.x-6.323)/1.231,0.,1.);
        float ax=mix(6.553,6.99,t);
        q.x=mix(ax,p.x,smoothstep(.71,.95,a));
      }
      return q;
    }
    if(p.x<6.35&&p.z<7.56){
      if(a<.525&&p.z<6.6){
        q.x=5.56+(p.x-5.56)*(.955/.745);
      }else if(a>.486&&a<1.175){
        // New cabinet returns have no old tangent-plane entry. Relight
        // these with the surrounding irradiance volume. The broad faces
        // and signs reuse the existing off-white partition behind them.
        q.w=0.;
        if(n.x>.88&&p.x>6.275){
          q.x=5.5755;
          q.w=.65;
        }
      }
      return q;
    }
    if(a<.727&&p.x>7.43&&p.z<6.25+.764*(p.x-7.586)){
      if(p.x>9.635&&p.x<9.78&&p.z<6.735)return q;
      q.x=10.946+(p.x-10.946)*(7./6.);
    }
    return q;
  }
`

export function landingLighting(js,patch){
  js=patch(js,'  struct CabinSample {',mapping+'  struct CabinSample {')
  js=patch(js,'vec3 biasPoint=vSurface+worldN*','vec4 sourceLight=landingLight(vSurface,worldN);vec3 biasPoint=sourceLight.xyz+worldN*')
  js=patch(js,'    shader.fragmentShader=contactDecl',`    if(partition)shader.fragmentShader=shader.fragmentShader
      .replace('CabinSample room;','CabinSample room;vec4 sourceLight=landingLight(vSurface,worldN);')
      .replace('room=interiorAt(vSurface+','room=interiorAt(sourceLight.xyz+')
    shader.fragmentShader=contactDecl`)
  js=patch(js,'nearIrradiance(vSurface,panelNormal,e/max(.001,cabinGain),area,lamps,lampPage);',
    'nearIrradiance(sourceLight.xyz,panelNormal,e/max(.001,cabinGain),area,lamps,lampPage);detailed.a*=sourceLight.w;')
  return js
}
