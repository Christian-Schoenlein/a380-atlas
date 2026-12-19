uniform vec3 structures;
// Average the lit floors into a continuous facade at flying height.
// Large windows and floor slabs resolve only when the camera zooms in.
float occupied(vec2 p){
  vec3 q=fract(p.xyx*vec3(.1031,.1030,.0973));
  q+=dot(q,q.yzx+33.33);
  return fract((q.x+q.y)*q.z);
}
// A stable average over larger stacks of floors as we recede. Use
// smooth interpolation between neighbours to avoid sparkling on orbit.
float tenancy(vec2 p){
  vec2 i=floor(p);
  vec2 t=smoothstep(.22,.78,fract(p));
  return mix(mix(occupied(i),occupied(i+vec2(1.,0.)),t.x),
    mix(occupied(i+vec2(0.,1.)),occupied(i+vec2(1.)),t.x),t.y);
}
float stripLight(float coord,float fill){
  float w=fwidth(coord);
  float aa=clamp(.65*w,.018,.4);
  float band=1.-smoothstep(.5*fill-aa,.5*fill+aa,abs(fract(coord)-.5));
  return mix(band,fill,smoothstep(.35,1.24,w));
}

// Trace the reflected sightline across neighbouring blocks. Each step
// widens the cone as reflections spread across a bank of office glass.
float opposite(vec3 reflected,float height,float pixel){
  vec2 slope=mat2(chart.z,chart.w,-chart.w,chart.z)*reflected.xy;
  float clear=1.,contact=0.;
  float run=18.;
  for(int j=0;j<7;j++){
    float z=height+run*reflected.z;
    float level=roofAt(parcelXY+.001*run*slope,clamp(.0043*run+.037*pixel,0.,2.8));
    float blur=7.+pixel*.9+.051*run;
    float hit=smoothstep(-blur,blur,level-z)*smoothstep(-2.,12.,z)*smoothstep(2.,21.,level);
    contact+=clear*hit/(1.+.0022*run);
    clear*=1.-hit;
    run=1.44*run+4.;
  }
  return contact;
}

// Filter service huts and roof plant in metres. From the aircraft the
// long and short edges of a unit can project to very different sizes.
float coverage(vec2 p,vec2 span,vec2 filterWidth){
  vec2 low=max(-span,p-.5*filterWidth);
  vec2 high=min(span,p+.5*filterWidth);
  vec2 w=clamp((high-low)/filterWidth,0.,1.);
  return w.x*w.y;
}

void main(){
  vec3 d=normalize(ray);
  float opacity=approachWeight(parcelXY,d)*climate.x*structures.x;
  opacity*=1.-cumulus(d).g;
  if(bank.z>.001)opacity*=1.-texture2D(bankView,.5+.5*screen.xy/screen.z).a;
  opacity*=1.-.81*skies.y;
  float fog=groundFog(length(ray));
  float tag=floor(signature.x+.5);
  float tint=fract(tag*.618034);
  float hue=fract(tag*.325479);
  float trim=signature.y;
  float crown=smoothstep(.77,1.,signature.z)*step(.5,trim);
  float tip=step(1.5,trim);
  vec3 normal=face;
  if(station.y>.5)normal=normalize(cross(dFdx(ray),dFdy(ray)));
  float roof=step(.93,normal.z);
  float h=glazing.z;
  float high=smoothstep(52.,190.,signature.w);
  float shaft=smoothstep(0.,138.,h);
  float slab=fract(tag*.12347);
  float masonry=(1.-high*.8)*smoothstep(.31,.67,slab);

  // Local coordinates on the two pairs of vertical faces.
  vec2 sides=bounds-abs(glazing.xy);
  float edge=max(sides.x,sides.y);
  float resolution=smoothstep(.87,6.8,footprint);
  float nearEdge=smoothstep(-.4*footprint,2.1+.44*footprint,edge);
  float inset=mix(nearEdge,clamp(1.-1.4/max(bounds.x,bounds.y),.5,.99),resolution);
  float x=station.x;
  vec2 panes=vec2(x/(2.81+1.32*slab),h/(3.08+.81*high));
  float rows=stripLight(panes.y,.765-.213*masonry);
  float columns=stripLight(panes.x,.82-.23*masonry);
  float windows=rows*columns*inset;
  float stripe=stripLight(panes.x*.318,.83);
  float sill=stripLight(panes.y*.131,.942);
  vec2 rooms=panes*vec2(.42,.94);
  float width=max(length(dFdx(rooms)),length(dFdy(rooms)));
  float suite=tenancy(rooms+tag);
  float storey=tenancy(vec2(rooms.y,tag));
  float office=mix(suite,.5,smoothstep(.69,1.86,width));
  float floorLight=mix(storey,.5,smoothstep(.57,1.41,fwidth(rooms.y)));
  vec2 penthouse=glazing.xy/bounds;
  float core=1.-smoothstep(.39,.58,max(abs(penthouse.x),abs(penthouse.y)*1.6));
  float lip=1.-smoothstep(.04,1.64,min(sides.x,sides.y));
  lip=mix(lip,.14,resolution);

  // Bluish reflected sky, warmer stone and the strips of light caught
  // on the stepped roofs. Leave some detail on the side in shadow.
  vec3 reflected=reflect(d,normal);
  float sparkle=pow(max(0.,dot(reflected,sun)),115.);
  float mirror=.5+.5*reflected.y;
  float daylight=smoothstep(-.046,.28,sun.z);
  float sunlit=max(0.,dot(normal,sun));
  float shade=shelter(parcelXY,h*.001)*smoothstep(.012,.148,sun.z);
  float underCloud=cumulus(normalize(d+vec3(sun.xy,.0)*.195)).g;
  float open=(1.-shade)*(1.-.87*underCloud);
  float warm=solar.z;
  float night=climate.z;
  float bright=1.-smoothstep(-.052,.096,sun.z);
  vec3 wall=mix(vec3(.29,.326,.34),vec3(.67,.57,.46),masonry)*(.82+.39*tint);
  vec3 glass=mix(vec3(.096,.182,.251),vec3(.257,.368,.449),tint)+mirror*.092;
  glass*=.65+.37*office+.24*floorLight;
  glass=mix(wall,glass,(.48+.92*windows)*(1.-masonry*.56));
  glass*=.53+.31*stripe+.16*sill;
  glass*=.79+.36*mirror+.11*floorLight;
  glass+=.132*high*shaft*vec3(.69,.828,1.)*pow(mirror,3.);
  glass+=.106*(1.-inset);
  vec3 top=vec3(.651,.659,.641)*(.53+.33*slab+.24*lip+.134*core);
  // Pale parapets around inset shafts, dark service bays and vents.
  // Fade them with projected size before individual fixtures crawl.
  float seams=stripLight(.092*glazing.x+slab,.92)*stripLight(.158*glazing.y+tint,.89);
  float roofDetail=0.;
  vec2 aa=max(vec2(.31),fwidth(glazing.xy));
  if(roof>.5){
    vec2 large=min(bounds*vec2(.293,.228),vec2(10.2,6.35));
    vec2 ladder=min(bounds*vec2(.162,.16),vec2(6.6,3.54));
    vec2 p=glazing.xy-bounds*vec2(.472-.88*hue,.274-.57*slab);
    vec2 offset=vec2(1.74*ladder.x,large.y+1.39*ladder.y);
    p.y*=slab<.5?-1.:1.;
    vec2 shadowStep=castRoof*vec2(1.,slab<.5?-1.:1.);
    float cabin=coverage(p,large,aa);
    float duct=coverage(vec2(abs(p.x)-offset.x,p.y-offset.y),ladder,aa);
    vec2 q=p-shadowStep*4.5;
    float occlusion=coverage(q,large+1.45,aa);
    q=p-shadowStep*1.65;
    occlusion+=coverage(vec2(abs(q.x)-offset.x,q.y-offset.y),ladder+.71,aa);
    float grille=coverage(vec2(abs(p.x)-offset.x,p.y-offset.y),.56*ladder,aa);
    float mask=1.-smoothstep(5.,14.,footprint);
    roofDetail=mask*(.46*cabin+.69*duct-.74*grille-.57*min(1.,occlusion)*(1.-max(cabin,duct)));
  }
  top*=max(.16,.716+.31*lip-.26*core+.193*seams+roofDetail);
  glass+=station.y*(.055+.16*mirror)*vec3(.633,.779,.986);
  glass*=.82+.24*mirror;
  // Warm masonry, deep bronze and cool mirrored curtain walls. Use the
  // same palette on every setback belonging to one building.
  float clearcoat=high*(.56+.44*tint)*(1.-masonry);
  float rust=smoothstep(.55,.95,hue)*masonry;
  glass*=mix(vec3(1.),vec3(1.156,.819,.713),rust);
  glass*=mix(vec3(1.),mix(vec3(.82,1.071,1.01),vec3(.88,.794,.713),smoothstep(.66,.78,hue)),.7*clearcoat);
  float enclosure=0.;
  if(night<1.&&daylight>.01){
    float block=roofAt(parcelXY,2.63);
    enclosure=smoothstep(-12.,72.,block-.53*h);
    if(footprint<29.&&clearcoat>.01&&roof<.5){
      float obscured=opposite(reflected,h,footprint);
      float fidelity=1.-smoothstep(11.,29.,footprint);
      float facing=1.-abs(dot(d,normal));
      vec3 silver=vec3(.475,.677,.837)*(.6+.51*mirror);
      vec3 facade=mix(silver,vec3(.096,.127,.162),obscured);
      glass=mix(glass,facade,clearcoat*fidelity*(.28+.32*facing)*(.45+.64*windows));
    }
  }
  top*=.692+.495*hue;
  float raked=footprint/max(.06,-d.z);
  float broad=smoothstep(.57,2.4,raked/max(2.,min(bounds.x,bounds.y)));
  glass=mix(glass,top,roof*(1.-.41*broad));
  glass*=.708+.292*open;
  glass+=open*(sunlit*vec3(.39,.331,.274)*(1.-.49*roof*broad)+sparkle*vec3(.95,.83,.62)*(.43+.61*windows));
  glass*=mix(vec3(1.),vec3(1.,.61,.62),warm)*(.52+.48*daylight);
  glass*=(.465+.528*shaft)*(1.-.27*enclosure);
  glass=mix(glass,groundHaze(),fog*(.486-.134*enclosure));

  // A floor or a group of rooms can be off. Filter their coverage before
  // reducing them to the few pixels of a distant Manhattan block.
  float lit=smoothstep(.31,.95,suite*.54+storey*.46);
  vec2 stack=panes*vec2(.187,.204);
  float floors=tenancy(stack+tag);
  float spread=max(.048*footprint,max(fwidth(stack.y),fwidth(stack.x)));
  float large=mix(floors,.5,smoothstep(.29,1.76,spread));
  lit=mix(lit,.37,smoothstep(.39,1.27,width));
  float brightness=(.124+1.38*lit)*(.696+.82*tint)*(.56+.42*high);
  float flavor=smoothstep(.407,.81,hue+.46*(large-.5)+.086*high);
  vec3 lamp=mix(vec3(1.,.604,.274),vec3(.667,.842,1.),flavor);
  lamp=mix(lamp,vec3(1.,.94,.797),.34*smoothstep(.51,.88,large));
  float power=.024+large*large*.784;
  brightness*=.407+(.98+1.01*high)*power*1.87;
  brightness*=.54+.53*inset+.13*floorLight;
  vec3 bulbs=lamp*brightness*(.24+.92*windows)*(.69+.32*stripe)*(1.-roof);
  float facing=.51+.49*clamp(abs(dot(d,normal)),0.,1.);
  bulbs*=facing*(.72+.29*floorLight+.18*resolution);
  bulbs+=mix(vec3(.247,.528,1.),vec3(1.,.857,.578),hue)*crown*(.29+.48*stripe);
  // The several lower setbacks and a steel mast are not office floors.
  bulbs=mix(bulbs,vec3(.247,.289,.363)*(.7+.6*rows),tip*.87);
  bulbs+=vec3(.94,.092,.032)*tip*smoothstep(.83,.96,signature.z);
  vec3 dark=vec3(.044,.075,.126)+vec3(.211,.108,.042)*(1.-shaft);
  dark*=.64+.26*mirror+.14*roof;
  dark+=roof*(.025*lip+.036*roofDetail);
  dark+=vec3(.029,.049,.091)*station.y*mirror;
  bulbs+=crown*crown*vec3(.902,.901,1.)*.197;
  // Soft ground spill fades from amber to blue up the tower.
  dark+=mix(vec3(.037,.013,.004),vec3(.01,.025,.059),high*shaft);
  float hot=max(0.,max(bulbs.r,max(bulbs.g,bulbs.b))-.57);
  bulbs*=(.57+hot/(1.+hot*2.01))/(.57+hot);
  vec3 nightCity=dark+bulbs*(1.18-fog*.764)+vec3(.116,.097,.097)*fog;
  // A distant office block spans several floors and side faces per
  // pixel. Mix some window light into the receding silhouette.
  float unresolved=smoothstep(.225,1.18,footprint/max(3.,min(bounds.x,bounds.y)));
  vec3 average=mix(vec3(.538,.361,.237),vec3(.511,.537,.583),flavor)*(.79+.32*high);
  nightCity=mix(nightCity,average,.5*unresolved);
  glass=mix(glass,mix(vec3(.34,.342,.36),groundHaze(),.64*fog),.33*unresolved*daylight);
  vec3 color=mix(glass+.59*bulbs*bright,nightCity,night);
  gl_FragColor=vec4(color,opacity*(1.-dusk));
}
