// Parked-aircraft sunlight and indirect specular response, in Z-up metres.
// All receivers use the existing exterior SH field and visibility attributes.
const declaration=`
uniform bool parkedUnderside;

// A piecewise linear fit through the lower silhouette in foils.WING.
float parkedWing(float y){
  return 1.96+.12*y+.20*max(y-3.1,0.)-.07*max(y-8.0,0.)
        -.092*max(y-11.75,0.)-.047*max(y-14.9,0.)-.03*max(y-20.,0.);
}
float parkedTrailingEdge(float y){
  return 35.95+.27*y+.132*max(0.,y-11.5);
}
const vec2 parkedSlope=vec2(-.436308,-.500196)/.747957;
float parkedRise(vec3 p){
  float dz=max(0.,parkedWing(abs(p.y))-p.z);
  return max(0.,parkedWing(abs(p.y+parkedSlope.y*dz))-p.z);
}
float apronSun(vec3 p){
  // Intersection of a ray towards the parked sun with the spanwise stations.
  vec2 hit=p.xy+parkedSlope*parkedRise(p);
  float y=abs(hit.y);
  float le=16.15+.847*y-.11*max(0.,y-14.);
  float te=parkedTrailingEdge(y);
  float wing=min(hit.x-le,te-hit.x);
  // The barrel cross-section from section.point, projected along the
  // afternoon sun, extends ±4.627 m from its widest waterline.
  float body=4.627-abs(p.y+parkedSlope.y*(6.51-p.z));
  return smoothstep(-.095,.095,max(body,wing));
}
`

export const solarShadow=`
#if defined(USE_SHADOWMAP) && NUM_DIR_LIGHT_SHADOWS > 0
// Orthographic light-space gradients in metres. Search for nearby
// occluders, project the angular radius of the solar disc onto their
// depths, then integrate visibility inside the corresponding penumbra.
uniform mat4 directionalShadowMatrix[NUM_DIR_LIGHT_SHADOWS];
uniform float shadowPhase;
float sunDisc(sampler2D depths,vec2 size,float intensity,float bias,float radius,vec4 coord,vec3 worldNormal){
  float pcf=getShadow(depths,size,intensity,bias,radius,coord);
  if(sunRadius<=0.)return pcf;
  vec3 q=coord.xyz/coord.w;
  q.z+=bias;
  mat4 m=directionalShadowMatrix[0];
  vec3 u=vec3(m[0].x,m[1].x,m[2].x);
  vec3 v=vec3(m[0].y,m[1].y,m[2].y);
  vec3 w=vec3(m[0].z,m[1].z,m[2].z);
  float scale=length(u),hz=length(w);
  float facing=-dot(worldNormal,w)/hz;
  float edge=min(min(q.x,q.y),min(1.-q.x,1.-q.y));
  float px=1./(scale*size.x);
  if(facing<=.004||edge<1./size.x||px>sunRadius*22.)return pcf;
  vec2 slope=vec2(dot(worldNormal,u),dot(worldNormal,v))/(scale*max(.18,facing));
  float local=max(.002,px*1.35);
  float center=(q.z-unpackRGBAToDepth(texture2D(depths,q.xy)))/hz;
  float sum=0.,count=0.;
  float phi=.79231251*shadowPhase;
  vec2 a=vec2(cos(phi),sin(phi));
  const mat2 rotor=mat2(-.73737,.67549,-.67549,-.73737);
  // A thin blocker should not merge into a much more distant shadow.
  if(center>local){
    sum=center*3.;count=3.;
  }
  for(int j=0;j<12;j++){
    float s=(float(j)+.5)/12.;
    float t=max(1.02*px,sunRadius*(.28+9.*s*s));
    vec2 shift=a*t;
    vec2 uv=q.xy+shift*scale;
    float distance=(q.z-unpackRGBAToDepth(texture2D(depths,uv)))/hz;
    float dz=distance+dot(shift,slope);
    if(dz>local&&distance*sunRadius>t*.56&&t*scale<edge){
      float weight=1./(1.+.15*distance);
      sum+=distance*weight;
      count+=weight;
    }
    a=rotor*a;
  }
  if(count<.01)return pcf;
  float r=min(sunRadius*sum/count,edge/scale);
  if(r<.8*px)return pcf;
  float light=0.;
  float spin=shadowPhase*2.39996323*31.;
  vec2 b=vec2(-sin(spin),cos(spin));
  float offset=fract(.5+shadowPhase*.41421356);
  for(int j=0;j<31;j++){
    vec2 shift=b*sqrt((float(j)+offset)/31.)*r;
    float z=q.z+(dot(shift,slope)-local)*hz;
    light+=texture2DCompare(depths,q.xy+scale*shift,z);
    b=rotor*b;
  }
  float blend=smoothstep(.8,1.8,r/px)*smoothstep(1.,2.,edge/(r*scale));
  return mix(pcf,mix(1.,light/31.,intensity),blend);
}
#endif
`

const apply=`
  if(parkedUnderside && exteriorBounds.w>.5 && vSurface.z<7.7 && vSurface.x>16. && vSurface.x<54.){
    vec3 site=vSurface;
    float span=abs(site.y);
    float core=smoothstep(17.,23.,site.x)*(1.-smoothstep(42.,48.,site.x))*(1.-smoothstep(7.25,8.5,span));
    float wing=smoothstep(3.,7.,span)*(1.-smoothstep(27.,33.,span))
      *smoothstep(16.+.80*span,21.+.80*span,site.x)*(1.-smoothstep(37.+.44*span,39.+.44*span,site.x));
    float wingZ=parkedWing(span);
    float envelope=max(core,wing)*(1.-smoothstep(wingZ+.28,wingZ+.66,site.z))
      *(1.-smoothstep(wingZ+.07,wingZ+.33,site.z)*smoothstep(-.4,.15,worldN.z));
    float gear=core*(1.-smoothstep(wingZ-.1,wingZ+.03,site.z));
    if(envelope>0.){
      // Catch occluders beyond the live directional shadow frustum.
      float shadow=1.-apronSun(site)*gear;
      reflectedLight.directDiffuse*=shadow;
      reflectedLight.directSpecular*=shadow;
      // Evaluate the reflected lobe at the same probe as the diffuse term.
      // Undo the SH sampler's directional offset so that grazing rays never
      // reach through the skin or the opposite side of the wheel hub.
      vec3 outDir=normalize(vec3(vec4(geometryViewDir,0.)*viewMatrix));
      vec3 ray=reflect(-outDir,worldN);
      vec3 lobe=normalize(mix(ray,worldN,material.roughness*material.roughness));
      vec3 base=iblIrradiance*RECIPROCAL_PI;
      vec3 local=exteriorBounce(site+(worldN-lobe)*(.98/exteriorStart.w),lobe,base);
      vec3 brdf=EnvironmentBRDF(geometryNormal,geometryViewDir,material.specularColor,material.specularF90,material.roughness);
      // highlift.TRACKS. The interpolated access right under the wing has
      // the depth of a seam across a whole strip of paint. Retain the joint
      // shadow here and let the field light the curved faces of each cover.
      float station=clamp(round((span-9.45)/4.15),0.,4.);
      float offset=abs(span-(9.45+station*4.15));
      float side=(1.-smoothstep(.55,.68,offset))*smoothstep(24.+.55*span,25.+.55*span,site.x);
      float canoe=wing*side*(1.-smoothstep(wingZ+.20,wingZ+.36,site.z));
      float shelter=1.-smoothstep(-.08,.34,site.x-parkedTrailingEdge(span));
      float joint=1.-.15*smoothstep(.03,.78,worldN.z)*shelter;
      // The ground and structure are already in the field. Relax the second
      // application of vertex occlusion and compensate for low-order filtering.
      float visibility=mix(specularAccess,1.,core*.46);
      float diffuse=mix(ambient,1.,core*.46);
      visibility=mix(visibility,.86*joint,canoe);
      diffuse=mix(diffuse,joint*1.13,canoe);
      // The clear aperture grows between the sides of the belly fairing
      // and the outboard wheel truck. Broad lobes retain more apron fill.
      float opening=smoothstep(3.,6.,span);
      float broad=smoothstep(.42,.63,material.roughness);
      diffuse*=1.+.12*opening*core;
      local*=1.+core*mix(.16+.13*broad,.44,opening);

      // SH interpolation at the top of a fairing can reach into an empty
      // cell. Limit only the upward-facing recess under the trailing edge.
      float leaked=canoe*shelter*smoothstep(.01,.56,worldN.z);
      reflectedLight.indirectDiffuse*=mix(1.,diffuse/ambient,envelope*(1.-shellCoverage));
      reflectedLight.indirectDiffuse=mix(reflectedLight.indirectDiffuse,
        min(reflectedLight.indirectDiffuse,material.diffuseColor*.18),leaked*(1.-shellCoverage));
      local=mix(local,min(local,vec3(.20)),leaked);
      reflectedLight.indirectSpecular=mix(reflectedLight.indirectSpecular,brdf*local*visibility,envelope);
      #ifdef USE_CLEARCOAT
        float facing=clamp(dot(geometryClearcoatNormal,geometryViewDir),0.,1.);
        vec3 coat=F_Schlick(material.clearcoatF0,material.clearcoatF90,facing);
        clearcoatSpecularIndirect=mix(clearcoatSpecularIndirect,local*coat*visibility,envelope);
        clearcoatSpecularDirect*=shadow;
      #endif
    }
  }
`
export class Underbody {
  constructor(stage){this.enabled={value:false};this.stage=stage}
  set(id){this.enabled.value=id==='01'||id==='22'||id==='19'}
  install(shader){
    shader.uniforms.parkedUnderside=this.enabled
    shader.uniforms.shadowPhase=this.stage.finish?.u.stratum??{value:0}
    shader.fragmentShader=declaration+shader.fragmentShader
      .replace('#include <shadowmap_pars_fragment>',chunk=>chunk+solarShadow)
      .replace(/getShadow\( directionalShadowMap([^;]+?vDirectionalShadowCoord\[ i \]) \)/,
        'sunDisc( directionalShadowMap$1,normalize(vec3(vec4(geometryNormal,0.)*viewMatrix)))')
      .replace('vec3 totalDiffuse =',apply+'\nvec3 totalDiffuse =')
  }
}
