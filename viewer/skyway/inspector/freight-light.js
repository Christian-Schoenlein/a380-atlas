// The normal radiance field was baked with every LD3 and bag in place.
// Once the load is removed, light the exposed surfaces from the ceiling
// pairs in each section. Compute direct falloff and a broadened reflection
// of the lamp face separately, preserving the existing material finishes.
const lamps=`
  uniform bool emptyHold;
  vec2 bayLight(vec3 p,vec3 n,vec3 ray,float roughness){
    bool fwd=p.x<25.,bulk=p.x>49.60,throat=p.x<41.40&&!fwd;
    float start=fwd?6.50:throat?31.70:bulk?49.60:41.40;
    float end=fwd?16.35:throat?41.40:bulk?52.40:49.60;
    float count=bulk?3.:throat||fwd?6.:5.;
    float pitch=(end-start)/count;
    float breadth=throat?.801:bulk?1.06:1.602;
    float lampPower=throat?.145:bulk?.125:.30;
    float floorZ=bulk?3.245+.172*(p.x-49.60):fwd?3.138:3.168;
    float walls=throat?1.27:bulk?1.96:2.28;
    float head=min(max(p.z-floorZ,0.),max(4.94-p.z,0.));
    float edgeY=(1.-abs(n.y))*max(0.,1.-abs(walls-abs(p.y))*1.9);
    float edgeX=(1.-abs(n.x))*max(0.,1.-min(p.x-start,end-p.x)*2.8);
    float edgeZ=(1.-abs(n.z))*max(0.,1.-head*3.1);
    float trim=1.-.37*edgeY-.29*edgeX-.48*edgeZ;
    float indirect=(.078+.022*n.z)*max(.23,trim);
    float energy=0.;
    float glint=0.;
    float nearest=floor((p.x-start)/pitch+.25);
    for(int i=-2;i<=2;++i){
      float row=nearest+float(i);
      if(row<0.||row>=count)continue;
      float x=start+pitch*(row+.25);
      for(int j=0;j<2;++j){
        vec3 delta=vec3(x,j==0?-breadth:breadth,4.90)-p;
        float d2=dot(delta,delta)+.055;
        vec3 l=delta*inversesqrt(d2);
        float incidence=max(0.,dot(n,l));
        float illumination=lampPower*(.08+.92*max(0.,l.z))*incidence;
        energy+=illumination/d2;
        vec3 hit=ray*max(.0,dot(ray,delta))-delta;
        hit.xy-=clamp(hit.xy,vec2(-.28,-.06),vec2(.28,.06));
        float blur=.002+roughness*roughness*roughness*roughness*d2;
        float shape=blur/(dot(hit,hit)+blur);
        glint+=illumination*shape*shape/(blur+.033);
      }
    }
    return vec2(indirect+energy*mix(.57,1.,clamp(trim,.0,1.)),indirect+.29*energy+3.1*glint);
  }
`
const empty=`
  if(emptyHold){
    vec3 wo=normalize(cameraPosition-vSurface);
    vec3 ray=reflect(-wo,worldN);
    vec2 power=bayLight(vSurface,worldN,ray,material.roughness);
    vec3 lamp=vec3(.985,.965,.93);
    vec3 fr=EnvironmentBRDF(worldN,wo,material.specularColor,material.specularF90,material.roughness);
    totalDiffuse=material.diffuseColor*lamp*power.x;
    totalSpecular=fr*lamp*power.y;
    #ifdef USE_CLEARCOAT
      clearcoatSpecularDirect=vec3(0.);
      clearcoatSpecularIndirect=vec3(0.);
    #endif
  }
  #include <transmission_fragment>
`

export function holdLighting(material,stage){
  const active=stage.emptyBay??={value:false}
  const install=material.onBeforeCompile
  material.onBeforeCompile=shader=>{
    install(shader)
    shader.uniforms.emptyHold=active
    shader.fragmentShader=lamps+shader.fragmentShader.replace('#include <transmission_fragment>',empty)
  }
}
