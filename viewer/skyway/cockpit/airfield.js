import * as T from 'three'
import {apronArt} from './airfield-art.js'
import {turnaround,tractor,shuttle,carts} from './airfield-service.js'
import {airliner} from './airfield-jet.js'
import {scenery,tile,ray,shadow,train,shelter} from './airfield-mesh.js'

// A fictional Frankfurt stand for the parked flight deck, in the aircraft's
// Z-up frame. The view looks down -X. Keep the existing twilight sky, sun
// and film response. The scenery needs no extra probes or shadow renders.
const tau=2*Math.PI
const stacks=[[-33,-39],[-31,-39],[-62,-11],[-64,-11],[-58,-27],[-57,69]]
const bus=[-59,37]
const masts=[[-69,-37,11.9],[-80,-7.72,10.45],[-73,39,12.4],[-49,78,15.1],[-40,-79,14.4]]
const gates=[18.65,49,74,95]
// Shift the non-intersecting background into a shallower depth interval.
// The flight deck's 6 mm near clip would otherwise cause z-fighting on
// the gate details at ~100 m. Scale XYZ together to preserve perspective.
const depthScale='.31'
// Nose position, yaw and apparent size of the parked short-haul jets.
const aircraft=[[-20,-96,-.13,.77,0x21395e],[-94,-12,-1.03,.96,0x21395e],[-86,13.87,.29,.88,0x142954],[-84,70,.06,.91,0x934846]]
const end=`
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
`
const haze=`
  uniform sampler2D shade,grain;
  uniform vec4 lamps;
  uniform float nose;
  const vec2 ray=vec2(${ray[0]},${ray[1]});
  const vec3 sun=normalize(vec3(-ray,1.));
  const vec2 origin=vec2(${shadow.x}.,${shadow.y}.);
  const float span=${shadow.span}.;
  const float texel=1./${shadow.size}.;
  vec3 air(vec3 rgb,vec3 p){
    vec2 delta=p.xy-cameraPosition.xy;
    float d=length(delta);
    float glow=pow(max(0.,dot(delta/max(.1,d),normalize(sun.xy))),9.);
    float veil=smoothstep(0.,194.,d);
    return mix(rgb,vec3(.39,.425,.51)+glow*vec3(.77,.37,.135),.175*veil);
  }
  float light(vec3 p,float bias,float spread){
    vec2 st=(p.xy+origin+ray*p.z)/span;
    vec2 a=vec2(.78,.32)*spread*texel,b=vec2(-a.y,a.x);
    vec4 blockers=vec4(texture2D(shade,st+a).r,texture2D(shade,st-a).r,
                       texture2D(shade,st+b).r,texture2D(shade,st-b).r);
    return 1.-dot(vec4(.25),smoothstep(vec4(.0),vec4(.36),blockers*(255./12.)-p.z-bias));
  }
  // Angles relative to a dipped lamp. The narrow reflector overlaps
  // a soft skirt. Both spread laterally and fall off with distance.
  float lobe(float forward,vec2 lateral,vec2 spread,float focus){
    float d=max(.1,forward);
    vec2 a=lateral/(spread*d);
    float r=dot(a,a);
    float k=d/focus;
    return (exp2(-r)+.158*exp2(-.29*r))*(1.22/(.44+k*k))*smoothstep(4.,15.,d);
  }
  vec3 headlights(vec3 p){
    if(p.z>9.||p.x>6.||(!any(greaterThan(lamps,vec4(.0)))&&nose==0.))return vec3(0.);
    float d=22.-p.x;
    vec2 slope=vec2(8.7+.019*d,p.z-3.63+.055*d);
    float outer=lamps.x*lobe(d,vec2(p.y+slope.x,slope.y),vec2(.082,.029),62.)
               +lamps.y*lobe(d,vec2(p.y-slope.x,slope.y),vec2(.082,.029),62.);
    d=4.97-p.x;
    float taxi=lamps.z*lobe(d,vec2(p.y,p.z-1.42+.049*d),vec2(.205,.031),28.);
    float turn=lamps.w*lobe(d,vec2(abs(p.y)-.45-.51*d,p.z-1.76+.056*d),vec2(.19,.035),31.);
    float centre=nose*lobe(d,vec2(p.y,p.z-2.05+.042*d),vec2(.104,.022),49.);
    return vec3(.79,.66,.46)*outer+vec3(.68,.48,.29)*(taxi+.84*turn)+vec3(.58,.58,.52)*centre;
  }
`

function paint(uniforms){
  return new T.ShaderMaterial({
    uniforms,side:T.DoubleSide,
    vertexShader:`
      attribute vec4 finish;
      varying vec4 coat;
      varying vec3 site,n;
      varying vec2 art;
      void main(){
        vec4 p=modelMatrix*vec4(position,1.);
        site=p.xyz;
        coat=finish;
        n=normal;
        art=uv;
        gl_Position=projectionMatrix*vec4((viewMatrix*p).xyz*${depthScale},1.);
      }`,
    fragmentShader:haze+`
      uniform sampler2D signs;
      varying vec4 coat;
      varying vec3 site,n;
      varying vec2 art;
      void main(){
        vec4 detail=art.x<0.?vec4(1.):texture2D(signs,art);
        vec3 base=coat.rgb*detail.rgb;
        vec3 v=normalize(cameraPosition-site);
        vec3 normal=normalize(n);
        if(dot(normal,v)<0.)normal=-normal;
        float diffuse=max(0.,dot(normal,sun));
        float glare=pow(1.-clamp(dot(normal,v),.0,1.),3.);
        vec3 reflection=reflect(-v,normal);
        float sky=smoothstep(-.18,.083,reflection.z);
        vec3 colour;
        if(coat.a<0.){
          if(detail.a<.43)discard;
          colour=base*vec3(.76,.83,.98)/mix(.56,1.,detail.a);
        }else if(coat.a>1.){
          colour=base;
        }else{
          float wrap=smoothstep(-.73,.79,normal.z);
          vec3 ambient=mix(vec3(.085,.105,.139),vec3(.583,.735,.98),wrap);
          float wear=texture2D(grain,(site.xy+site.z*vec2(.71,.61))/8.3).r;
          base*=.917+wear*.15;
          float open=smoothstep(-.37,2.1,site.z);
          float sunlit=light(site,.18,.72);
          vec3 key=vec3(2.16,1.15,.505)*sunlit;
          colour=base*(ambient*(.39+.61*open)+key*diffuse);
          colour+=base*headlights(site)*max(0.,dot(normal,v))*1.36;
          float highlight=pow(max(0.,dot(reflection,sun)),81.);
          vec3 mirror=mix(vec3(.065,.072,.088),vec3(.39,.54,.79),sky);
          colour+=coat.a*(mirror*(.046+.73*glare)+key*(.105+1.27*glare)*highlight);
        }
        gl_FragColor=vec4(air(colour,site),1.);
      `+end+`}`
  })
}

// Distances and line widths are in metres. Integrate thin stripes over
// their pixel footprint to keep the paint stable at grazing angles.
function concrete(uniforms){
  const ground=new T.Mesh(new T.PlaneGeometry(372,372),new T.ShaderMaterial({
    uniforms,
    vertexShader:`
      varying vec3 site;
      void main(){
        site=position;
        gl_Position=projectionMatrix*vec4((modelViewMatrix*vec4(position,1.)).xyz*${depthScale},1.);
      }`,
    fragmentShader:haze+`
      uniform float warning,traffic,nav;
      uniform sampler2D convoy;
      // Interpolate coverage after the depth comparison. A metre-tall
      // occluder and the edge of a tyre then get the same soft outline.
      float coverage(sampler2D depth,vec2 uv,float size){
        vec2 uvPx=uv*size-.5;
        vec2 corner=(floor(uvPx)+.5)/size;
        vec2 dx=vec2(1./size,0.);
        vec4 z=vec4(texture2D(depth,corner).r,texture2D(depth,corner+dx).r,
                    texture2D(depth,corner+dx.yx).r,texture2D(depth,corner+dx.xx).r);
        vec4 occlusion=smoothstep(vec4(.0),vec4(.0145),z);
        vec2 w=fract(uvPx);
        return mix(mix(occlusion.x,occlusion.y,w.x),mix(occlusion.z,occlusion.w,w.x),w.y);
      }
      varying vec3 site;
      float line(float d,float w){
        float px=max(.0001,fwidth(d));
        return clamp((d+w)/px+.5,0.,1.)-clamp((d-w)/px+.5,0.,1.);
      }
      float dashed(float d,float pitch,float halfWidth){
        float edge=abs(fract(d/pitch)-.5)*pitch;
        float px=max(.001,fwidth(d));
        float shape=1.-smoothstep(halfWidth-px*.5,halfWidth+px*.5,edge);
        return mix(shape,2.*halfWidth/pitch,smoothstep(.22,.62,px/pitch));
      }
      float tire(float d,float weight){
        return weight*(1.-smoothstep(.0,.54,abs(d)));
      }
      void main(){
        vec2 p=site.xy;
        float x=p.x,y=p.y;
        vec2 q=(p+vec2(.57,2.1))/6.125;
        float lot=textureLod(grain,(floor(q)+.5)/128.,0.).r;
        vec2 seam=(fract(q+.5)-.5)*6.125;
        vec2 footprint=max(fwidth(p),vec2(.0001));
        vec2 gap=clamp((seam+.013)/footprint+.5,0.,1.)-clamp((seam-.013)/footprint+.5,0.,1.);
        float dirt=texture2D(grain,p/87.).r-.5;
        float sand=texture2D(grain,p/14.).r-.5;
        float weather=texture2D(grain,p/354.).r-.5;
        float aggregate=texture2D(grain,p/4.).r-.5;
        float concrete=.88+.26*lot+.26*dirt+.23*sand+.37*weather+.22*aggregate-.67*max(gap.x,gap.y);
        float lane=x+46.;
        float road=1.-smoothstep(3.96,4.1,abs(lane));
        vec3 c=mix(vec3(.193,.187,.178)*concrete,vec3(.055,.058,.068)*(.95+.22*dirt+.3*sand),road);
        float paint=.72+.27*sand+.37*dirt+.36*aggregate;
        vec3 white=vec3(.71,.718,.68)*paint;
        float border=line(abs(lane)-3.98,.09);
        border+=line(lane,.075)*dashed(y,4.2,1.21);
        border+=line(x+22.1,.07)*dashed(y,2.2,.69);
        border+=line(abs(lane)-4.5,.065)*dashed(y,1.7,.35);
        // Zebra crossings, red equipment limits and stand hatching.
        border+=line(lane,3.8)*line(abs(y)-28.,1.61)*dashed(x,.97,.22);
        border+=line(abs(y)-14.,.067)*line(x+60.,4.75);
        c=mix(c,white,min(border,1.));
        float hatch=line(x+28.,2.2)*dashed(x+y,1.61,.097);
        float red=max(hatch,max(line(abs(y)-39.,.105),line(abs(x+28.)-2.21,.10)));
        c=mix(c,vec3(.34,.056,.03)*paint,red);
        float lead=length(vec2(min(x+55.,0.),min(y-17.,0.)))-17.;
        if(y>17.)lead=x+72.;
        float apron=abs(abs(y)-76.)-12.;
        float center=max(line(lead,.185),line(apron,.16)*line(x+2.,39.));
        c=mix(c,vec3(.028,.03,.042),center);
        float gold=max(line(lead,.103),line(apron,.084)*line(x+2.,39.));
        gold+=line(abs(lead)-2.4,.082)*dashed(x+y,3.1,.26);
        gold+=line(x+72.,.83)*line(y-42.,.1);
        c=mix(c,vec3(.9,.48,.032)*paint,min(gold,1.));
        float verge=smoothstep(110.,110.7,abs(y));
        c=mix(c,vec3(.063,.076,.044)*(.92+.25*sand+.71*dirt),verge);
        // Broad tyre arcs, soot around stand stops, drainage runs and
        // repair patches break up the tarmac without subpixel geometry.
        float run=line(abs(lane)-4.96,.14)*line(y,53.);
        c=mix(c,vec3(.026,.031,.039)*(.8+.24*dashed(y,.26,.055)),run);
        float tread=abs(abs(lane)-1.78);
        float marks=tire(lead,.21)+tire(abs(lead)-3.55,.29)+tire(abs(lead)-3.96,.21);
        marks+=tire(tread-.71,.24)+tire(tread-.96,.17);
        float skid=length((p+vec2(67.,-21.))*vec2(.54,1.));
        float inlet=tire(abs(skid-3.4)-.46,.21);
        float grime=1.-smoothstep(.1,6.1,skid+weather*1.41);
        float streaks=texture2D(grain,p/vec2(61.,8.)).r;
        c*=1.-(marks+inlet)*(.72+.37*dirt+.28*weather+.22*sand+.19*streaks);
        c*=1.-grime*(.37+.25*dirt+.27*streaks);
        // Plane-shaped shadows and diffuse contact at wheels and posts.
        vec2 st=(p+origin)/span;
        vec2 a=vec2(.74,1.91)*texel,b=vec2(-a.y,a.x);
        float contact=texture2D(shade,st).g*.29;
        contact+=.153*(texture2D(shade,st+a).g+texture2D(shade,st-a).g+
                       texture2D(shade,st+b).g+texture2D(shade,st-b).g);
        float sunlit=1.-coverage(shade,st,1./texel);
        vec2 convoyUV=(vec2(x,y-traffic)+vec2(${train.x}.,${train.y}.))/${train.span}.;
        if(all(lessThan(abs(convoyUV-.5),vec2(.5)))){
          contact=max(contact,.91*texture2D(convoy,convoyUV).g);
          sunlit*=1.-coverage(convoy,convoyUV,${train.size}.);
        }
        vec3 v=normalize(site-cameraPosition);
        float solar=pow(max(0.,dot(v.xy,normalize(sun.xy))),17.);
        vec3 reflection=vec3(.86,.43,.18)*(.37+.39*dirt+.21*sand+.37*weather+.087*streaks)*solar;
        c*=max(.052,1.-1.19*contact);
        c*=vec3(.44,.55,.749)+sunlit*vec3(.73,.41,.19);
        c+=sunlit*reflection+vec3(.049,.054,.072)*smoothstep(16.,169.,length(p))*(1.-contact);
        c+=headlights(site)*(.114+2.1*c)*(1.-contact);
        c+=warning*vec3(.11,.005,.002)*(1.-smoothstep(0.,64.,length(p)));
        float side=length(vec2((x-28.)*.56,abs(y)-45.));
        c+=nav*(y<0.?vec3(.032,.0,.0):vec3(.0,.022,.006))*(1.-smoothstep(0.,23.,side));
        gl_FragColor=vec4(air(c,site),1.);
    `+end+`}`
  }))
  ground.name='Apron · concrete, lead-in and service road'
  return ground
}

// The last ring is far enough from the terminal to retain parallax.
function skyline(m,random,glow){
  const {quad,box}=m
  const n=96
  for(let i=0;i<n;i++){
    const pt=(j,z)=>[-178*Math.cos(j*tau/n),178*Math.sin(j*tau/n),z]
    const tx=j=>4+j*2040/32
    quad(pt(i,-1),pt(i+1,-1),pt(i+1,19),pt(i,19),0xffffff,.82,1,
      tile(tx(i%32),856,tx(i%32+1),1018),-1)
  }
  for(let i=0;i<20;i++){
    const y=3.63*i-115,x=-100-random()*11
    const h=3+random()*5+(i===5||i===12||i===14?random()*9:0)
    const w=2.1+random()*1.34
    box(x,y,0,4.35,w,h,i%2?0x778497:0x9ca5b0)
    for(let z=3;z<h-.18;z+=.74){
      const a=x+2.32,b=y-w*.45,c=y+w*.45
      const glass=tile(1409,683,1778,763)
      quad([a,b,z],[a,c,z],[a,c,z+.39],[a,b,z+.39],0xc7d7e5,1.3,1,glass)
      const u=y+w*.56
      quad([x-2,u,z],[a,u,z],[a,u,z+.39],[x-2,u,z+.39],0xceedee,1.37,1,glass)
    }
    box(x+.25,y+.11,h,1.91,w*.6,i%4===0?1.12:.45,0x768094)
    if(i===5||i===14){
      box(x,y,h,.09,.09,2.1,0x646570)
      glow(x,y,h+2.15,.84,0xeb311b,1)
    }
  }
  // Security fence below the low sun and the maintenance aprons behind it.
  box(-84,-95,0,.33,91,1.22,0x646e75)
  for(const z of [1.32,2.51])box(-84,-95,z,.093,91,.066,0x394550)
  for(let i=0;i<27;i++)box(-83.75,-50-i*3.4,0,.12,.15,2.71,0x535f68)
  for(const [x,y,w,z] of [[-126,-67,22,6],[-128,-48,14,5],[-136,-19,20,6],[-138,2,21,5.2],[-135,34,41,7]]){
    box(x,y,0,10,w,z,0xa4a8ae)
    box(x+5.06,y,0,.2,w*.82,z*.84,0x607181)
    box(x+4,y,z,5,w+.94,.41,0x535c67)
    box(x+6.01,y,z-.18,.28,w,.12,0xcacbc5)
    for(let i=-1;i<2;i++){
      const a=x+5.34,b=y+i*w*.26
      box(x+1.6,y+i*w*.33,z,.91,1.55,.59,0x9099a4)
      quad([a,b-w*.123,.02],[a,b+w*.123,.02],[a,b+w*.123,z*.8],[a,b-w*.123,z*.8],
        0xffffff,1.21,.68,tile(61,576,142,658),1.2)
      box(x+5.52,b,z*.862,1.04,1.06,.091,0x39465a)
      glow(x+5.63,b,z*.808,.64,0xf5c384)
    }
    for(let i=-3;i<4;i++)box(x+5.54,y+i*w*.14,0,.15,.13,z*.77,0x86909b)
  }
}

function tower(m,glow){
  const {drum,box,rod,quad}=m
  const x=-127,y=-8
  box(x,y,0,3.8,4.9,3.07,0x8491a2)
  drum(x,y,0,.99,11.8,.82,0xd1c9bd)
  box(x+.88,y,2,.19,.61,10.6,0x47546a)
  for(const [z,r,h,R,c] of [
    [11.36,.93,.92,1.89,0x57616f],[12.28,1.89,.31,1.97,0xe6e1d6],
    [12.59,1.95,.58,1.95,0x494e5b],[13.17,2.23,.17,2.23,0xe6ddce],
    [14.71,2.53,.28,2.53,0xdbd6c6],[15,1.3,.44,1.02,0xa3a9ad],[15.44,.68,.31,.52,0xcacacc]
  ])drum(x,y,z,r,h,R,c,16)
  const pt=(i,r,z)=>[x+r*Math.cos(i*tau/16),y+r*Math.sin(i*tau/16),z]
  for(let j=0;j<16;j++){
    const a=pt(j,1.66,13.34),b=pt(j,2.35,14.71)
    quad(a,pt(j+1,1.66,13.34),pt(j+1,2.35,14.71),b,0xd1e8f3,1,.71,tile(1402,683,1445,779),.91)
    rod(a,b,.071,0x213341)
    rod(pt(j,2.23,13.75),pt(j+1,2.23,13.75),.035,0x444f57)
    rod(pt(j,2.23,13.34),pt(j,2.23,13.75),.037,0x444f57)
  }
  for(let i=0;i<11;i++){
    const a=tau*i/11
    box(x+Math.cos(a),y+Math.sin(a),15,.062,.062,i===0?2.16:.51+i%3*.45,0x454954)
  }
  glow(x+1,y,17.2,.9,0xff4630,1)
  glow(x+1.78,y-.83,12.77,1.15,0xffc48d)
}

function pier(m,glow,random){
  const {box,quad,rod}=m
  const x=-98,y0=11,span=89
  box(x-8.8,y0+span/2,0,16.9,span,11.2,0x89949e)
  const walls=[x,y0,0],far=y0+span
  quad(walls,[x,far,0],[x,far,10.43],[x,y0,10.43],0xffffff,1.12,.73,tile(4,356,2044,665),1.2)
  const west=y0-.17
  quad([x-17.24,west,.11],[x,west,.11],[x,west,10.76],[x-17.24,west,10.76],
    0xffe6cf,1.1,.84,tile(436,354,837,658),1.2)
  box(x+.26,y0+span/2,3.44,2.5,span+.18,.53,0x838991)
  for(let j=0;j<68;j+=8){
    const y=y0+j*1.3
    box(x+1.8,y,.05,.27,.25,10.4,0xbeb9b0)
    box(x+.66,y,10.43,6.58,.29,.45,0x64696d)
    rod([x+1.84,y,7.61],[x+3.46,y,10.09],.231,0x909fa3)
    rod([x+1.84,y,7.61],[x+1.84,y+1.66,10.09],.212,0x9da7a9)
    box(x+2.05,y,.02,.28,.293,.48,0x3c4754)
    glow(x+1.93,y,9.78,.74,0xffd5a5)
  }
  for(const h of [6.9,9.92])box(x+.19,y0+span/2,h,.21,span,.21,0x687687)
  for(const h of [4.85,8.34])box(x+.21,y0+span/2,h,.12,span,.095,0x333d4b)
  box(x-.48,y0+span/2,10.13,7.88,span+1.8,.45,0x4c5563)
  box(x-.35,y0+span/2,10.61,8.11,span+2.2,.69,0xbfc6cf)
  box(x+3.79,y0+span/2,10.87,.14,span+2.2,.12,0x4f5665)
  for(let i=0;i<23;i++){
    const y=y0+.7+4*i
    box(x-.5,y,11.32,8,.27,.11,0x6c707a)
    if(i%3===0){
      const h=random()*.48+.51
      box(x-2,y,11.29,1.21,3.5,h,0xadada7)
      box(x-1.23,y,11.53,.23,3.14,h-.28,0x7d8485)
      for(let j=0;j<3;j++)m.drum(x-2,y-1.2+j*1.2,11.29+h,.449,.14,.49,0x5d6570,8)
    }
  }
  // Passenger bridges with telescoping sleeves, glass, ribbed bellows
  // and a lift column. The apron signs and warm departure boards stay lit.
  for(const [gate,y] of gates.entries()){
    const h=3.17
    box(x+8,y,h,15,2.57,2.52,0xaab4bb)
    for(const s of [-1,1]){
      const flank=y+1.392*s
      quad([x+.43,flank,h+.75],[x+15,flank,h+.75],[x+15,flank,h+2.13],[x+.43,flank,h+2.13],
        0xe7f4ff,1.48,.65,tile(1401,684,2035,787),.85)
      box(x+8,flank,h+.64,15,.063,.078,0x576576)
      rod([x+13.8,y+s*.63,.49],[x+13.8,y+s*.63,h],.222,0x566774)
    }
    for(let j=0;j<3;j++)box(x+5+3*j,y,h-.051,.072,2.93,2.842,0x6a7582)
    box(x+8,y,h+2.51,16,2.83,.24,0xd1cfca)
    box(x+14.1,y,0,.7,1.12,h,0x485564)
    box(x+14.1,y,0,1.48,2.37,.61,0x303743)
    box(x+16,y,h-.21,3.81,3.4,3.03,0xb5b7b5)
    const canopy=x+18.041
    quad([canopy,y-1.52,h+.67],[canopy,y+1.52,h+.67],[canopy,y+1.52,h+2.27],[canopy,y-1.52,h+2.27],
      0xcddeee,1.29,.74,tile(1404,679,1563,772),.85)
    box(x+16.3,y-1.82,h-.24,2.79,.32,3.11,0x2d3740)
    for(let i=0;i<7;i++)box(x+15.2+i*.39,y-2.02,h-.23,.139,.11,3.02,0x475361)
    box(x+16,y,h+2.84,4.06,3.63,.092,0xc7c8c0)
    box(x+16,y,h+2.982,1.12,1.33,.36,0x607583)
    box(x+17.9,y+1.51,h,1.05,.78,.141,0x676f77)
    box(x+18.21,y+1.192,h+.22,.093,.52,.17,0xe88e29)
    glow(x+18.31,y+1.19,h+.3,.66,0xfea150)
    box(x+1,y+2,7.7,.28,2.03,1.33,0x1e2d4d)
    const a=x+1.26
    quad([a,y+1.05,7.77],[a,y+2.95,7.77],[a,y+2.95,8.94],[a,y+1.05,8.94],
      0xffffff,2.03,1,tile(907+gate*122,696,1021+gate*122,784),1.3)
  }
}

function pole(m,glow,x,y,h){
  m.drum(x,y,0,.16,h,.079,0x596573,8)
  m.drum(x,y,0,.49,.5,.456,0x72787f,8)
  m.box(x+.15,y,.64,.34,.491,.72,0x77828d)
  m.box(x,y,h-.44,.32,2.59,.48,0x404551)
  for(const a of [-.98,-.31,.31,.98]){
    m.box(x+.222,y+a,h-.38,.086,.525,.33,0xe8c790,4.2)
    glow(x+.34,y+a,h-.23,.73,0xffcb85)
  }
  for(const s of [-1,1])m.rod([x,y,h-1.33],[x,y+s*1.17,h-.19],.06,0x445265)
  glow(x,y,h+.12,.51,0xed492d,1)
}

// The side windows look past the tanker to the fuel farm. Keep its
// ladders and walkways readable even when the cockpit is zoomed in.
function perimeter(m,glow){
  const {box,drum,rod,quad}=m
  for(const s of [-1,1]){
    for(let i=0;i<18;i++){
      if(i===1)continue // keep the service lane open
      const x=-53+i*6,y=s*109
      box(x,y,0,.32,.32,.31,0x353942)
      glow(x,y,.37,.77,0x468fff)
    }
    const x=s*13,y=s*121,farm=s<0?-56:-23
    box(x,y,0,8.52,4.07,2.77,0xd1c2b9)
    box(x,y,2.79,8.81,4.19,.25,0x6a7280)
    for(let i=0;i<6;i++)box(x+(i-2.5)*1.42,y,i%2*1.39,1.42,4.42,1.385,0x8c342e)
    for(let i=0;i<5;i++)drum(x+3,y,3+i*1.83,.24,1.84,.22,i%2?0xc1bab1:0x822f2b,6)
    glow(x+3,y,12.35,.83,0xff4630,1)
    // Cargo sheds and a perimeter road behind the service compound.
    for(const i of [-65,-34,3,33]){
      const z=4.8+1.93*Math.sin(i),w=26
      const u=s*136
      box(i,u,0,w,10,z,0x838991)
      box(i,u,z,w+1,11,.3,0x555f6a)
      box(i-5,u,z+.3,3.8,2.9,.55,0x767a81)
      const v=u-s*5.26
      quad([i-w*.46,v,.1],[i+w*.46,v,.1],[i+w*.46,v,z-.31],[i-w*.46,v,z-.31],
        0xe7eeff,1.31,.61,tile(839,560,1246,665),1.2)
      for(let j=-1;j<2;j++)glow(i+8.29*j,v-.13*s,z-.59,.66,0xe6b479)
    }
    for(const i of [-71,-51,-18,6,29]){
      box(i,s*112,0,.131,.131,6.17,0x374559)
      box(i,s*112,6.09,1.31,.31,.23,0x5d6570)
      glow(i,s*111.75,6.08,.91,0xf6b76d)
    }
    for(let i=-1;i<=1;i++){
      const a=farm+i*6.37,h=[4.62,6.23,5.51][i+1],r=i===0?2.91:2.57
      drum(a,y,0,r+.18,.44,r+.18,0x555d67)
      drum(a,y,.44,r,h-.44,r,0x9ca5ab,20)
      drum(a,y,h,r+.08,.27,.11,0xc0c6c6,20)
      drum(a,y,h+.27,.35,.29,.28,0x6e7681,8)
      for(const z of [.61,h*.44,h-.28])drum(a,y,z,r+.045,.082,r+.045,0x666d6b,20)
      for(let j=0;j<12;j++){
        const edge=(q,z)=>[a+Math.cos(q*tau/12)*r*.96,y+Math.sin(q*tau/12)*r*.96,z]
        rod(edge(j,h),edge(j,h+.73),.061,0x535e66)
        rod(edge(j,h+.73),edge(j+1,h+.73),.081,0x535e66)
      }
      const u=y-s*(r+.18)
      for(const d of [-1,1])box(a+d*.27,u,.35,.09,.09,h+.45,0x484e51)
      for(let j=.49;j<h+.77;j+=.371)box(a,u,j,.53,.071,.085,0x5d6665)
      box(a,y-s*(r+.31),.69,.184,.731,h*.59,0x616d77)
      glow(a,y,h+.66,.52,0xc8341c,1)
    }
    for(const z of [.63,1.21])box(farm,y-3.85*s,z,20.86,.19,.16,0x57616a)
    for(let i=-4;i<=4;i++)box(farm+i*2.52,y-3.91*s,0,.068,.25,1.51,0x666c74)
    for(const a of [-79,-68,-56,-36,-13,1]){
      const b=s*98
      box(a,b,0,.16,.17,.99,0x394147)
      box(a,b,.41,2.23,.27,.811,0x272a29)
      const face=b-s*.265,k=a%2?0:1
      quad([a-1.092*s,face,.466],[a+1.092*s,face,.466],[a+1.092*s,face,1.204],[a-1.092*s,face,1.204],
        0xffffff,1.21,.86,tile(337+91*k,816,424+91*k,846),1.3)
    }
  }
}

// A lens halo has a finite size in the image even if the lamp is far
// smaller than a pixel. Extinguish it behind structures and cockpit trim.
function lights(){
  const p=[],t=[],c=[],i=[],idx=[]
  function glow(x,y,z,r,hex,pulse=0){
    const rgb=new T.Color(hex),base=p.length/3
    for(const [u,v] of [[-1,-1],[1,-1],[1,1],[-1,1]]){
      p.push(x,y,z);t.push(u*r,v*r);c.push(...rgb.toArray());i.push(pulse)
    }
    idx.push(base,base+1,base+2,base,base+2,base+3)
  }
  function finish(uniforms){
    const g=new T.BufferGeometry()
    g.setIndex(idx)
    for(const [id,arr,count] of [['position',p,3],['offset',t,2],['pulse',i,1],['color',c,3]])
      g.setAttribute(id,new T.Float32BufferAttribute(arr,count))
    const material=new T.ShaderMaterial({
      uniforms,vertexColors:true,transparent:true,blending:T.CustomBlending,depthWrite:false,
      blendSrc:T.OneFactor,blendDst:T.OneFactor,
      blendSrcAlpha:T.ZeroFactor,blendDstAlpha:T.OneFactor,
      vertexShader:`
        uniform float traffic,seconds;
        attribute vec2 offset;
        attribute float pulse;
        varying vec3 tint;
        varying vec2 uv0;
        void main(){
          vec3 point=position;
          float d=1.;
          if(pulse==1.)d=.05+.95*pow(max(0.,cos(seconds*5.)),8.);
          if(pulse==2.){
            point.y+=traffic;
            d=.06+.94*pow(max(0.,cos(seconds*11.)),4.);
          }
          vec4 mv=modelViewMatrix*vec4(point,1.);
          mv.xy+=offset;
          tint=color*d;
          uv0=sign(offset);
          gl_Position=projectionMatrix*vec4(mv.xyz*${depthScale},1.);
        }`,
      fragmentShader:`
        varying vec3 tint;
        varying vec2 uv0;
        void main(){
          float r=dot(uv0,uv0);
          gl_FragColor=vec4(tint*(2.1*exp(-r*36.)+.25*exp(-r*5.)),1.);
        }`
    })
    const lamps=new T.Mesh(g,material)
    lamps.renderOrder=-2
    lamps.name='Ramp fixtures'
    return lamps
  }
  return {glow,finish}
}

export function airfield(reduced){
  const group=new T.Group()
  group.name='Frankfurt · stand'
  let seed=381
  const random=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)
  const uniforms={lamps:{value:new T.Vector4()},nose:{value:0},warning:{value:0},seconds:{value:0},traffic:{value:0},nav:{value:0}}
  const values=new Uint8Array(128*128)
  for(let i=0;i<values.length;i++)values[i]=random()*256
  const grain=new T.DataTexture(values,128,128,T.RedFormat)
  grain.generateMipmaps=true
  grain.wrapS=grain.wrapT=T.RepeatWrapping
  grain.magFilter=T.LinearFilter
  grain.minFilter=T.LinearMipmapLinearFilter
  grain.needsUpdate=true
  uniforms.grain={value:grain}
  uniforms.signs={value:apronArt(random)}
  const material=paint(uniforms)
  const staticField=scenery(material,25600),motor=scenery(material,1100)
  const {glow,finish}=lights()
  skyline(staticField,random,glow)
  tower(staticField,glow)
  pier(staticField,glow,random)
  perimeter(staticField,glow)
  for(const xy of masts)pole(staticField,glow,...xy)
  for(const [x,y] of stacks)carts(staticField,x,y)
  shuttle(staticField,...bus)
  for(const pose of aircraft)airliner(staticField,...pose)
  turnaround(staticField,glow)
  tractor(motor,-44.58,0)
  glow(-44.58,.12,2.5,1.08,0xff8b10,2)
  const tug=motor.mesh('Baggage tug')
  const buildings=staticField.mesh('Terminal, tower and wooded ridge')
  uniforms.shade={value:shelter(buildings)}
  uniforms.convoy={value:shelter(tug,train)}
  group.add(concrete(uniforms),buildings,tug,finish(uniforms))
  function update(s){
    const t=reduced?1.42:s.time
    uniforms.seconds.value=t
    // Both ends of the route are behind the tree line.
    uniforms.traffic.value=tug.position.y=(t*4.3+156)%340-170
    uniforms.lamps.value.set(+s.landing,+s.landingR,+s.taxi,+s.turn).multiplyScalar(+s.power)
    uniforms.nose.value=+!!(s.power&&s.nose)
    uniforms.nav.value=+!!(s.power&&s.nav)
    uniforms.warning.value=s.power&&s.beacon?Math.pow(Math.max(0,Math.cos(t*5.3)),12):0
  }
  function dispose(){
    group.removeFromParent()
    grain.dispose()
    uniforms.signs.value.dispose()
    uniforms.shade.value.dispose()
    uniforms.convoy.value.dispose()
    for(const m of new Set(group.children.map(o=>o.material)))m.dispose()
    for(const child of group.children)child.geometry.dispose()
    group.clear()
  }
  return {group,update,dispose}
}
