// Follow a surface in its own moving coordinate frame. Neighboring
// hydraulic stays can share a projection column but never a light sample.
import * as T from 'three'
import {A,block} from './library.js'
import {unbase64} from './decode.js'
import {unpackAsync} from './transfer.js'
import {emptyIndex} from './casing.js'
import {Rail} from './flight-path.js'
import {surfaceGrid,surfaceTaps} from './inspect-light.js'

const options=window.LIGHT_TUNE||{}
const material=surfaceGrid+`
  centroid varying vec3 vHome;
  uniform int travelLink;
  uniform vec4 travelMix,travelStyle;
  uniform vec3 travelSun,travelPower;
  vec4 timingSample(int at,int k){
    uvec4 samplePair=studyRow(at+(1+(k>>1))*studyGrid.w);
    return studyFlux((k&1)==0?samplePair.xy:samplePair.zw);
  }
  struct TravelHit{vec4 light;float fit;};
  TravelHit carriage(vec3 p,vec3 face){
    TravelHit result;
    result.light=vec4(0.);
    result.fit=0.;
    ${surfaceTaps}
      if(hit.z!=uint(travelLink))continue;
      vec4 a=timingSample(index,int(travelMix.x));
      vec4 b=timingSample(index,int(travelMix.y));
      result.light+=mix(a,b,travelMix.z)*weight;
      result.fit+=weight;
    }
    result.light/=max(.0001,result.fit);
    result.fit=smoothstep(.02,.84,result.fit)*travelMix.w;
    return result;
  }
`

const replace=`
  vec3 homeNormal=normalize(cross(dFdx(vHome),dFdy(vHome)));
  TravelHit leg=carriage(vHome,homeNormal);
  if(leg.fit>0.){
    vec3 incoming=leg.light.rgb*travelStyle.x;
    vec3 materialResponse=EnvironmentBRDF(geometryNormal,geometryViewDir,material.specularColor,material.specularF90,material.roughness);
    vec3 sun=travelPower*(leg.light.w*max(0.,dot(worldN,travelSun))*RECIPROCAL_PI);
    float hit=leg.fit;
    reflectedLight.indirectDiffuse=mix(reflectedLight.indirectDiffuse,material.diffuseColor*incoming,hit);
    reflectedLight.directDiffuse=mix(reflectedLight.directDiffuse,material.diffuseColor*sun,hit);
    reflectedLight.directSpecular*=mix(1.,leg.light.w,hit);
    reflectedLight.indirectSpecular=mix(reflectedLight.indirectSpecular,materialResponse*incoming*travelStyle.y,
      hit*travelStyle.z);
    #ifdef USE_CLEARCOAT
      float facing=saturate(dot(geometryClearcoatNormal,geometryViewDir));
      vec3 coat=F_Schlick(material.clearcoatF0,material.clearcoatF90,facing);
      clearcoatSpecularIndirect=mix(clearcoatSpecularIndirect,coat*incoming,hit*travelStyle.z);
      clearcoatSpecularDirect*=mix(1.,leg.light.w,hit);
    #endif
  }
`

export class TravelLight{
  constructor(stage){
    this.stage=stage
    this.mix=new T.Vector4()
    this.uniforms={
      studyMap:{value:emptyIndex},studyOrigin:{value:new T.Vector4()},studyGrid:{value:new T.Vector4()},
      travelSun:{value:new T.Vector3()},travelPower:{value:new T.Vector3()},
      travelMix:{value:this.mix},travelStyle:{value:new T.Vector4(options.legGain??1,options.legGloss??1.19,options.legMix??.91,0)}
    }
  }
  install(shader,tag){
    Object.assign(shader.uniforms,this.uniforms,{
      travelLink:{value:tag},travelHome:{value:this.matrices[tag]}
    })
    shader.vertexShader='centroid varying vec3 vHome; uniform mat4 travelHome; uniform int travelLink;\n'+shader.vertexShader
      .replace('#include <project_vertex>',`
        vHome=travelLink==0?vSurface:(travelHome*vec4(transformed,1.)).xyz;
        #include <project_vertex>`)
    shader.fragmentShader=material+shader.fragmentShader
      .replace('vec3 totalDiffuse =',replace+'\nvec3 totalDiffuse =')
  }
  set(key,meta){
    const info=meta.travelLight
    const enabled=info&&options.gearLight!==false&&(key==='43'||key==='50')
    if(!enabled){
      const {studyMap,studyGrid}=this.uniforms
      if(studyMap.value!==emptyIndex)studyMap.value.dispose()
      studyMap.value=emptyIndex
      studyGrid.value.set(0,0,0,0)
      this.task=null
      this.active=false
      return
    }
    if(this.task)return this.task
    const {frames,reference,n,rate,origin,countBytes,grid}=info
    const [x,y,z]=grid,columns=x*y+y*z+z*x
    const limit=this.stage.renderer.capabilities.maxTextureSize
    const w=Math.min(limit,4096)
    const rows=Math.ceil((columns+(1+Math.ceil(frames.length/2))*n)/w)
    if(rows>limit)return
    const u=this.uniforms,sun=meta.stages[key].sun
    u.travelSun.value.fromArray(sun.z)
    u.travelPower.value.fromArray(sun.rgb).multiplyScalar(sun.power)
    u.studyOrigin.value.set(...origin,rate)
    u.studyGrid.value.set(...grid,n)
    this.frames=frames
    this.matrices??=[new T.Matrix4(),...A.travel.tracks.map(tr=>{
      const rail=new Rail(tr)
      rail.sample((reference-1)/(A.travel.frames-1))
      return rail.matrix
    })]
    const task=block('travel-light').then(b=>unpackAsync(unbase64(b),0,'travel',[columns,n,w,frames.length,countBytes]))
      .then(data=>{
        if(this.task!==task)return
        const texture=new T.DataTexture(data,w,rows,T.RGBAIntegerFormat,T.UnsignedShortType)
        texture.internalFormat='RGBA16UI'
        texture.magFilter=texture.minFilter=T.NearestFilter
        texture.needsUpdate=true
        u.studyMap.value=texture
        this.active=true
      }).catch(e=>{if(this.task===task){this.task=null;this.active=false;throw e}})
    this.task=task
    return task
  }
  update(){
    if(!this.active)return
    const stage=this.stage
    const f=stage.travel?.frame??(1+(stage.departure?.gear??0)*(A.travel.frames-1))
    let i=0
    const a=this.frames
    while(i+2<a.length&&f>a[i+1])i++
    this.mix.set(i,i+1,T.MathUtils.clamp((f-a[i])/(a[i+1]-a[i]),0,1),options.legFit??1)
  }
}
