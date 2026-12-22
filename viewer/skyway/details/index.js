import * as T from 'three'
import {artwork} from '../flight/print.js'
import {aisleLighting} from './aisle/lighting.js'
import {serviceLighting,serviceMirror} from './service/lighting.js'
import {engineFrame,pose,localCamera} from './poses.js'
export {pose,engineFrame}
const trent=new T.Matrix4().fromArray(engineFrame)
const orientation=new T.Quaternion().setFromRotationMatrix(trent)
const vertexShader=`
 attribute vec2 oct;
 attribute vec4 grain;
 uniform vec3 lo,range;
 uniform vec4 uvRange;
 varying vec3 world,norm,point;
 varying vec4 pigment;
 varying vec2 detailUV;
 void main(){
   vec3 p=lo+position*range;point=p;
   vec2 f=oct*2.-1.;
   vec3 n=vec3(f,1.-dot(abs(f),vec2(1.)));
   if(n.z<0.)n.xy=(1.-abs(n.yx))*sign(n.xy);
   norm=mat3(modelMatrix)*normalize(n);
   world=(modelMatrix*vec4(p,1.)).xyz;
   pigment=grain;
   detailUV=uvRange.xy+uv*uvRange.zw;
   gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);
 }`
const fragmentShader=`
 varying vec3 world,norm,point;
 varying vec4 pigment;
 varying vec2 detailUV;
 uniform sampler2D artwork;
 uniform bool singleChannel;
 uniform float ink,sweep,handoff,portrait;
 #ifdef SHELL
 uniform bool refit;
 #endif
 #if defined(CABIN) || defined(CREW) || defined(CARGO) || defined(AISLE) || defined(GALLEY) || defined(WASHROOM)
 uniform highp sampler3D substrate;
 uniform sampler2D wool;
 float noiseAt(vec3 cell){return texture(substrate,cell/6.).r-.5;}
 #endif
 float band(float q,float width){return exp2(-q*q/width);}
 void main(){
   vec3 v=normalize(cameraPosition-world),n=normalize(norm);
   if(dot(v,n)<0.)n=-n;
   vec3 r=reflect(-v,n);
   float graze=pow(max(0.,1.-dot(v,n)),4.);
   vec3 c=pigment.rgb;float opacity=1.;
   float id=floor(pigment.a*255.+.5);
   #ifdef ENGINE
    if(handoff<1.){
     float grain=fract(52.9820789*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));
     if(grain>=handoff)discard;
    }
    float opening=smoothstep(-1.45,.68,sweep);
    #ifdef SHELL
     float cut=(refit?point.x+.32*point.y-.18*point.z:
                      point.y-.23*point.z+.105*point.x)-sweep;
     if(cut<0.)discard;
    #endif
    float metal=floor(id/16.)/15.,rough=mod(id,16.)/15.;
    float t=.03+rough*rough;
    vec2 polar=vec2(.5-atan(r.y,r.x)*.15915494,acos(clamp(r.z,-1.,1.))*.31830989);
    vec3 probe=textureLod(artwork,polar,1.+rough*6.6).rgb;
    probe=(exp2(8.*probe)-1.)/32.;
    float sky=.155+.30*smoothstep(-.4,.51,r.z);
    vec3 env=mix(vec3(.24,.26,.34),vec3(.69,.81,1.),smoothstep(-.4,.61,r.z))*sky;
    env+=sqrt(probe)*.468;
    env+=vec3(1.,.75,.54)*pow(max(0.,dot(r,normalize(vec3(-.86,-.42,.206)))),95.)*1.74;
    env+=vec3(.96,.75,.61)*band(dot(r,vec3(-.2,.16,1.))-.135,.002+t*.046);
    env+=vec3(1.41,1.26,1.14)*band(r.x+.47,.005+t*.095)*smoothstep(-.05,.5,r.z);
    env+=vec3(.58,.78,1.)*band(r.y+.65,.014+t*.1)*smoothstep(.2,.6,-r.x);
    float edge=.26+.74*max(0.,dot(n,normalize(vec3(-.62,-.54,.79))));
    vec3 base=c*c;
    vec3 light=base*(edge*(1.-metal*.82)+.095)+env*env*mix(vec3(.03),base,metal);
    light+=graze*(.071+.214*c)*env;
    float rimlight=band(r.z-.21,.001+.06*t)*smoothstep(.17,.8,r.x);
    light+=rimlight*base*vec3(2.1,1.34,.96);
    light*=vec3(.897,.927,1.);
    #ifdef SHELL
     light+=vec3(.97,.89,.82)*base*.47*max(0.,dot(n,normalize(vec3(-.72,.24,.68))));
     light*=1.-.56*(1.-opening)*smoothstep(.2,1.35,point.x)*smoothstep(.1,.94,-dot(normalize(point.yz),n.yz));
     light+=vec3(1.,.51,.21)*2.1*exp(-abs(cut)*98.);
     light+=vec3(1.,.81,.59)*.09*exp(-abs(cut)*12.);
    #else
     float rim=smoothstep(.35,1.44,length(point.yz));
     light*=mix(.72-.48*rim,1.,opening);
    #endif
    c=pow(1.-exp(-light*1.91),vec3(.617));
    // The camera is still above the moving blue cloud bank when it starts
    // to approach. Follow the changing sky across the nacelle and blade tips.
    if(portrait<1.){
     #ifdef SHELL
      float facing=smoothstep(-1.6,1.3,point.y-.29*point.z);
      vec3 ambient=mix(vec3(.32,.43,.603),vec3(.839,.735,.709),facing);
      float edgeLight=band(point.x+.58,.002)+.22*graze;
      c=mix(c*ambient+c*edgeLight*.42,c,portrait);
     #else
      vec3 ambient=mix(vec3(.34,.38,.54),vec3(.92,.73,.60),smoothstep(-.35,1.1,point.z));
      float sunset=band(r.z-.39,.013)*smoothstep(.21,.97,point.z);
      c=mix(c*ambient+vec3(.32,.206,.099)*sunset,c,portrait);
     #endif
    }
   #else
    #ifdef TEXTURE
     vec4 art=texture2D(artwork,detailUV);
     if(ink==16.){
      // Emissive lettering behind the instrument cover. Keep the line
      // itself sharp, and add only a little radiance from its neighbours.
      vec3 halo=textureLod(artwork,detailUV,3.8).rgb;
      #ifdef COCKPIT
       // Broad windscreen reflection on the laminated instrument covers.
       float stripe=band(r.y+.35*r.z+.22,.014);
       c=art.rgb*1.32+halo*.22+vec3(.004,.012,.021);
       c+=vec3(.69,.85,1.)*(stripe*.042+graze*.13);
      #else
       c=art.rgb*1.22+halo*.185+vec3(.009,.013,.028);
      #endif
      c+=band(r.z-.27,.021)*vec3(.052,.049,.043);
     }
     else if(ink==17.){opacity=smoothstep(.03,.58,singleChannel?art.r:art.a);c=vec3(.97,.983,1.);}
     else c*=art.rgb;
    #endif
    #if defined(CARGO)
     // Reflect the two rows of service lights in the rollers and skins.
     // The 1.642 m pitch follows the lamp trays in the forward hold.
     if(id>1.5){
      vec2 roof=world.xy+r.xy*(4.897-world.z)/max(r.z,.001);
      float dx=mod(roof.x-10.194+.821,1.642)-.821;
      float dy=abs(roof.y)-1.602;
      float width=id>2.5?.012:.073;
      float light=band(max(0.,abs(dx)-.242),width)*band(dy,width)*smoothstep(.0,.37,r.z);
      float brush=noiseAt(world*vec3(3.,7.,196.));
      c*=1.+brush*.098+noiseAt(world*106.)*.057;
      c+=vec3(.78,.89,1.)*(light*(id>2.5?.579:.238)+.162*graze);
      c+=vec3(.555,.74,.98)*band(r.z-.39,.012)*.119;
     }
     // Broad, view-dependent sheen on the aluminium container faces.
     if(id==2.&&world.z>3.255){
      float glow=band(r.y+.305,.064)*smoothstep(.15,.83,r.x);
      c+=vec3(.118,.096,.073)*glow*smoothstep(-.05,.333,r.z);
     }
     c=pow(c,vec3(1.088))*vec3(1.037,1.008,1.014);
     c-=max(c-.72,0.)*.29;
    #elif defined(CREW)
     if(id==1.){
      vec3 weights=pow(abs(n),vec3(4.));
      weights/=max(dot(weights,vec3(1.)),.001);
      float yarn=dot(weights,vec3(texture2D(wool,world.zy*12.).r,texture2D(wool,world.xz*12.).r,texture2D(wool,world.xy*12.).r))-.5;
      c*=1.+noiseAt(world*221.)*.203+yarn*.225;
      c+=vec3(.132,.115,.091)*graze;
     }else{
      c+=vec3(.94,.78,.62)*(.073*graze+.035*band(r.z-.68,.037));
     }
     // Cool aisle fill, with warmer pools inside each berth.
     float aisle=1.-smoothstep(.635,1.18,abs(world.y));
     c=pow(c,vec3(1.126))*vec3(1.014,1.012,1.052);
     c*=mix(vec3(1.),vec3(.946,.982,1.018),aisle);
     c+=vec3(.013,.025,.048)*(1.-smoothstep(.0,.44,c.r));
    #elif defined(AISLE)
     ${aisleLighting}
    #elif defined(GALLEY) || defined(WASHROOM)
     ${serviceLighting}
    #elif defined(CABIN)
     // Use the surface footprint before branching by finish. The twill
     // follows the cushion over its waterfall edge and fades below one pixel.
     vec3 dx=dFdx(world),dy=dFdy(world);
     float pixel=max(length(dx),length(dy));
     if(id==152.){
      vec3 cell=world*vec3(13.3,3.8,133.);
      cell.z+=noiseAt(world*2.9)*4.;
      float veneer=noiseAt(cell)+noiseAt(cell*vec3(.31,.47,.68))*.68;
      mat3x2 grain=mat3x2(2.4,.15,1.89,.5,0.,4.7);
      float streak=textureGrad(wool,grain*world,grain*dx,grain*dy).a-.5;
      veneer+=streak*1.14*(1.-smoothstep(.002,.013,pixel));
      c*=vec3(1.,1.019,1.012)+veneer*vec3(.235,.29,.369);
     }else if(id==123.||id==150.||id==142.||id==126.||id==140.||id==151.){
      bool leather=id==140.;
      bool cloth=id==123.||id==150.;
      vec3 scale=leather?vec3(57.,54.,82.):vec3(20.,15.,23.);
      float nap=textureGrad(substrate,world*scale,dx*scale,dy*scale).r-.5;
      float fleck=nap*(leather?.34:.21);
      if(!leather&&pixel<.005){
       vec2 pitch=cloth?vec2(6.4,6.8):vec2(8.7,9.3);
       vec2 turn=vec2(.15,-.82);
       vec2 uv=world.yz+turn*world.x;
       vec2 du=(dx.yz+turn*dx.x)*pitch,dv=(dy.yz+turn*dy.x)*pitch;
       float width=max(length(du),length(dv))*64.;
       float yarn=textureGrad(wool,uv*pitch,du*1.14,dv*1.14).b-.5;
       fleck+=.63*yarn*(1.-smoothstep(.36,1.28,width));
      }
      c*=1.+fleck*(cloth||leather?1.:id==151.?.56:.69)*(1.-smoothstep(.004,.014,pixel));
      // Cool light from the two windows grazes the seat and cushion.
      float windowSide=1.-smoothstep(-2.36,-1.77,world.y);
      c+=vec3(.68,.81,1.)*max(-n.y,0.)*(.013+.028*windowSide);
      c+=vec3(.13,.116,.099)*graze;
     }
     c+=vec3(1.,.82,.64)*band(r.z-.78,.013)*.048;
     c+=vec3(.98,.85,.75)*graze*.093;
     float rolloff=smoothstep(14.03,17.,world.x);
     c*=mix(1.,.73,rolloff);
     c+=vec3(.99,.74,.58)*.083*band(r.y+.864,.005)*smoothstep(.12,.49,r.x);
     c=pow(c,vec3(1.111))*vec3(1.047,1.013,.997);
     c=mix(c,vec3(.865,.785,.71),.172*rolloff);
    #else
     c+=vec3(.58,.79,1.)*band(r.z-.21,.018)*.062*smoothstep(.02,.71,-r.x);
     c+=vec3(.75,.85,1.)*graze*.038;
     if(ink<0.){
      float shoulder=smoothstep(.04,.77,-n.x)*smoothstep(6.11,7.17,world.z);
      float rim=band(r.z-.168,.028)*smoothstep(.16,.76,-r.x);
      float sun=pow(max(0.,dot(r,normalize(vec3(-1.,-.24,.136)))),14.);
      c=pow(c,vec3(1.298))*vec3(.724,.803,.912);
      c+=vec3(1.,.67,.43)*(shoulder*.067+rim*.093+sun*.129);
      #ifdef COCKPIT
       // Amber integral lighting under the coaming, fading across the
       // pedestal. The overhead retains the cool reflected sky.
       float panel=band(world.x-2.46,.092)*band(world.z-6.64,.046);
       float consoleLight=band(world.x-2.98,.20)*band(world.z-6.34,.011)*band(world.y,.121);
       c+=vec3(1.,.573,.262)*(.142*panel+.087*consoleLight)*smoothstep(.025,.35,c.b);
      #endif
      // The windows are still off the port side. Direct skylight falls
      // across the captain's chair and the newly visible console returns.
      float ambient=(1.-portrait)*smoothstep(.2,1.9,1.34-world.y);
      float daylight=.42+.39*max(0.,-n.y)+.19*max(0.,n.z);
      c=mix(c,sqrt(c)*vec3(.94,.976,1.06)+vec3(.046,.054,.079),ambient*daylight);
     }
    #endif
   #endif
   gl_FragColor=vec4(c,opacity);
 }`
function decode(name,base,signal,hasSurface){
 return new Promise((resolve,reject)=>{
  const worker=new Worker(base+'decoder.js?v='+(globalThis.__A380_DECODER__||'3'))
  function finish(data,error){
   signal?.removeEventListener('abort',cancel)
   worker.terminate()
   if(error)reject(error);else resolve(data)
  }
  function cancel(){finish(null,signal.reason)}
  worker.onmessage=({data})=>finish(data,data.error?new Error(data.error):null)
  worker.onerror=e=>finish(null,new Error(e.message||'Detail decoder failed'))
  signal?.addEventListener('abort',cancel,{once:true})
  worker.postMessage({name,base,cabinDetails:true,hasSurface})
 })
}
const speed={Fixed:0,LP:3*Math.PI/4,IP:5*Math.PI/4,HP:-7*Math.PI/4}
function detailGeometry(p,texture,Index=p.v>65535?Uint32Array:Uint16Array){
 const g=new T.BufferGeometry()
 const bytes=new T.InterleavedBuffer(new Uint8Array(p.attributes),6)
 const words=new T.InterleavedBuffer(new Uint16Array(p.vertices),p.stride/2-3)
 const attr=(name,buffer,size,offset)=>g.setAttribute(name,new T.InterleavedBufferAttribute(buffer,size,offset,true))
 attr('position',words,3,0);attr('oct',bytes,2,0);attr('grain',bytes,4,2)
 if(texture)attr('uv',words,2,3)
 g.setIndex(new T.BufferAttribute(new Index(p.index),1))
 // XYZ is normalized to the unit cube before the shader expands it.
 // Without this bound Three scans every vertex twice for draw sorting,
 // even with culling disabled. The cockpit alone has 486k vertices.
 g.boundingSphere=new T.Sphere(new T.Vector3(.5,.5,.5),Math.sqrt(.75))
 return g
}
export async function loadDetail(name,{base,signal,materials}){
 signal?.throwIfAborted()
 // Fetch the instruments alongside the much larger cockpit mesh. A
 // stalled import must not block the rest of the tour or the other labels.
 const instruments=name==='cockpit'?import('./flight-deck.js').catch(()=>null):null
 const {parts,textures,grain,surface}=await decode(name,base,signal,!!materials?.wool)
 signal?.throwIfAborted()
 let deck
 const group=new T.Group(),engine=name==='engine',motions=[],port=[]
 const resources=[]
 let disposed=false
 function dispose(){disposed=true;for(const resource of resources)resource.dispose();resources.length=0}
 try{
  await Promise.all(textures.map(async t=>{
   if(instruments&&t.index===16){
    let timer
    try{
     // After the 3 MB mesh arrives, keep the grace period within the
     // slow-link margin for downloading the original display sheet.
     const fallback=new Promise(resolve=>{timer=setTimeout(resolve,250)})
     const flight=await Promise.race([instruments,fallback])
     signal?.throwIfAborted()
     if(disposed)return
     if(flight){
      deck=await flight.flightDeck(signal)
      if(signal?.aborted||disposed){deck.dispose();signal?.throwIfAborted();return}
      resources.push(deck)
      t.map=deck.map
      return
     }
    }catch(error){
     signal?.throwIfAborted()
     if(disposed)return
     console.warn('Using the original instrument artwork',error)
    }finally{clearTimeout(timer)}
   }
   const response=await fetch(base+name+'-'+t.i+'.webp',{signal})
   if(!response.ok)throw Error('Missing '+name+' artwork')
   const blob=await response.blob()
   // Decode the large sheets off the animation thread. Only the engine
   // probe and the seat close-ups use exclusively small maps (≤512 px).
   const large=name!=='engine'&&name!=='cabin'
   const map=t.map=await artwork(blob,signal,t.index===17?3:-1,large)
   if(signal?.aborted||disposed){map.dispose();signal?.throwIfAborted();return}
   resources.push(map)
   map.anisotropy=4
   if(t.repeat)map.wrapS=map.wrapT=T.RepeatWrapping
  }))
  signal?.throwIfAborted()
  if(engine)group.applyMatrix4(trent)
  const sweep={value:-2.3},uniforms={sweep,refit:{value:false},handoff:{value:1},portrait:{value:1}}
  if((surface||grain)&&materials?.wool){
   Object.assign(uniforms,{substrate:{value:materials.substrate},wool:{value:materials.wool}})
  }else if(grain){
   const substrate=new T.Data3DTexture(new Uint8Array(grain,0,48**3),48,48,48)
   const wool=new T.DataTexture(new Uint8Array(grain,48**3),256,256)
   for(const tex of [substrate,wool]){
    tex.format=tex===wool&&tex.image.data.length===256**2*4?T.RGBAFormat:T.RedFormat
    tex.wrapS=tex.wrapT=tex.wrapR=T.RepeatWrapping
    tex.magFilter=T.LinearFilter;tex.minFilter=T.LinearMipmapLinearFilter;tex.generateMipmaps=true
    tex.needsUpdate=true
    if(!materials)resources.push(tex)
   }
   if(materials)Object.assign(materials,{substrate,wool})
   Object.assign(uniforms,{substrate:{value:substrate},wool:{value:wool}})
  }
  let shell
  for(const p of parts){
   const texture=textures[p.texture],g=detailGeometry(p,texture)
   const mat=new T.ShaderMaterial({
    defines:{[name.toUpperCase()]:1,...texture&&{TEXTURE:1},...p.spin==='Shell'&&{SHELL:1}},vertexShader,fragmentShader,side:T.DoubleSide,transparent:!!p.alpha,depthWrite:!p.alpha,
    uniforms:{...uniforms,lo:{value:new T.Vector3().fromArray(p.min)},range:{value:new T.Vector3().fromArray(p.span)},
      uvRange:{value:new T.Vector4(p.min[3],p.min[4],p.span[3],p.span[4])},
      singleChannel:{value:texture?.map.format===T.RedFormat},
      artwork:{value:engine?textures[0].map:texture?.map??null},ink:{value:texture?.index??-1}}
   })
   mat.forceSinglePass=true
   resources.push(g,mat)
   for(let j=0;j<(p.twice?2:1);j++){
    const mesh=new T.Mesh(g,mat)
    mesh.frustumCulled=false
    group.add(mesh)
    if(p.spin==='Port')port.push(mesh)
    if(p.spin==='Shell')shell=mesh
    if(speed[p.spin])motions.push({mesh,angle:j*Math.PI,velocity:speed[p.spin]})
   }
  }
  deck?.mount(group)
  if(name==='washroom')serviceMirror(group)
  function update(camera,t,time=0,offset,fanAngle,handoff=1,portrait=1,pass){
   localCamera(camera,pose(name,camera.aspect,t,offset?.x,offset?.y))
   for(const mesh of port)mesh.position.set(0,0,0)
   if(name==='cockpit')uniforms.portrait.value=portrait
   if(engine){
    uniforms.handoff.value=handoff
    uniforms.portrait.value=portrait
    const refit=uniforms.refit.value=!!pass?.refit
    sweep.value=pass?.section??-2.24+5.23*T.MathUtils.smoothstep(t,.031,.61)
    if(shell)shell.visible=sweep.value<(refit?8.86:2.74)
    camera.position.applyMatrix4(trent);camera.quaternion.premultiply(orientation);camera.updateMatrixWorld()
    for(const motion of motions)motion.mesh.rotation.x=motion.angle+
      (motion.velocity===speed.LP&&fanAngle!==undefined?fanAngle:time*motion.velocity)
   }
  }
  return {group,update,dispose,port}
 }catch(error){dispose();throw error}
}

// A linked program alone doesn't prepare Metal's pipelines. Issue a single
// triangle with the exact vertex layout, blend mode and sampler types while
// the opening view is downloading. The same geometry builder handles both.
export function detailLayouts(){
 const variants=[{ENGINE:1},{ENGINE:1,SHELL:1},{CABIN:1},{CABIN:1,TEXTURE:1},
                 {CARGO:1},{CARGO:1,TEXTURE:1},{CREW:1},{CREW:1,TEXTURE:1},
                 {AISLE:1},{AISLE:1,TEXTURE:1},{GALLEY:1},{GALLEY:1,TEXTURE:1},
                 {WASHROOM:1},{WASHROOM:1,TEXTURE:1},
                 {COCKPIT:1},{COCKPIT:1,TEXTURE:1},{COCKPIT:1,TEXTURE:1}]
 const uniforms={artwork:{value:null},wool:{value:null},substrate:{value:null}}
 return variants.map((defines,i)=>{
  const textured=defines.TEXTURE
  const p={stride:textured?16:12,index:[0,1,2],attributes:18,vertices:textured?15:9}
  const transparent=i===variants.length-1
  const mat=new T.ShaderMaterial({vertexShader,fragmentShader,defines,uniforms,
    side:T.DoubleSide,transparent,depthWrite:!transparent})
  mat.forceSinglePass=true
  return new T.Mesh(detailGeometry(p,textured,textured?Uint16Array:Uint32Array),mat)
 })
}
