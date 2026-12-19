import {unpackAsync} from './transfer.js'
// Camera-independent lighting inside the closed airframe. The same fields
// illuminate an arbitrary free orbit, all 509 seats and both walking decks.
import * as T from 'three'
import {stripUniforms,readStrips,stripsDecl} from './luminaires.js'
import {FlightLamps,flightDecl} from './flight-lamps.js'
import {glossDecl,glossUniforms,readGloss} from './cabin-gloss.js'
import {SurfaceLight,contactDecl,fixtureDecl} from './cabin-surface.js'
import {A,block} from './library.js'
import {cabinFabric} from './cabin-detail-fabric.js'
import {unbase64} from './decode.js'

const options=window.LIGHT_TUNE||{}
export function cabinSurface(item){
  const g=item.group
  if(item.path[0]==='Cabin mechanisms'||item.props?.departure&&item.name.startsWith('Flight • FD · '))return true
  if(item.path[0]==='19 • Open doors')return false
  return g===1||g===7||g>=9&&g<=19||g===27||item.path[0]==='Reading lights'||
    g===0&&(/bustle|reveal|Fixed portal|[Ff]reight|bulk access/.test(item.name)||options.wipers!==false&&item.name.includes('wiper linkage'))
}
const decl=`
  uniform highp sampler3D cabinGrid;
  uniform vec4 cabinScale,cabinOrigin;
  uniform float cabinPart, cabinGain, cabinBias, cabinSpec, cabinContact;
  uniform vec4 cabinRange;
  uniform int entryCount;
  uniform vec4 entryCenter[19];
  uniform vec4 entryGain[19];
  // Each boarding and cargo portal is a directional source subtending
  // a changing solid angle as the real leaf swings out past its frame.
  vec3 openDoors(vec3 p,vec3 normal,inout float interior){
    vec3 incoming=vec3(0.);
    for(int k=0;k<19;++k){
      if(k>=entryCount)break;
      vec4 c=entryCenter[k];
      vec4 f=entryGain[k];
      vec3 delta=c.xyz-p;
      vec3 radius=vec3(f.x,.06,f.y);
      vec3 close=delta-clamp(delta,-radius,radius);
      float d2=dot(close,close);
      if(d2>11.)continue;
      float behind=sign(c.y)*delta.y;
      float rho=f.x*f.y;
      float angle=clamp(dot(normal,mix(delta,close,.63))*inversesqrt(d2+rho*.19),-.22,1.);
      float through=smoothstep(-.4,.15,behind);
      float projected=rho/(rho+d2);
      float weight=projected*through*c.w*(1.-smoothstep(4.,11.,d2));
      incoming+=f.z*weight*(.21+max(0.,angle)*.65)*mix(vec3(.82,.88,1.),vec3(1.,.945,.879),f.w);
      if(behind<.09)interior*=1.-c.w*(1.-smoothstep(-.17,.09,behind))*(1.-smoothstep(.1,2.4,d2));
    }
    return incoming;
  }
  struct CabinSample {
    vec3 mean,first,second;
    vec2 polar;
    float weight;
  };
  CabinSample interiorAt(vec3 p){
    vec3 cell=clamp((p-cabinOrigin.xyz)*cabinScale.w,vec3(0.),cabinScale.xyz-1.);
    vec3 uvw=(cell+.5)/cabinScale.xyz;
    uvw.y/=3.;
    vec4 a=texture(cabinGrid,uvw);
    vec4 b=texture(cabinGrid,uvw+vec3(0.,1./3.,0.));
    vec4 c=texture(cabinGrid,uvw+vec3(0.,2./3.,0.));
    float inv=1./max(c.a,.11);
    vec3 mean=(exp2(min(12.*a.rgb*inv,vec3(12.)))-1.)/1024.;
    vec3 first=(vec3(a.a,b.xy)*255.-128.)*(inv/63.);
    vec3 second=(vec3(b.zw,c.x)*255.-128.)*(inv*2./127.);
    vec2 polar=(c.yz*255.-128.)*(inv/127.)*vec2(1.,.66);
    return CabinSample(mean,first,second,polar,smoothstep(.02,.58,c.a));
  }
  float lobe(CabinSample f,vec3 n){
    return max(.0625,1.+dot(n,f.first)+dot(f.second,n.xyz*n.yzx)
              +dot(f.polar,vec2(n.x*n.x-n.y*n.y,3.*n.z*n.z-1.)));
  }
`
const apply=(windowPane,partition,textiles)=>`
  if(${windowPane?'!gl_FrontFacing&&':''}cabinPart>.5&&cabinOrigin.w>.5){
    ${partition?'':`vec3 biasPoint=vSurface+worldN*${windowPane?'.23':'(cabinBias/cabinScale.w)'};
    CabinSample room=interiorAt(biasPoint);`}
    vec3 flux=room.mean*cabinGain;
    vec3 e=flux*lobe(room,worldN);
    // Moulded passenger window surrounds receive a broad strip of direct
    // light. Resolve its colour and direction from the current sky rig,
    // tapering across the lip and excluding the unlit side of the hull.
    #if NUM_DIR_LIGHTS > 0
    if(cabinPart>1.5){
      vec3 incoming=normalize(vec3(vec4(directionalLights[0].direction,0.)*viewMatrix));
      vec3 axis=normalize(vec3(0.,sign(vSurface.y),vSurface.z>7.8?.52:-.055));
      float side=smoothstep(.04,.44,dot(axis,incoming));
      float rim=1.-smoothstep(.59,.955,abs(dot(worldN,axis)));
      float sun=side*max(0.,dot(incoming,worldN));
      vec3 through=directionalLights[0].color*RECIPROCAL_PI*sun;
      e+=rim*((.43-.21*max(0.,incoming.z))*through+.19*flux);
    }
    #endif
    float roomAO=mix(1.,ambient,.51);
    vec4 lamps=vec4(0.);
    float tracked=0.;
    int lampPage=-1;
    if(${windowPane?'false':'nearParameters.w>.0'}){
      // A 2 mm welt can mask one of the four lighting samples just
      // beneath a headrest. Keep the adjacent cloth sample in that shadow
      // instead of punching bright holes through to the free-space grid.
      float area=.85;
      vec3 panelNormal=worldN;
      ${textiles?`if(vRelief.w<0.){
        float open=smoothstep(.37,.69,ambient);
        area=mix(.1,area,open);
        roomAO*=mix(.12,1.,open);
      }
      // A yarn-scale bump should affect the gloss, never select another
      // wall of the irradiance grid at the roll of a cushion.
      bool liner=abs(vSubstrate.w-212.)<.1;
      if(vRelief.w<0.||liner)panelNormal=normalize(vec3(vec4(nonPerturbedNormal,0.)*viewMatrix));
      // The smooth normal on the curved washroom headliner changes
      // projection before the triangle in the contact bake does. Look
      // up the original supporting plane near that join, retaining the
      // smooth surface for the visible finish and reflections.
      vec3 plane=cross(dFdx(vSurface),dFdy(vSurface));
      if(liner&&abs(panelNormal.y)>.48&&abs(panelNormal.z)>.48&&dot(plane,plane)>1.e-20){
        panelNormal=normalize(plane);
        area=.25;
      }`:''}
      vec4 detailed=nearIrradiance(vSurface,panelNormal,e/max(.001,cabinGain),area,lamps,lampPage);
      tracked=detailed.a;
      e=mix(e,detailed.rgb*cabinGain,detailed.a);
      roomAO=mix(roomAO,mix(1.,ambient,.055),detailed.a);
    }
    // Fitted fixtures include their actual sampled primary and indirect
    // contributions. Mask external sources behind the pressure shell.
    float inside=${windowPane?'1.':'room.weight'};
    if(entryCount>0){
      vec3 light=openDoors(vSurface,worldN,inside);
      e+=light;
      flux+=light*.58;
    }
    reflectedLight.indirectDiffuse=material.diffuseColor*e*roomAO;
    vec3 wo=normalize(vec3(vec4(geometryViewDir,0.)*viewMatrix));
    vec3 wi=reflect(-wo,worldN);
    float NoV=clamp(dot(worldN,wo),.0001,1.);
    float r=material.roughness;
    vec3 incident=flux*cabinSpec*mix(pow(lobe(room,wi),1.32),1.,r*r);
    float coatRoughness=1.;
    #ifdef USE_CLEARCOAT
      if(material.clearcoat>.001)coatRoughness=material.clearcoatRoughness;
    #endif
    vec3 cc;
    vec3 glossy=localGloss(vSurface,worldN,wi,r,incident,coatRoughness,cc);
    vec3 f=EnvironmentBRDF(worldN,wo,material.specularColor,material.specularF90,r);
    bool flightDeck=flightOptions.x>0.&&vSurface.x<4.97&&vSurface.x>1.55&&vSurface.z>5.56&&vSurface.z<7.91;
    vec3 highlights=flightDeck?panelHighlights(vSurface,worldN,wo,r,material.specularColor):
        fixtureHighlights(lampPage,lamps,vSurface,worldN,wo,r,material.specularColor);
    if(!flightDeck)highlights+=localStrips(vSurface,worldN,wo,r,material.specularColor,lamps,tracked);
    // Probe rays include large occluders. Retain the contact shadow
    // under small fittings without applying the full occlusion twice.
    // A rough reflection sees most of the incident hemisphere. Its
    // energy should follow the actual illuminated side of the panel,
    // including the shadow cast onto it by the shelf or seat above.
    float accessGloss=mix(1.,specularAccess,cabinContact);
    vec3 luminanceAxis=vec3(.2126,.7152,.0722);
    float diffuseLux=max(.00001,dot(e,luminanceAxis));
    float bounceOnly=max(.05,1.-(lamps.y+lamps.w)/diffuseLux);
    vec3 returned=e*bounceOnly;
    float broadMix=smoothstep(.35,.76,r);
    float confidence=tracked*mix(smoothstep(.18,.50,r),1.,metalnessFactor);
    float glossLux=max(.00001,dot(glossy,luminanceAxis));
    vec3 limit=glossy*min(1.,(diffuseLux*bounceOnly+.00008)*cabinRange.z/glossLux);
    glossy=mix(glossy,limit,confidence*cabinRange.x);
    glossy=mix(glossy,returned*accessGloss,tracked*broadMix*cabinRange.y);
    highlights*=1.-cabinRange.w*tracked*broadMix;
    vec4 polish=hardwareGloss(vSurface,wi,r,metalnessFactor);
    if(polish.a>.0){
      vec3 nearGloss=polish.rgb;
      float power=dot(nearGloss,luminanceAxis);
      vec3 broad=nearGloss*min(1.,(diffuseLux*bounceOnly+.00008)/max(.00001,power));
      glossy=mix(glossy,mix(broad,nearGloss,closeField.w),polish.a);
    }
    reflectedLight.indirectSpecular=glossy*f*accessGloss+highlights;
    totalDiffuse=mix(totalDiffuse,reflectedLight.indirectDiffuse,inside);
    totalSpecular=mix(totalSpecular,reflectedLight.indirectSpecular,inside);
    #ifdef USE_CLEARCOAT
      clearcoatSpecularDirect*=1.-inside;
      if(material.clearcoat>.001){
        float cr=material.clearcoatRoughness;
        vec3 cf=EnvironmentBRDF(worldN,wo,material.clearcoatF0,material.clearcoatF90,cr);
        clearcoatSpecularIndirect=mix(clearcoatSpecularIndirect,cc*cf*accessGloss,inside);
      }
    #endif
    #ifdef USE_SHEEN
      sheenSpecularDirect*=1.-inside;
      sheenSpecularIndirect=mix(sheenSpecularIndirect,material.sheenColor*e*(.05+.28*pow(1.-NoV,3.))*roomAO,inside);
    #endif
  }
`

async function load(id,meta,small){
  const [x,y,z]=meta.size
  const pixels=await unpackAsync(unbase64(await block('cabin-'+id)),0,'cabin',meta.size)
  const texture=new T.Data3DTexture(pixels,x,y*3,z)
  texture.magFilter=texture.minFilter=T.LinearFilter
  texture.needsUpdate=true
  return texture
}
export class CabinLight {
  constructor(stage,small){
    this.stage=stage;this.small=small
    this.surface=new SurfaceLight(stage)
    this.flight=new FlightLamps()
    this.u={
      ...this.flight.u,
      ...this.surface.u,
      ...glossUniforms(),...stripUniforms(),
      entryCount:{value:0},entryCenter:{value:new Float32Array(19*4)},entryGain:{value:new Float32Array(19*4)},
      cabinGrid:{value:null},
      cabinOrigin:{value:new T.Vector4(0,0,0,0)},
      cabinScale:{value:new T.Vector4()},
      cabinGain:{value:options.cabinGain??1},
      cabinBias:{value:options.cabinBias??.78},
      cabinSpec:{value:options.cabinSpec??1},
      cabinRange:{value:new T.Vector4(...(options.range??[.95,.8,1,.25]))},
      cabinContact:{value:options.specContact??.5}
    }
    this.current=null
    this.pending=Promise.resolve()
  }
  move(motion){
    const u=this.u
    u.entryCount.value=0
    if(!motion||!this.current)return
    this.doors??=A.scenes['01'].items.map(k=>A.items[k]).filter(p=>p.group===0&&!!p.props?.leaf_id)
    for(const door of this.doors){
      const k=door.props.leaf_id,opening=motion.values[k]||0
      if(opening<.001)continue
      const {x,y,z}=door.mid,i=u.entryCount.value++*4
      u.entryCenter.value.set([x,y,z,T.MathUtils.smoothstep(opening,.04,.89)],i)
      u.entryGain.value.set([door.size.x*.47,door.size.z*.47,k==='C3'?1.24:.69,k==='C3'?1:0],i)
    }
  }
  install(shader,enabled,windowPane=false,partition=false,reveal=false){
    Object.assign(shader.uniforms,this.u,{
      cabinPart:{value:enabled?(reveal?2:1):0},
      cabinFixtures:{value:options.fixtures??.85},
      ltcCabinA:{value:T.UniformsLib.LTC_HALF_1},ltcCabinB:{value:T.UniformsLib.LTC_HALF_2}
    })
    // The rear of each outward-facing pane reflects its actual compartment.
    // Keep the outside sky reflection on the other side of the same sheet.
    const textiles=!windowPane&&!!shader.uniforms.weaveScan
    if(textiles)cabinFabric(shader)
    const diffuse=apply(windowPane,partition,textiles)
    shader.fragmentShader=contactDecl+glossDecl+decl+shader.fragmentShader
      .replace('#include <lights_physical_pars_fragment>','#include <lights_physical_pars_fragment>'+fixtureDecl+flightDecl+stripsDecl)
      .replace('#include <transmission_fragment>',diffuse+'\n#include <transmission_fragment>')
  }
  key(state,id,meta){
    const s=this.stage
    if(!meta||!state.full||state.far||s.clip||s.pickInfo&&!s.seated&&!s.pickInfo.context||options.cabin===false)return null
    if(!s.seated&&id!=='19'&&!(s.motion&&s.motion.index>=1&&s.motion.index<=3)&&(s.live.position.z<1.6||s.live.position.z>12||Math.abs(s.live.position.y)>5.5))return null
    if(id==='19'&&meta[id])return id
    if((s.pickInfo?.lying||id==='46'||id==='47')&&s.live.position.z>=7.85&&s.live.position.x>5.6){
      const bed=s.night?'47':s.dusk?'bed25':s.clouds?'bed24':'46'
      if(meta[bed])return bed
    }
    const value=s.night?'27':s.dusk?'25':s.clouds?'24':'01'
    return meta[value]?value:'01'
  }
  set(key,info){
    const near=Promise.all([this.surface.set(key,this.stage.radiance.meta.surface),this.flight.set(key,this.stage)])
    if(key===this.current)return Promise.all([this.pending,near])
    this.current=key
    const u=this.u
    u.cabinOrigin.value.w=0
    u.stripsOrigin.value.w=u.glossOrigin.value.w=0
    u.strips.value?.dispose()
    u.strips.value=null
    u.cabinGloss.value?.dispose()
    u.cabinGloss.value=null
    u.cabinGrid.value?.dispose()
    u.cabinGrid.value=null
    if(!key)return this.pending=near
    const field=info[key]
    const metadata=this.stage.radiance.meta.reflection
    const job=Promise.all([load(key,field,this.small),readGloss(key,metadata,this.stage),
      readStrips(key,this.stage.radiance.meta.luminaires,this.stage)]).then(([tex,install,lighting])=>{
      if(this.pending!==job)return
      u.cabinOrigin.value.set(...field.origin,1)
      u.cabinScale.value.set(...field.size,1/field.step)
      u.cabinGrid.value=tex
      install?.(u);lighting?.(u)
    })
    this.pending=job
    return Promise.all([job,near])
  }
}
