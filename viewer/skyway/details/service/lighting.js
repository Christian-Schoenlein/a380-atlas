import {Sphere,Vector3} from 'three'

// The glass is part of the survey model. Reflect the original pair of
// material groups through the glass and clip the reflection at its edges.
// The linked copies reuse the same VAOs, textures and draw programs.
export function serviceMirror(group){
  for(const original of group.children.slice()){
    for(const y of [.9835,1.136]){
      const m=original.clone()
      m.position.y=2*y
      m.scale.y=-1
      if(y===1.136){
        // The small mirror is entirely outside most portrait framings.
        // Cull at its aperture, not at the bounds of the reflected room.
        m.frustumCulled=true
        m.boundingSphere=new Sphere(new Vector3(10.829,y,9.45),.105)
      }
      group.add(m)
    }
  }
}

export const mirrorClip=`
      // Intersect the ray with the closer disc before testing the doors.
      // Keep the bevel intact. The metal trim is in front of the glass.
      bool replica=abs(world.y-point.y)>.0001;
      if(replica||world.y<1.1361){
        bool roundCopy=replica&&world.y+point.y>2.12;
        vec2 ray=(world.xz-cameraPosition.xz)/min(-.0001,world.y-cameraPosition.y);
        vec2 disc=cameraPosition.xz+ray*(1.136-cameraPosition.y)-vec2(10.829,9.45);
        bool inDisc=dot(disc,disc)<.1038*.1038;
        if(roundCopy!=inDisc||(roundCopy&&point.y<1.1365))discard;
        if(!roundCopy&&(replica||world.y<.98365)){
          vec2 at=cameraPosition.xz+ray*(.9835-cameraPosition.y);
          bool inside=at.x>9.551&&at.x<11.134&&at.y>8.996&&at.y<9.880&&abs(at.x-9.843)>.004&&abs(at.x-10.805)>.004;
          if(replica!=inside||(replica&&point.y<.9838))discard;
        }
      }
`
export const serviceLighting=`
    #ifdef WASHROOM
      vec3 du=dFdx(point),dv=dFdy(point);
      ${mirrorClip}
      // Evaluate the room lighting in the unmirrored coordinate frame.
      if(replica){r.y=-r.y;n.y=-n.y;}
      bool chrome=id==215.||id==209.;
      bool brushed=id==213.;
      bool timber=id==232.;
      bool soft=id==219.||id==233.;
      vec2 wall=point.xz+r.xz*(.9925-point.y)/min(r.y,-.001);
      float strips=band(abs(wall.x-10.4795)-.5945,.00044)*band(max(0.,abs(wall.y-9.45)-.373),.001)*smoothstep(.0,.13,-r.y);
      vec2 roof=point.xy+r.xy*(9.715-point.z)/max(r.z,.001);
      float bulb=band(abs(roof.x-10.19)-.749,.009)*band(roof.y-1.257,.031)*smoothstep(.0,.12,r.z);
      float rail=band(r.z+.14-.24*r.y,.0033)*smoothstep(.04,.44,r.y);
      float lamp=bulb+strips+rail*.72;
    #else
      bool chrome=id==192.;
      bool brushed=id==183.||id==184.||id==203.||id==209.;
      bool timber=id==204.;
      bool soft=id==200.;
      vec2 roof=point.xy+r.xy*(9.972-point.z)/max(r.z,.001);
      float ov=band(roof.x-18.232,.0063)*band(max(abs(roof.y)-.942,0.),.009);
      float bar=band(roof.y+1.735,.0063)*band(max(abs(roof.x-19.035)-.56,0.),.009);
      float lamp=(ov+bar)*smoothstep(.0,.29,r.z);
      lamp+=band(r.z-.286,.0032)*smoothstep(.08,.56,r.y);
    #endif

    // The projected rail and lamp reflections slide along the rolled metal
    // and gloss coating. The grain stays fixed to the aircraft.
    float tone=dot(c,vec3(.269,.642,.089));
    float speckle=noiseAt(point*196.);
    float edge=clamp(graze,0.,1.);
    vec3 ivory=vec3(1.,.927,.823),ice=vec3(.816,.901,1.);
    if(chrome||brushed){
      float polish=chrome?1.:.34;
      #ifdef GALLEY
        if(id==209.)polish=.70;
      #endif
      float brush=noiseAt(point*vec3(10.,10.,291.));
      float side=r.x+.316*r.y-.083*r.z+.073*sin(3.*point.x);
      float shadow=band(side-.583,.042)+.62*band(side+.867,.011);
      float horizon=smoothstep(-.32,.19,r.z)-.48*smoothstep(.204,.35,r.z);
      float strip=band(side+.467,.0061)+.67*band(side-.862,.0033);
      float slit=band(side+.371,.00029)+band(side-.057,.000625);
      vec3 env=ivory*(.124+.602*horizon+.388*strip+lamp*.442);
      env+=ice*(.315*slit+.323*band(r.z-.572,.013)+.184*edge);
      env*=max(.15,1.-.91*shadow);
      env+=vec3(.995,.87,.769)*(.237*band(r.z+.28,.006));
      float mask=smoothstep(.014,.523,tone);
      c=mix(c,env*mask,polish*.805);
      c+=ivory*lamp*.145+ice*.136*edge;
      c*=1.+brush*(chrome?.045:.118)+.033*speckle;
    }else if(timber){
      vec3 uvw=point*vec3(77.,77.,2.15);
      float figure=noiseAt(uvw)*.34+noiseAt(uvw*3.1)*.19;
      c*=1.+figure+.033*speckle;
      c+=ivory*(.105*lamp+.136*edge);
    }else if(soft){
      c*=1.+.117*speckle;
      c+=ivory*.068*edge;
    }else{
      c*=1.+.047*speckle;
      c+=ivory*(.048*lamp+.061*edge);
    }
    #ifdef WASHROOM
      if(id==232.){
        mat3x2 grain=mat3x2(.05,5.83,.07,5.,2.15,.12);
        float streak=textureGrad(wool,grain*point,grain*du,grain*dv).a-.5;
        c*=1.+vec3(.29,.34,.42)*streak;
      }
      if(soft){
        mat3x2 weave=mat3x2(7.,0.,0.,7.,1.4,-7.);
        float yarn=textureGrad(wool,weave*point,weave*du,weave*dv).b-.5;
        c*=1.+.42*yarn;
      }
      if(id==231.){
        c=vec3(1.,.98,.917)+.036*edge;
      }else if(id==229.){
        c*=.897+.175*speckle;
        c+=ivory*(.18*lamp+.092*edge);
      }else if(id==236.||id==237.){
        // A little transmitted light at the edges of the rose petals.
        float velvet=.074*noiseAt(point*443.)+.24*dot(n,normalize(vec3(.217,.576,.93)));
        c=vec3(c.r*1.049,c.g*.74,c.b*.851)*(1.+velvet);
        c+=vec3(.185,.067,.053)*(.119+edge);
      }else if(id==235.)c*=vec3(.85,1.219,.83);
      else if(id==222.)c+=ivory*.124*lamp+ice*.053*edge;
      else if(id==227.)c+=ivory*(.068*band(r.z-.27,.022)+.114*edge);
      // Finite strips set into the left and right sides of the vanity.
      // Let the nearest end cap own the falloff above and below the tube.
      float spill=0.;
      for(int i=0;i<2;i++){
        vec3 toLamp=vec3(i==0?9.885:11.074,.9925,clamp(point.z,9.072,9.828))-point;
        float d2=dot(toLamp,toLamp);
        float facing=max(0.,dot(n,toLamp))*inversesqrt(d2+.0001);
        spill+=(.32+.68*facing)/(.017+d2);
      }
      c+=ivory*.0038*spill*min(1.,tone*2.);
      c=pow(max(c,vec3(0.)),vec3(1.11))*vec3(1.009,1.022,1.055);
      if(replica)c=mix(c*vec3(.931,.965,.977),vec3(.712,.773,.821),.045);
    #else
      if(id==199.||id==189.)c+=ice*(.064*band(r.z-.25,.031)+.086*edge);
      if(id==205.||id==206.)c+=ivory*(.161*lamp+.18*band(r.x-.123,.006));
      if(id==197.)c=vec3(1.,.61,.188);
      if(id==198.)c=vec3(.581,1.,.764);
      if(id==196.)c=mix(c,vec3(tone),.28)+ice*.027*lamp;
      c=pow(max(c,vec3(0.)),vec3(1.113))*vec3(.977,1.008,1.056);
    #endif
    // Roll the hottest lamp cores gently into white.
    c-=.351*max(c-.86,0.);
`
