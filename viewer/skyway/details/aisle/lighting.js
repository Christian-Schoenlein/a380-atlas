// The survey supplies three-dimensional diffuse and contact lighting.
// Small moving reflections, pile and LCD glass still depend on the lens.
export const aisleLighting=`
    vec3 du=dFdx(world),dv=dFdy(world);
    float distanceToEye=length(cameraPosition-world);
    float nearDetail=1.-smoothstep(1.4,4.2,distanceToEye);
    vec3 pearl=vec3(1.,.876,.715),sky=vec3(.708,.87,1.);
    float strip=band(r.z-.732,.012)*smoothstep(-.4,.15,r.x);
    float glint=band(r.y+.65,.014)*smoothstep(-.17,.72,r.x);
    #ifdef TEXTURE
    if(ink==19.){
     // The mountain display is in the same colour space as the flight
     // instruments. A softer second sample preserves the lettering.
     vec3 glow=texture2D(artwork,detailUV,2.1).rgb;
     c=art.rgb*1.135+glow*.125+vec3(.008,.015,.029);
     c+=sky*(.091*graze+.066*glint+.048*band(r.z+.375,.031));
    }else
    #endif
    if(id==254.){
     // Diffuse sky behind the original rounded pressure panes.
     c=mix(vec3(1.,.977,.921),vec3(.804,.915,1.),smoothstep(-.17,.18,-v.z));
    }else if(id==174.){
     c=vec3(1.,.944,.798)+.049*(1.-graze);
    }else{
     bool fabric=id==123.||id==126.||id==139.||id==140.||id==141.||id==142.||id==149.||id==172.||id==173.;
     if(fabric){
      vec3 scale=vec3(20.,15.,23.);
      float nap=textureGrad(substrate,world*scale,du*scale,dv*scale).r-.5;
      mat3x2 weave=mat3x2(.96,-5.58,6.4,0.,0.,6.8);
      float yarn=textureGrad(wool,weave*world,weave*du,weave*dv).b-.5;
      float width=max(length(weave*du),length(weave*dv))*64.;
      c*=1.+nearDetail*(nap*.31+yarn*.63*(1.-smoothstep(.36,1.28,width)));
      c+=pearl*(.115*graze);
      if(id==173.){
       // The raised crane throws a warm halo onto the sepia felt.
       float d=length(world.yz-vec2(0.,6.635));
       float glow=.104*exp(-abs(d-.202)*72.)+.043*band(d,.038);
       c+=glow*vec3(1.,.676,.318);
      }
     }else{
      bool polished=id==130.||id==131.||id==159.||id==166.||id==175.||id==177.||id==181.;
      float coat=polished?1.:id==133.?.56:.176;
      if(id==132.||id==130.||id==133.){
       // The molded backs pick up skylight on their outboard edges and
       // a broad reflection of the warm overhead cove along each roll.
       float side=sign(world.y);
       float daylight=smoothstep(.35,2.88,abs(world.y))*max(n.y*side,0.);
       float cove=band(r.z-.85,.046)*smoothstep(.15,.55,r.x);
       c+=sky*.086*daylight+pearl*.067*cove;
      }
      c*=1.+nearDetail*noiseAt(world*480.)*.061;
      c+=coat*(pearl*strip*.249+sky*glint*.188)+graze*(.049+.103*coat);
     }
     c=pow(max(c,vec3(0.)),vec3(1.106))*vec3(1.032,1.04,1.065);
     c+=vec3(.007,.017,.031)*(1.-smoothstep(0.,.52,c.b));
     float haze=smoothstep(3.,15.,distanceToEye);
     c=mix(c,vec3(.825,.842,.907),.163*haze);
    }
`
