uniform float houses;
varying vec3 ray,local;
varying vec4 style;
varying vec3 facade;
varying vec2 tile,extents;
varying vec3 screen;
varying float floors;

#ifdef BUILDINGS
attribute vec4 parcel;
uniform sampler2D harbour;
void main(){
  vec2 lot=.001*(parcel.xy-32768.);
  vec2 origin=lot-vec2(23.3,1.6);
  vec2 span=vec2(mod(parcel.z,256.),floor(parcel.z/256.));
  float height=mod(floor(parcel.w/256.),128.);
  float residential=step(32768.,parcel.w);
  floors=smoothstep(14.,42.,height);
  float heading=mod(parcel.w,256.)*(3.14159265/256.);
  mat2 rotate=mat2(cos(heading),sin(heading),-sin(heading),cos(heading));
  mat2 compass=mat2(chart.z,-chart.w,chart.w,chart.z);
  float pitch=min(.295*span.y,.42*height)*residential;
  float wall=height-.59*pitch;
  float t=position.z;
  float z=t<.5?0.:wall+pitch*(t-1.);
  vec2 sides=position.xy*span;
  vec2 delta=compass*rotate*sides;
  extents=span*.5;
  facade=vec3(sides,z);
  if(t<0.){
    vec2 shift=-sun.xy*height/max(.315,sun.z);
    shift*=smoothstep(-.032,.094,sun.z);
    vec2 offset=transpose(compass*rotate)*shift;
    delta=compass*rotate*(position.xy*(span+abs(offset)+4.))+.5*shift;
    facade=vec3(position.xy,-1.);
  }
  local=vec3(delta,z);
  float terrain=max(0.,textureLod(harbour,harbourUV(origin),2.64).a*1.02-.384);
  if(t>.5)terrain+=.00029*fract(parcel.x*.17+parcel.y*.293);
  vec2 xy=compass*(origin-chart.xy)+.001*delta;
  ray=vec3(xy,terrain+.001*z-survey.x-dot(xy,xy)/12742.)-.001*cameraPosition;
  float tag=mod(dot(parcel.xy,vec2(17.,53.)),1637.);
  float limit=max(step(11.,height),step(730.,span.x*span.y));
  float reach=mix(houses,28.,limit);
  float alpha=1.-smoothstep(.78*reach,reach,length(origin-chart.xy));
  alpha*=1.-smoothstep(8.42,9.58,length(lot))*(1.-limit);
  style=vec4(tag/1637.,fract(tag*.039756),residential,alpha);
  tile=origin;
  gl_Position=projectionMatrix*vec4(mat3(viewMatrix)*ray,1.);
  screen=gl_Position.xyw;
  gl_Position.z=gl_Position.w-.002*max(2.4,survey.z);
}
#else
uniform float dusk;
uniform vec3 skies,structures;
uniform vec4 bank;
uniform sampler2D bankView,approach,streetChart;
uniform float yardLight;
uniform vec2 localMaps;

float fixture(float coord,float fill){
  // A zinc seam can be much narrower than a pixel. Integrate the
  // periodic band across its footprint, including across both ends.
  float w=clamp(fwidth(coord),.047,2.);
  vec2 p=coord+vec2(-.5,.5)*w+.5*fill-.5;
  vec2 total=floor(p)*fill+min(fract(p),vec2(fill));
  return mix((total.y-total.x)/w,fill,smoothstep(.71,1.66,w));
}

void main(){
  vec3 d=normalize(ray);
  vec2 ground=tile+vec2(23.3,1.6)+mat2(chart.z,chart.w,-chart.w,chart.z)*local.xy*.001;
  vec2 fine=.5+atan(ground/8.)*vec2(.43478261,-.43478261);
  vec2 sampleSize=max(vec2(.000051),fwidth(fine));
  float localMap=1.-smoothstep(11.,15.,length(ground));
  float bias=clamp(log2(3328.*max(sampleSize.x,sampleSize.y)),0.,4.);
  vec2 detail=textureLod(approach,fine,bias).rg;
  float alpha=style.w*approachWeight(tile,d)*climate.x*structures.y;
  vec3 deck=cumulus(d);
  // Match the veil already in the background. On a roof directly under
  // a cloud only a small fraction of its contrast should survive.
  alpha*=pow(max(0.,1.-deck.g),2.32);
  if(bank.z>.001)alpha*=1.-texture2D(bankView,.5+.5*screen.xy/screen.z).a;
  alpha*=(1.-.81*skies.y)*(1.-dusk);
  float daylight=smoothstep(-.046,.28,sun.z);
  float night=climate.z;
  if(facade.z<-.5){
    float edge=max(abs(facade.x),abs(facade.y));
    float opacity=(1.-smoothstep(.28,.5,edge))*alpha*(.114+.409*daylight);
    if(opacity<.003)discard;
    gl_FragColor=vec4(.036,.054,.096,opacity);
    return;
  }
  vec3 normal=normalize(cross(dFdx(local),dFdy(local)));
  float lit=max(0.,dot(normal,sun));
  float roof=step(.51,normal.z);
  float fog=groundFog(length(ray));
  float shadow=cumulus(normalize(d+vec3(sun.xy,0.)*.195)).g;
  float index=style.x,tag=style.y,home=style.z;
  // Siding, brick, gabled slate and broad metal roofs in industrial parks.
  vec3 brick=mix(vec3(.348,.217,.162),vec3(.692,.617,.518),tag);
  vec3 siding=mix(brick,vec3(.687,.721,.709),smoothstep(.28,.74,index));
  vec3 slate=mix(vec3(.191,.204,.219),vec3(.419,.386,.362),index);
  slate=mix(slate,vec3(.529,.291,.187),smoothstep(.868,.987,tag));
  vec3 tin=mix(vec3(.31,.326,.34),vec3(.82,.828,.819),index);
  vec3 roofColor=mix(tin,slate,home);
  vec2 closeUV=.5+atan((ground-vec2(1.35,0.))/3.1)*vec2(.495049505,-.495049505);
  vec2 clip=min(closeUV,1.-closeUV);
  float closeup=yardLight*smoothstep(.011,.096,min(clip.x,clip.y));
  float localRoof=texture2D(streetChart,closeUV).r-.502;
  float seam=fixture(facade.x*.21,.781);
  float skylight=fixture(facade.y*.094,.272)*fixture(facade.x*.151,.47);
  vec2 inset=extents-abs(facade.xy);
  float edge=min(inset.x,inset.y);
  float px=max(.24,fwidth(edge));
  float rim=(1.-smoothstep(.24-.41*px,1.12+.4*px,edge))*(1.-smoothstep(1.,4.7,px));
  float plant=fixture((facade.y+index*11.)*.031,.335)*fixture((facade.x+21.*tag)*.045,.256);
  float vent=fixture((facade.y+index*11.+2.)*.031,.358)*fixture((facade.x+21.*tag+2.)*.045,.262);
  float grate=fixture((facade.x+21.*tag)*.28,.6);
  float row=fixture(facade.y*.092,.079);
  float variation=.843+.163*seam+.214*skylight+.116*row-.337*vent+.14*plant*(1.+grate);
  variation=mix(variation,.79+.185*seam+.139*tag,home);
  // Many industrial roofs are broad sheets of tar or pale membrane.
  // Read rooftop plant and seams from the close survey when available.
  float surveyRoof=closeup*(1.-home)*smoothstep(2.,6.,edge);
  variation=mix(variation,mix(.914,1.,tag),surveyRoof*.53);
  roofColor*=variation;
  roofColor+=surveyRoof*localRoof*.34;
  roofColor+=vec3(.119,.138,.147)*rim;
  roofColor+=(max(0.,localMaps.y)*localMap)*(.24+.27*home)*(detail.g-.5);
  alpha*=1.-max(0.,localMaps.y)*smoothstep(.235,.78,detail.r)*.81;
  float canvas=facade.x-facade.y;
  float pane=fixture(canvas*.318,.469+.287*floors)*fixture(facade.z*.315,.485+.194*floors);
  vec2 stack=vec2(canvas*.098+tag*17.,facade.z*.132+index*11.);
  vec2 w=fwidth(stack);
  vec3 face=mix(siding,vec3(.126,.18,.245),pane*.88);
  vec3 color=mix(face,roofColor,roof)*(.456+.763*lit)*(.83+.299*tag);
  float suite=.5;
  float sky=.5+.5*reflect(d,normal).y;
  // Apartment towers and office blocks facing the Hudson share the
  // industrial layer. Resolve stacks of rooms above the service roofs.
  if(floors>.001){
    vec2 noise=sin(stack*3.+vec2(4.31,18.05));
    suite+=.39*noise.x*noise.y*(1.-smoothstep(.19,1.14,max(w.x,w.y)));
    suite+=.13*noise.y*(1.-smoothstep(.21,.93,w.y));
    vec3 mirror=mix(vec3(.107,.142,.197),vec3(.363,.489,.607),.23+.46*tag+.34*sky);
    mirror*=.79+.41*pane+.31*lit+.141*suite;
    color=mix(color,mirror,floors*(1.-roof));
  }
  color*=mix(vec3(1.),vec3(1.46,.78,.62),solar.z)*(.58+.42*daylight);
  color*=1.-.47*shadow;
  // A sunlit metal roof can be several times brighter than its wall.
  // Keep the seams readable and filter the rim over the pixel footprint.
  vec3 shoulder=max(color-.605,vec3(0.));
  color-=shoulder*shoulder/(shoulder+.31);
  color=mix(color,groundHaze(),fog);
  // Partially occupied floors and unlit roofs. Integrating a pane across
  // its projected footprint keeps the windows steady during a steep roll.
  float rooms=smoothstep(.287,.981,tag)*(.33+.89*index);
  vec3 bulb=mix(vec3(1.,.51,.196),vec3(.649,.811,1.),smoothstep(.73,.981,index));
  vec3 lamps=bulb*(.069+pane*1.31)*rooms*(1.-roof);
  vec3 dim=mix(vec3(.074,.077,.089),vec3(.105,.119,.157),tag);
  float halo=textureLod(approach,fine,2.1).g;
  vec3 tint=mix(vec3(1.,.559,.285),vec3(.699,.815,1.),smoothstep(.29,.674,detail.r));
  float street=clamp(-localMaps.y,0.,1.)*localMap;
  float light=detail.g*.525+halo*.626;
  float work=(.16+.84*tag)*(.68*skylight+plant*.5)*(.08+.27*index);
  dim+=roof*(.053*variation+.012*rim+vec3(.78,.89,1.)*work)*(1.-home);
  dim+=roof*variation*(.005+.039*index);
  dim+=vec3(.069,.048,.024)*index*(1.-roof)+lamps;
  dim+=street*tint*light*(.74+.225*rim-.113*roof);
  if(floors>.001){
    vec3 air=vec3(.053,.081,.132)+vec3(.084,.052,.017)*sky;
    vec3 level=mix(vec3(.995,.563,.219),vec3(.629,.804,1.),smoothstep(.49,.879,tag));
    float glow=(.046+.69*pane)*(.36+.82*tag)*(.33+1.97*suite*suite);
    air+=level*glow*(.71+.45*abs(dot(normal,d)));
    dim=mix(dim,air,floors*(1.-roof));
    color+=level*glow*floors*(1.-roof)*(1.-daylight)*.55;
  }
  color+=lamps*(1.-daylight)*.44;
  dim+=fog*vec3(.118,.068,.036);
  gl_FragColor=vec4(mix(color,dim,night),alpha);
}
#endif
