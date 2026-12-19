// Shared surface model for paint, aluminium, moving titanium and acrylic.
// Lighting in linear scene space. The film cube includes the sRGB transfer.
uniform highp sampler3D film;
uniform highp sampler2D finishData;
uniform sampler2D hdr,atmosphere;
uniform float windscreen,observer;
uniform highp sampler2D shade;
uniform vec3 sunDirection,sunlight;
uniform vec4 climate;
uniform vec4 phenomena;
uniform vec3 skies,ages;
uniform float byWindow;
#define BANK_STEPS 28
// CLOUD FIELD
uniform vec3 strike,skyGain,groundGain;
uniform mat4 sunView;
uniform float edge,opened,part,side,rotorExposure,dispersion,diagram,shadows,hull,detail,replaceEngine;
uniform vec3 sh[9];
centroid varying vec3 worldPos,ourNormal,assembled;
centroid varying vec4 light;
centroid varying vec3 printUV;
uniform sampler2D labels,seams,washMap;
uniform int chart;
uniform float washStrength;
centroid varying vec4 sheet;
varying vec4 color,coating;
varying vec3 emissive;

const float PI=3.14159265359;
float sq(float z){return z*z;}
float s5(float x){float q=sq(x);return q*q*x;}
vec3 sky(vec3 n){
  return max(vec3(.006),sh[0]+sh[1]*n.x+sh[2]*n.y+sh[3]*n.z+sh[4]*n.x*n.y+sh[5]*n.y*n.z+sh[6]*n.z*n.x
      +sh[7]*(n.x*n.x-n.y*n.y)+sh[8]*(3.*n.z*n.z-1.));
}
vec3 environment(vec3 d,float r){
  vec2 uv=vec2(.5-atan(d.y,d.x)*(.5/PI),acos(clamp(d.z,-1.,1.))/PI);
  float level=clamp(7.9+2.*log2(r+.006),0.,6.);
  // A settled live sky fully replaces the studio HDR. Skip its two
  // atlas reads for both the base finish and the clear coat.
  vec3 original=vec3(.0);
  if(climate.x<1.){
    float a=floor(level);
    float b=min(6.,a+1.);
    float p=exp2(-a),q=exp2(-b);
    vec2 offsetA=a<.5?vec2(0.):vec2(1.-2.*p,2./3.);
    vec2 offsetB=b<.5?vec2(0.):vec2(1.-2.*q,2./3.);
    vec2 ratio=vec2(1.,2./3.);
    vec2 ab=vec2(.5/1024.,.5/768.);
    vec3 low=textureLod(hdr,offsetA+mix(ab,ratio*p-ab,uv),0.).rgb;
    vec3 high=textureLod(hdr,offsetB+mix(ab,ratio*q-ab,uv),0.).rgb;
    original=(exp2(12.*mix(low,high,fract(level)))-1.)*(1.035/128.);
  }
  if(climate.x<.00001)return original;
  // The moving sky is captured into a small reflection probe. Expand
  // its soft shoulder back to radiance before applying the metal BRDF.
  vec3 reflected=textureLod(atmosphere,uv,max(0.,level-.4)).rgb;
  vec3 radiance=reflected*reflected;
  radiance*=.56/max(vec3(.11),vec3(1.)-.82*radiance);
  return mix(original,radiance,climate.x);
}
// LIGHT FIELD
vec3 readWash(vec2 at){
  return (exp2(textureLod(washMap,at/vec2(1024.,1152.),0.).rgb*(255./32.))-1.)/256.;
}
vec3 profile(float x){
  float t=clamp(x*(143./71.5),0.,142.999);
  ivec2 i=ivec2(0,1738+int(t));
  vec3 a=texelFetch(finishData,i,0).xyz;
  vec3 b=texelFetch(finishData,i+ivec2(0,1),0).xyz;
  return mix(a,b,fract(t));
}
vec2 hullAddress(vec3 p,float side){
  float center=6.35+clamp((p.x-51.)/19.,0.,1.)*1.86;
  vec2 uv=vec2((p.x+.5)/72.,.5+atan(p.z-center,abs(p.y))/3.20);
  return vec2(0.,side<0.?192.:0.)+clamp(uv*vec2(1024.,192.),vec2(1.),vec2(1023.,191.));
}
// The compressed hemisphere spans fifteen degrees per sample. At a
// grazing angle it can put the horizon on a tailplane whose reflected
// ray meets the navy underside instead. Integrate the projected diameter
// of the pressure hull against one rough reflection lobe at that point.
vec4 hullReflection(vec3 origin,vec3 dir,float rough,vec4 hit) {
  float side=sign(origin.y);
  if(side*dir.y>=-.025||dispersion>=.99||washStrength<.5)return hit;
  vec3 p=origin;
  float approx=p.x-p.y*dir.x/dir.y;
  vec3 section=profile(approx);
  vec2 aim=dir.yz*vec2(1.,section.y);
  float unit=dot(aim,aim);
  vec2 start=(p.yz-vec2(0.,section.z))*vec2(1.,section.y);
  float along=-dot(start,aim)/max(unit,.001);
  if(along<=.1)return hit;
  float width=length(start+aim*along);
  float cone=max(.31,along*rough*rough*1.05);
  float cover=smoothstep(-cone,cone,section.x-width);
  float coverage=cover*(1.-dispersion)*smoothstep(0.,2.8,approx)*(1.-smoothstep(69.7,71.,approx));
  // Above the pressure barrel the ray can strike the swept stabiliser.
  float z=p.z-p.y*dir.z/dir.y;
  float dz=z-10.9;
  float sideEdge=min(approx-55.28-.964*dz,66.64+.46*dz-approx);
  float lowerEdge=min(z-9.75,24.09-z);
  float fin=smoothstep(-cone,cone,min(sideEdge,lowerEdge));
  float overall=max(coverage,(1.-dispersion)*fin);
  if(chart==2)overall=1.-sq(1.-overall);
  if(overall<=.001)return hit;
  float depth=sqrt(max(0.,(section.x*section.x-width*width)/unit));
  vec3 spot=p+dir*max(.0,along-depth);
  vec2 location=hullAddress(spot,side);
  vec3 skylight=max(vec3(.037,.062,.105),readWash(location));
  float h=spot.z-3.;
  float navy=min(spot.x-49.48-.38*h-.048*h*h,65.72-.11*(spot.z-8.3)-spot.x);
  float blue=smoothstep(-cone,cone,navy);
  vec3 pigment=mix(vec3(.83,.88,.92),vec3(.017,.027,.067),blue);
  vec3 returned=pigment*skylight;
  vec3 rudder=vec3(.0019,.0035,.0094);
  return mix(hit,vec4(mix(rudder,returned,cover),1.),overall);
}
vec3 specularSky(vec3 n,vec3 v,vec3 f,float r,float nv,vec4 hit){
  vec3 dir=normalize(mix(reflect(-v,n),n,r*r));
  vec3 incoming=mix(environment(dir,r),hit.rgb,hit.w);
  vec4 p=r*vec4(-1.,-.0275,-.572,.022)+vec4(1.,.0425,1.04,-.04);
  float v1=min(p.x*p.x,exp2(-9.28*nv))*p.x+p.y;
  vec2 ab=vec2(-1.04,1.04)*v1+p.zw;
  return incoming*(f*ab.x+ab.y);
}
vec3 ggx(vec3 base,float a,float nl,float nv,float nh,float vh){
  float k=a*a*a*a;
  float den=nl*sqrt(k+(1.-k)*nv*nv)+nv*sqrt(k+(1.-k)*nl*nl);
  float d=k/(PI*sq(1.-(1.-k)*nh*nh)+.00000001);
  return mix(base,vec3(1.),s5(1.-vh))*(.5*d/max(den,.000001));
}
float shadow(vec3 bias){
  if(shadows<.001)return 1.;
  vec3 a=(sunView*vec4(assembled+bias,1.)).xyz*.5+.5;
  float z=a.z-.00004;
  vec2 size=vec2(textureSize(shade,0));
  vec2 uv=a.xy*size-.5;
  ivec2 corner=ivec2(floor(uv));
  vec2 d=fract(uv);
  vec4 depths=vec4(texelFetch(shade,corner,0).x,texelFetch(shade,corner+ivec2(1,0),0).x,
                   texelFetch(shade,corner+ivec2(0,1),0).x,texelFetch(shade,corner+ivec2(1),0).x);
  vec4 tests=step(vec4(z),depths);
  return mix(1.,mix(mix(tests.x,tests.y,d.x),mix(tests.z,tests.w,d.x),d.y),shadows);
}
float hash(vec2 p){return fract(52.9820789*fract(dot(p,vec2(.06711056,.00583715))));}
vec3 display(vec3 linear){
  vec3 encoded=clamp(log2(1.+256.*max(linear,vec3(0.))*1.292353)/12.,0.,1.);
  return texture(film,(.5+31.*encoded)/32.).rgb;
}
// A travelling loft diagram. Axial stations lie in aircraft space and
// stringers follow the changing section of the pressure hull. Suppress
// frequencies that would become sub-pixel at shallow viewing angles.
float ruling(float level,float w){
  float scale=max(.00001,fwidth(level));
  float d=abs(fract(level+.5)-.5)/scale;
  return (1.-smoothstep(w-.48,w+.48,d))*(1.-smoothstep(.31,.67,scale));
}
vec3 exposed(vec3 c,float angle,float x) {
  vec3 p=assembled;
  float front=1.-smoothstep(-2.,32.,-x);
  float nearEdge=1.-smoothstep(.0,4.2,abs(x));
  float height=6.39+smoothstep(50.,71.,p.x)*1.68;
  float circum=atan(p.y,(p.z-height)*.84)*(10./PI);
  float station=(p.x-.21)/1.246;
  float fore=ruling(station-circum*.5,.48);
  float aft=ruling(station+circum*.5,.48);
  float bands=ruling(circum,.46);
  float strength=max(.95*bands,max(fore,aft)*.79);
  float rim=pow(1.-angle,3.);
  vec3 base=mix(c*.21,vec3(.047,.111,.182),.79);
  vec3 ink=vec3(.735,.897,.983);
  vec3 lines=mix(base,ink,min(1.,strength*.79+rim*.85));
  vec3 result=mix(c,lines,diagram*front);
  result+=vec3(.101,.23,.39)*nearEdge*diagram;
  return result;
}
// The corrosion-resistant finish and its three rolled joints follow
// the measured span stations of the loaded wing. Integrate their narrow
// glints over the pixel footprint instead of rasterising 5 mm tubes.
float inlay(vec3 at,vec3 halfRay,float facing,inout vec3 paint,inout vec4 brdf){
  float y=abs(at.y);
  float q=clamp((y-4.4)*(511./32.96),.0,510.999);
  ivec2 row=ivec2(0,1226+int(q));
  vec4 a=texelFetch(finishData,row,0);
  vec4 b=texelFetch(finishData,row+ivec2(0,1),0);
  vec4 c=mix(a,b,fract(q));
  float far=mix(texelFetch(finishData,row+ivec2(1,0),0).x,
                texelFetch(finishData,row+ivec2(1),0).x,fract(q));
  float border=min(min(y-4.41,37.30-y),min(at.x-c.w,far-at.x));
  float field=smoothstep(-.012,.013,border);
  paint=mix(paint,texelFetch(finishData,ivec2(0,31),0).rgb,field);
  brdf=mix(brdf,texelFetch(finishData,ivec2(1,31),0),field);
  vec3 ray=halfRay*vec3(1.,sign(at.y),1.);
  vec3 dx=(b.xyz-a.xyz)*(511./32.96);
  float dz=.097+.102*smoothstep(12.,38.,y);
  vec3 tilt=(dx*ray.x+(ray.y+ray.z*dz))*inversesqrt(vec3(1.+dz*dz)+dx*dx);
  vec3 intensity=exp(-35.*tilt*tilt);
  vec3 dist=vec3(at.x)-c.xyz;
  vec3 ux=dFdx(dist),uy=dFdy(dist);
  vec3 width=sqrt(ux*ux+uy*uy+vec3(.000008));
  vec3 amount=min(vec3(1.),.012/width)*exp(-3.2*dist*dist/(.000023+width*width));
  vec2 outer=vec2(at.x-c.w,far-at.x);
  vec2 ow=max(vec2(.006),fwidth(outer));
  vec2 bands=min(vec2(1.),.02/ow)*exp(-4.2*outer*outer/(.000081+ow*ow));
  return (dot(intensity,amount)*field+dot(bands,vec2(.58,.095)))*facing;
}
// FINE MARKS
void main() {
  if(replaceEngine>0.&&hash(gl_FragCoord.xy)<replaceEngine)discard;
  float section=assembled.x-edge;
  // Both the exterior and the observer model have a windshield frame.
  // Retire the exterior proxy behind the full-resolution sill and lining.
  if(observer>0. && hull>.5 && assembled.x<4.7){
    vec3 loc=(assembled-vec3(3.12,0.,7.14))/vec3(1.86,2.4,1.08);
    if(dot(loc,loc)<observer*observer)discard;
  }
  float wipe=part*opened;
  if(section>0. && wipe>.0001 && wipe>hash(gl_FragCoord.xy))discard;
  vec3 n=normalize(ourNormal);
  vec3 eye=normalize(cameraPosition-worldPos);
  // Preserve the actual smooth normal at the grazing edge of a curved panel.
  float nv=dot(n,eye);
  if(nv<-.035){n=-n;nv=-nv;}
  nv=clamp(nv,.001,1.);
  vec3 h=normalize(eye+sunDirection);
  float nh=clamp(dot(n,h),.0,1.), vh=clamp(dot(eye,h),.0,1.);
  float nl=dot(n,sunDirection);
  float occ=mix(clamp(light.w,0.,1.),1.,dispersion*.45);
  float transfer=sheet.w*washStrength*(1.-dispersion);
  float covered=0.;
  vec3 measured=vec3(0.);
  if(transfer>0.){
    vec2 at=sheet.xy;
    if(sheet.z<0.){
      if(chart==2)at.x+=256.;
      else if(chart==3)at.y+=104.;
      else if(chart==6)at.x+=192.;
      else at.y+=176.;
    }
    vec4 lookup=textureLod(washMap,at/vec2(1024.,1152.),0.);
    measured=(exp2(lookup.rgb*(255./32.))-1.)/256.*vec3(.955,.947,.951);
    covered=(1.-lookup.a)*(255./127.);
  }
  float influence=transfer*shadows*(1.-climate.x);
  float facing=0.;
  if(nl>0.){
    float hard=influence>.999?1.:shadow(.022*n);
    facing=mix(hard,1.-covered,influence);
  }
  float sunAO=.26+.74*sqrt(occ);
  float specAO=.055+.945*pow(occ,.92);
  float ambient=.4937+.5063*pow(occ,1.22);
  vec3 base=color.rgb;
  vec4 finish=coating;
  float highlight=0.;
  if(chart==9&&abs(frame.w+1.)<.5){
    float white=spinnerPaint(frame.xyz);
    base=mix(base,texelFetch(finishData,ivec2(0,68),0).rgb,white);
    finish=mix(finish,texelFetch(finishData,ivec2(1,68),0),white);
    ambient=mix(ambient,1.,white);
  }
  if(printUV.z==0.&&frame.w>1.5&&ourNormal.z>.45)highlight=inlay(assembled,h,facing,base,finish);
  if(printUV.z>.5){
    vec4 printColor=texture2D(labels,printUV.xy);
    if(printColor.a<.42)discard;
    base=printColor.rgb;
    specAO=1.;
    ambient=1.;
  }
  if(color.a<.99){
    // Cabin and cockpit glazing have reflective glass and a dark backing.
    base=mix(base,vec3(.022,.035,.053),.47);
  }
  vec3 f0=mix(vec3(.04),base,finish.g);
  vec3 tint=base*(1.-finish.g);
  // A single pixel can span a bevel or several degrees of curvature.
  // Convolve that cone with GGX before evaluating the narrow sun glint.
  vec3 dx=dFdx(ourNormal),dy=dFdy(ourNormal);
  float slope=min(.21,.13*(dot(dx,dx)+dot(dy,dy)));
  float r=sqrt(sqrt(min(1.,sq(sq(max(.06,finish.r)))+slope)));
  vec3 direct=sunlight*max(.0,nl)*facing;
  vec3 e=light.rgb*light.rgb;
  vec3 skylight=sky(n);
  if(printUV.z>.5)e=skylight;
  vec4 hit=response(assembled,n,normalize(mix(reflect(-eye,n),n,r*r*.6)),e,skylight);
  if(chart==1||chart==2||chart==3||chart==8)
    hit=hullReflection(assembled,normalize(mix(reflect(-eye,n),n,r*r*.6)),r,hit);
  vec3 gain=mix(groundGain,skyGain,smoothstep(-.71,.56,n.z));
  hit.rgb*=gain;
  vec3 skySpec=specularSky(n,eye,f0,r,nv,hit);
  if(chart==9&&frame.w< -1.5)skySpec+=fanReturn(frame.xyz,n,eye);
  if(chart==9&&frame.w<-.15&&frame.w>-.4){
    float facing=max(0.,dot(-frame.xyz,n));
    skySpec+=gain*vec3(.141,.147,.162)*facing;
  }
  // Match the cast of the high-contrast twilight profile in open shade.
  vec3 fill=mix(e,skylight,dispersion*.84)*ambient;
  fill*=mix(vec3(1.),vec3(.864,.954,1.016),smoothstep(.0,.45,n.z+.35));
  if(transfer>0.)fill=mix(fill,max(.085*skylight,measured),transfer);
  if(chart==9&&abs(frame.w+1.)<.5)fill+=vec3(.148,.157,.165)*ambient*(1.-.85*rotorExposure);
  fill*=gain;
  if(climate.w>.001){
    float incidence=max(dot(n,strike),0.);
    vec3 sheetLight=vec3(.46,.56,1.)*climate.w*climate.x;
    fill+=sheetLight*(.029+.43*incidence+.074*max(0.,n.z))*ambient;
    // The bright channel gives a tight glint inside the broad reflection
    // of the glowing cloud. Preserve the edge highlight on lacquer and glass.
    float aim=max(0.,dot(reflect(-eye,n),strike));
    float glint=pow(aim,mix(280.,46.,r));
    float rim=pow(1.-nv,3.)*smoothstep(.59,.98,aim);
    float glass=printUV.z<-.5?1.:finish.g;
    skySpec+=sheetLight*((.11+.71*glass)*pow(aim,21.)+(.64+1.76*glass)*glint+.42*rim);
  }
  // SKY LIGHT
  // A soft penumbra precedes the sunlit edge as the bank passes over
  // the wing. Work in metres so it stays on the jet during an orbit.
  float openSky=0.;
  if(bank.z>.001){
    float along=worldPos.x+.46*bank.x*worldPos.y-.77*worldPos.z;
    openSky=1.-smoothstep(20.,39.,along-.825*phenomena.y);
    vec3 bounced=beamColor*(.09*max(.0,n.y*bank.x)+.05*max(.0,-n.z));
    fill=mix(fill,fill*mix(vec3(.64,.64,.78),vec3(1.13,1.04,1.04),openSky)
      +bounced*(.15+.38*openSky)*ambient,bank.z);
    direct*=mix(1.,.35+1.79*openSky,bank.z);
  }
  vec3 diffuse=tint*(fill+direct*(sunAO/PI));
  vec3 spec=skySpec*specAO+direct*ggx(f0,r,max(0.,nl),nv,nh,vh)*sqrt(sunAO);
  vec3 surface=diffuse+spec+emissive;
  float lamps=climate.x*max(max(climate.z,.4*climate.y),.16*(1.-smoothstep(-.03,.12,sunDirection.z)));
  if(lamps>.001){
    if(pulse.z>.001&&dispersion<.024)surface+=lampReturn(n)*lamps*(1.-smoothstep(.001,.024,dispersion));
    // Two tail-logo floodlights, each aimed at the vertical stabiliser.
    // The light pool follows the physical surface through an orbit.
    float dz=assembled.z-16.35;
    vec2 pool=vec2(assembled.x-62.79-.38*dz,dz)*vec2(.284,.184);
    float fin=exp(-dot(pool,pool))*smoothstep(10.,12.5,assembled.z)*abs(n.y);
    surface+=lamps*(1.-dispersion)*fin*(tint*vec3(.43,.5,.68)+vec3(.012,.017,.024));
  }
  if(finish.b>.001){
    float a=r*.64;
    vec3 clear=vec3(.04);
    vec3 coat=specularSky(n,eye,clear,a,nv,hit)*specAO+direct*ggx(clear,a,max(0.,nl),nv,nh,vh)*sqrt(sunAO);
    surface+=finish.b*(coat-surface*(.04+.96*s5(1.-nv)));
  }
  if(chart==9&&frame.w< -1.5&&rotorExposure>.0)
    surface=exposeFan(surface,frame.xyz,sheet.xyz);
  if(chart!=9&&printUV.z==0.&&frame.z>.5){
    vec2 mark=frame.xy;
    if(frame.w>.5&&ourNormal.z<0.)mark.y+=640./3072.;
    float coverage=texture2D(seams,mark).r;
    if((chart==4||chart==7)&&assembled.x<1.38)
      coverage=noseStrips(assembled);
    if(chart==2)coverage=.69*(1.-exp(-6.*coverage));
    else if(chart==1||chart==8)coverage=.34*(1.-exp(-9.1*coverage));
    float etching=0.;
    if(chart==8&&ourNormal.z>.45){
      float reach=1.-smoothstep(12.,29.,length(worldPos-cameraPosition));
      if(reach>0.)etching=upperCover(assembled,reach,coverage);
    }
    surface*=1.-coverage;
    surface+=highlight*sunlight*.61;
    surface*=1.-etching;
  }
  float opacity=1.;
  if(printUV.z<-.5){
    float through=.75*pow(nv,.64);
    vec3 ray;
    vec3 cabin=windowLight(-eye,sign(assembled.y),ray)*vec3(.85,.94,.98);
    if(lamps>.001){
      // The pane field already contains the individual window shades,
      // trim and seat backs. Expose that detail as cabin light takes over.
      float radiance=dot(cabin,vec3(.31,.58,.11));
      float level=coating.w;
      float shade=radiance/(radiance+.058);
      float wash=.64+.46*smoothstep(.02,.74,printUV.y);
      vec3 tone=mix(vec3(.58,.609,.77),vec3(1.,.661,.327),smoothstep(.17,.79,level));
      vec3 warm=tone*wash*(.21+shade*2.35)*level;
      float pane=hash(vec2(floor(.5-printUV.z),91.));
      float opening=reveal(ray,level+.16*(pane-.5));
      vec3 lit=(1.+2.7*skies.z+1.45*skies.x)*warm+cabin*vec3(2.92,2.5,1.85);
      cabin=mix(cabin,lit*opening,lamps);
    }
    surface=mix(surface,cabin,through*(1.-dispersion));
    opacity=1.-through*dispersion*(1.-diagram);
  }
  vec3 outColor=display(surface);
  if(color.a<.42 && assembled.x<4. && assembled.z>6.7){
    vec3 ray=reflect(-eye,n);
    vec2 uv=vec2(.5-atan(ray.y,ray.x)*(.5/PI),acos(clamp(ray.z,-1.,1.))/PI);
    vec3 reflection=textureLod(atmosphere,uv,1.9).rgb;
    float rim=s5(1.-nv);
    vec3 coatingTint=mix(vec3(.44,.67,.86),vec3(.88,.965,1.),rim);
    // Faint blue-green transmission, a second sky reflection and a growing
    // Fresnel return across the side panes of the flight deck.
    outColor=outColor*.84+(reflection*coatingTint)*(.205+.56*rim);
    outColor=deckGlass(outColor,reflection,eye,rim,lamps);
    opacity=(1.-.26*windscreen*(1.-rim)*(1.-diagram))*(1.-observer);
  }
  if(diagram>.001&&part>.5)outColor=exposed(outColor,nv,section);
  outColor=mix(outColor,vec3(.90,.96,1.),wipe*(1.-smoothstep(.0,.115,abs(section)))*.88);
  outColor+=vec3(.22,.38,.52)*wipe*(1.-smoothstep(.05,.81,abs(section)));
  if(bank.z>.001){
    float ridge=assembled.x+.29*bank.x*assembled.y-.584*phenomena.y-23.;
    float crown=pow(1.-nv,7.)*min(1.,.31+max(.0,n.z));
    float band=pow(max(0.,dot(n,vec3(-.242,.605*bank.x,.758))),4.);
    float strip=exp(-ridge*ridge*.015)*band*smoothstep(.03,.31,dot(base,vec3(.34)))*smoothstep(2.,6.,assembled.z);
    float reflection=pow(max(.0,nh),70.);
    outColor+=beamColor*bank.z*(.12*crown+.205*strip+.36*reflection);
    vec4 fog=integrateBank(cameraPosition,-eye,sunDirection,length(cameraPosition-worldPos));
    outColor=sqrt(max(vec3(.0),outColor*outColor*(1.-fog.a)+fog.rgb));
  }
  gl_FragColor=vec4(outColor+(hash(gl_FragCoord.xy)-.5)/255.,opacity);
}
