import {Matrix4} from 'three'
import {A} from './library.js'

// Follow the actual installed duct, including the flex tracks on departure.
// A standalone rotor, a removed nacelle or a sectional intake has no aperture.
function frames(stage){
  const axes=Array.from({length:4},()=>new Matrix4())
  const fitted=[],cowls=[]
  let model
  function refresh(){
    if(stage.model===model)return
    model=stage.model
    fitted.length=cowls.length=0
    for(const obj of model?.children||[]){
      const ids=obj.userData.ids
      if(!ids)continue
      const first=A.items[ids[0]].name
      if(/^E[1-4] +02 +Fan cowls •/.test(first)){
        for(const id of ids)cowls[+A.items[id].name[1]-1]=obj
      }
      if(!/^E[1-4] +01 +Intake •/.test(first))continue
      for(let i=0;i<ids.length;i++){
        const slot=+A.items[ids[i]].name[1]-1
        const local=new Matrix4()
        if(obj.isInstancedMesh)obj.getMatrixAt(i,local)
        fitted[slot]={obj,local}
      }
    }
  }
  return {get value(){
    refresh()
    const doors=(stage.motion?.airframe?.gates||stage.workshop)?.values
    const off=stage.clip||stage.pickInfo&&!stage.pickInfo.context||stage.assembly?.p>0
    for(let i=0;i<4;i++){
      const frame=axes[i],entry=fitted[i]
      if(!off&&entry?.obj.visible){
        frame.multiplyMatrices(entry.obj.matrixWorld,entry.local)
        // The inlet ring stays on the fan case when its outer fairing
        // is removed. Only a fitted skin encloses the bypass duct.
        // Use the two spare affine entries for the fan and aft halves.
        const shut=cowls[i]?.visible?1:0
        frame.elements[3]=doors?1-doors[8+2*i]:shut
        frame.elements[7]=doors?1-doors[9+2*i]:shut
        if(window.LIGHT_TUNE?.openCowl===false)frame.elements[3]=frame.elements[7]=1
      }else frame.elements[15]=0
    }
    return axes
  }}
}

const aperture=`
uniform mat4 ductFrames[4];
uniform float sunRadius;

// Signed angular clearance convolved with the projected GGX lobe.
float clearCone(float delta,float spread){
  return .5+.5*delta*inversesqrt(delta*delta+spread*spread+.000001);
}

// The annular cold duct and hot primary nozzle are both open aft. A
// reflected ray must clear both walls of its outlet and the core or plug
// between here and the rim. Use the actual cone and bypass exit stations.
float outletSky(vec3 p,vec3 ray,vec4 outlet,float spread){
  float t=outlet.x;
  vec2 hit=p.yz*ray.x+t*ray.yz;
  float r=length(hit);
  float limit=min(ray.x*outlet.z-r,r-ray.x*outlet.y);
  float projected=spread*length(vec2(t,outlet.z));
  float a=clearCone(limit,projected);
  // Directions that appear to clear the far side of the rim may pass
  // through the plug. Test the closest point on that segment as well.
  float u=clamp(-dot(p.yz,ray.yz)/max(dot(ray.yz,ray.yz),.00001),0.,t/max(.002,ray.x));
  float throat=length(p.yz+ray.yz*u)-outlet.y;
  a*=clearCone(throat+.006,max(.001,u*spread));
  return a*clearCone(ray.x,spread);
}

// Evaluate the swept profile only once for all the light directions.
// Values are blade span, signed distance behind the leading edge and
// tangential clearance to the next blade at the leading-edge plane.
vec3 airfoil(vec3 p){
  float r=length(p.yz);
  float t=clamp((r-.403)/1.072,0.,1.);
  float k=sin(3.141593*t);
  float edge=1.433+.085*k-.047*sin(6.283185*t)+.024*t;
  float chord=.495*(1.-.39*t+.097*k);
  float u=clamp((p.x-edge)/chord,0.,1.);
  float bend=(.257+.081*t+.029*k)*u+.056*(1.-.35*t)*sin(3.141593*u);
  return vec3(t,p.x-edge,(.261799-bend)*r);
}

float inletSky(vec3 p,vec3 blade,vec3 ray,float spread){
  // The upper lip leads the lower rim by .386 m. The 1.54 m throat
  // is .038 m above the fan axis. Intersect the inclined mouth plane.
  vec2 q=p.yz-vec2(0.,.038);
  float h=max(.01,p.x-.30+.125*q.y);
  float a=-ray.x-.125*ray.z;
  float aperture=1.54*a-length(q*a+ray.yz*h);
  float open=clearCone(aperture,spread*length(vec2(h,1.54)));
  float r=length(p.yz);
  if(r>.41&&p.x>.75){
    // Rim of the rotating cone blocks rays crossing the hub.
    float travel=clamp(-dot(p.yz,ray.yz)/max(.001,dot(ray.yz,ray.yz)),0.,2.);
    float x=p.x+travel*ray.x;
    float hub=clamp(.515*(x-.62),-.10,.43);
    open*=clearCone(length(p.yz+travel*ray.yz)-hub,spread*travel);
  }
  if(p.x>1.405&&r>.4&&r<1.478){
    // Sweep, chord, twist and camber of the 24 LP airfoils in machinery.stage.
    // Measured from the blade on which the ray originates, so the aperture
    // turns with that blade, independent of the rotor's instantaneous phase.
    float across=dot(ray.yz,vec2(-p.z,p.y))/r;
    float travel=max(.003,blade.y);
    float limit=-ray.x*blade.z-across*travel;
    open*=clearCone(limit,spread*length(vec2(travel,blade.z)));
  }
  return open;
}
`

const setup=`
  // Port/starboard, then inboard/outboard. The mid-span boundary lies
  // halfway between the two installed engine stations on each wing.
  int pod=vSurface.y<0. ? (vSurface.y< -20.?0:1) : (vSurface.y<20.?2:3);
  mat4 duct=ductFrames[pod];
  vec3 fp=(vSurface-duct[3].xyz)*mat3(duct);
  fp.z+=.038;
  float cover=0.;
  float well=0.;
  vec3 blade=vec3(0.);
  vec4 outlet=vec4(0.);
  if(duct[3].w>.5&&fp.x>2.12&&fp.x<6.95){
    float r=length(fp.yz);
    if(fp.x>5.37&&r<.842){
      float shell=mix(.82,.774,smoothstep(6.13,6.95,fp.x));
      outlet=vec4(6.95-fp.x,.592,.775,(1.-smoothstep(shell,shell+.026,r))*smoothstep(5.37,5.77,fp.x));
    }else if(fp.x<6.20&&r<1.576){
      float shell=mix(duct[0].w,duct[1].w,smoothstep(3.76,3.86,fp.x));
      outlet=vec4(6.20-fp.x,1.034,1.561,(1.-smoothstep(1.558,1.58,r))*smoothstep(2.12,2.52,fp.x)*shell);
    }
  }
  if(duct[3].w>.5&&fp.x>-.04&&fp.x<2.8){
    float radius=length(fp.yz-vec2(0.,.038*(1.-smoothstep(.22,1.70,fp.x))));
    cover=(1.-smoothstep(1.532,1.648,radius))*(1.-smoothstep(2.42,2.8,fp.x));
    if(cover>0.){
      well=smoothstep(.22,1.58,fp.x+.125*fp.z);
      blade=airfoil(fp);
    }
  }
`

const reflections=`
  if(outlet.w>0.){
    vec3 incoming=vec3(vec4(-geometryViewDir,0.)*viewMatrix);
    vec3 ray=reflect(incoming,worldN)*mat3(duct);
    float cone=1.32*material.roughness*material.roughness;
    float escape=outletSky(fp,ray,outlet,cone);
    float gap=outlet.z-outlet.y;
    float end=gap/sqrt(gap*gap+outlet.x*outlet.x);
    float bounce=.009+.092*pow(end,3.);
    // An axial sightline crosses several vane rows before it sees the
    // intake. Only a narrow solid angle reaches the deepest guide vanes.
    float orientation=mix(.05,1.,smoothstep(.59,.92,fp.x/6.2));
    float access=mix(1.,mix(bounce,orientation,escape),outlet.w);
    reflectedLight.indirectSpecular*=access;
    reflectedLight.directSpecular*=mix(1.,orientation,outlet.w);
    reflectedLight.indirectDiffuse*=mix(1.,.017+.54*end*end*end,outlet.w);
    #ifdef USE_CLEARCOAT
      clearcoatSpecularIndirect*=access;
    #endif
  }
  if(cover>0.){
    vec3 incoming=vec3(vec4(-geometryViewDir,0.)*viewMatrix);
    vec3 ray=reflect(incoming,worldN)*mat3(duct);
    float cone=1.65*material.roughness*material.roughness;
    float through=inletSky(fp,blade,ray,cone);
    float r=length(fp.yz);
    float t=blade.x;
    float throat=smoothstep(.35,.46,r);
    float depth=max(0.,blade.y);
    float wall=smoothstep(1.472,1.486,r);
    float fan=throat*(1.-wall)*smoothstep(1.31,1.41,fp.x);
    // The widening blade pitch lets aperture light penetrate further at the tip.
    float reach=exp(-2.95*depth/(.105+.261799*r));
    float coneLight=mix(1.,.51,smoothstep(.67,1.54,fp.x));
    float sky=mix(coneLight,mix(1.,.40,well),throat);
    sky=mix(sky,.44*reach,fan);
    float viewFactor=mix(.74,.32,well)*mix(1.,.45,smoothstep(1.25,1.6,fp.x));
    viewFactor=mix(viewFactor,(.17+.78*t)*reach,fan);
    vec3 apertureLight=iblIrradiance*RECIPROCAL_PI;
    #if defined(USE_ENVMAP) && defined(ENVMAP_TYPE_CUBE_UV)
      // Radiance on the facing blade. Its pressure surface is approximately
      // parallel to the receiver and sees the opposite side of the opening.
      vec3 axis=mat3(viewMatrix)*mat3(duct)*normalize(vec3(max(.45,fp.x),fp.yz));
      vec3 source=normalize(-geometryNormal-1.42*axis);
      vec3 fromBlade=getIBLIrradiance(source)*RECIPROCAL_PI;
      apertureLight=mix(apertureLight,fromBlade,.94*fan);
    #endif
    vec3 bounced=apertureLight*mix(vec3(.18,.19,.21),vec3(.38,.425,.49),fan)*viewFactor;
    vec3 brdf=EnvironmentBRDF(geometryNormal,geometryViewDir,material.specularColor,material.specularF90,material.roughness);
    // The local environment substitutes the first reflected surface on
    // blocked paths. Use the actual substrate and preserve specular colour.
    // An aperture test has already resolved visibility on escaping paths.
    // Avoid counting the global ambient access a second time.
    vec3 escaped=reflectedLight.indirectSpecular/max(.26,specularAccess);
    vec3 spec=mix(brdf*bounced,escaped,through);
    reflectedLight.indirectSpecular=mix(reflectedLight.indirectSpecular,spec,cover);
    reflectedLight.indirectDiffuse*=mix(1.,sky,cover);
    #ifdef USE_CLEARCOAT
      clearcoatSpecularIndirect*=mix(1.,mix(.05,1.,through),cover);
    #endif
  }
`

export function inlet(shader,light){
  shader.uniforms.ductFrames=light.ductFrames??=frames(light.stage)
  shader.uniforms.sunRadius={get value(){return .5*(light.current?.profile.sun?.angle??.024)}}
  shader.fragmentShader=aperture+shader.fragmentShader
    .replace('vec3 geometryPosition =',setup+'\nvec3 geometryPosition =')
    .replace('getDirectionalLightInfo( directionalLight, directLight );',`
      getDirectionalLightInfo( directionalLight, directLight );
      if(outlet.w>0.)directLight.color*=mix(1.,outletSky(fp,directLight.direction*mat3(viewMatrix)*mat3(duct),outlet,sunRadius),outlet.w);
      if(cover>0.)directLight.color*=mix(1.,inletSky(fp,blade,directLight.direction*mat3(viewMatrix)*mat3(duct),sunRadius),cover);
    `)
    .replace('rectAreaLight = rectAreaLights[ i ];',`
      rectAreaLight = rectAreaLights[ i ];
      if(cover>0.||outlet.w>0.){
        vec3 delta=rectAreaLight.position-geometryPosition;
        vec3 extent=cross(rectAreaLight.halfWidth,rectAreaLight.halfHeight);
        float area=4.*abs(dot(extent,normalize(delta)));
        float spread=sqrt(area*RECIPROCAL_PI)/max(.01,length(delta));
        if(outlet.w>0.)rectAreaLight.color*=mix(1.,outletSky(fp,normalize(delta)*mat3(viewMatrix)*mat3(duct),outlet,spread),outlet.w);
        if(cover>0.)rectAreaLight.color*=mix(1.,inletSky(fp,blade,normalize(delta)*mat3(viewMatrix)*mat3(duct),spread),cover);
      }
    `)
    .replace('vec3 totalDiffuse =',reflections+'\nvec3 totalDiffuse =')
}
