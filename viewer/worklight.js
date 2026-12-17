// Open-bay surface measurements complement the lower resolution fields
// attached to the hinges. Keep a single near field resident. The broad
// solution stays active behind the camera and through a moving panel.
import * as T from 'three'
import {platformShader} from './plinth.js'
import {applyScatter} from './scatter.js'
import {measureDirections} from './casing.js'
import {detailShader,lobe,inspectField,studyBindings} from './inspect-light.js'

// The directional visibility measurement for an open door sees sky
// above and the shadowed apron below. Undo the studio's X offset here.
// Use the spatial mean of the unresolved grain and concrete colour.
const apronShader=`
  uniform sampler2D boardingAmbient,boardingSun;
  uniform vec3 apronDirect;
  vec3 platformLight(vec2 p,vec3 ray){
    vec3 incoming=texture2D(boardingAmbient,(p-vec2(1.,0.))/160.+.5).rgb*2.;
    float direct=texture2D(boardingSun,(p-vec2(6.,0.))/96.+.5).r;
    return (incoming+direct*apronDirect)*vec3(.216,.210,.201);
  }
`
const options=window.LIGHT_TUNE||{}
const zones={gear:0,nose:1,tail:3,e1:4,e2:5,e3:6,e4:7}
const origin=new T.Vector3(),limit=new T.Vector3(),bounds=new T.Box3()
const {smoothstep}=T.MathUtils

export class WorkLight{
  constructor(stage){
    this.stage=stage
    this.limit=new T.Vector4()
    this.key=null
    this.task=Promise.resolve()
  }
  get fields(){return this.stage.radiance.meta.studies}
  nearest(eye){
    let chosen=null,least=Infinity,other=Infinity
    for(const k in zones){
      const key='48-'+k,meta=this.fields?.[key]
      if(!meta)continue
      origin.fromArray(meta.origin)
      limit.fromArray(meta.grid).multiplyScalar(1/meta.rate).add(origin)
      const d=bounds.set(origin,limit).distanceToPoint(eye)
      if(d<least){other=least;least=d;chosen=key}
      else other=Math.min(other,d)
    }
    this.strength=(1-smoothstep(least,7,12))*smoothstep(other-least,0,2.4)
    return least<13?chosen:null
  }
  focus(eye){
    if(!this.detail||!this.key?.startsWith('48-'))return
    this.limit.x=this.nearest(eye)===this.key?this.strength:0
  }
  set(id){
    const key=id==='02'&&this.fields?.['02']&&options.turntable!==false?'02':
              id==='19'&&this.fields?.['19-doors']&&options.hatches!==false?'19-doors':
              id==='48'&&options.worklight!==false?this.nearest(this.stage.live.position):null
    if(key===this.key)return this.task
    this.key=key
    this.detail?.dispose()
    this.detail=null
    this.limit.x=0
    if(!key)return this.task=Promise.resolve()
    const field=this.fields[key]
    const task=inspectField(this.stage,key,field,key==='02'||key==='19-doors').then(detail=>{
      if(this.task!==task){detail?.dispose();return}
      this.detail=detail
      this.limit.set(0,field.sources,zones[key.slice(3)]??-1,0)
      this.focus(this.stage.live.position)
    }).catch(e=>{if(this.task===task){this.key=null;throw e}})
    this.task=task
    return task
  }
  // The boarding scene has fixed panels in the open position. They share
  // the same near-field sampler but also receive light through the cabin.
  hatch(shader,studio=false,angular=false,scatter=false){
    const o=(studio?options.studio:options.boarding)||{}
    Object.assign(shader.uniforms,studyBindings(this),{
      studyControls:{value:studio?new T.Vector4(o.fit??1,o.diffuse??.98,o.gloss??.68,o.angular??.48):new T.Vector4(options.hatchFit??1,options.hatchDiffuse??1,options.hatchGloss??.52,options.hatchAngular??.58)},
      studyGloss:{value:studio?new T.Vector4(o.scale??.92,1,o.eta??1.42,o.ao??.12):new T.Vector4(options.hatchScale??1,1,options.hatchEta??1.12,options.hatchAO??.14)}
    })
    shader.fragmentShader=detailShader+shader.fragmentShader
      .replace('#include <lights_physical_pars_fragment>','#include <lights_physical_pars_fragment>\n'+lobe)
      .replace('vec3 geometryPosition =',`
        vec3 panelFace=normalize(cross(dFdx(vSurface),dFdy(vSurface)));
        Detail panelSample=readStudy(vSurface,panelFace);
        mat3 panelFrame=studyTransform(normal,isOrthographic?vec3(0.,0.,1.):normalize(vViewPosition),material.roughness);
        vec3 geometryPosition =`)
      .replace('rectAreaLight = rectAreaLights[ i ];',`
        rectAreaLight = rectAreaLights[ i ];
        if(panelSample.reach>0.){
          float f=studyCoverage(panelSample.boxes[UNROLLED_LOOP_INDEX],rectAreaLight,geometryPosition,panelFrame);
          rectAreaLight.color*=mix(1.,pow(saturate(f),studyGloss.z),panelSample.reach);
        }`)
      .replace('vec3 totalDiffuse =',`
        if(panelSample.reach>0.){
          // Solar irradiance, sky, port lighting and reflected light are
          // contained in this measurement. Highlights follow the live eye.
          float amount=panelSample.reach;
          reflectedLight.directDiffuse*=1.-amount;
          reflectedLight.indirectDiffuse=mix(reflectedLight.indirectDiffuse,
            panelSample.irradiance.rgb*material.diffuseColor*studyControls.y,amount);
          vec3 observer=normalize(vec3(vec4(geometryViewDir,0.)*viewMatrix));
          vec3 ray=reflect(-observer,worldN);
          float gloss=material.roughness;
          vec3 gain=EnvironmentBRDF(worldN,observer,material.specularColor,material.specularF90,gloss);
          vec3 local=localLobe(panelSample,panelFace,ray,gloss)*gain*studyGloss.x;
          local*=mix(1.,specularAccess,studyGloss.w);
          float stay=1.-.84*smoothstep(.04,.62,panelSample.escape);
          reflectedLight.indirectSpecular=mix(reflectedLight.indirectSpecular,local,amount*studyControls.z*stay);
        }
        vec3 totalDiffuse =`)
    if(!angular)return
    measureDirections(shader,this,'panelSample')
    const rig=this.stage.radiance
    if(studio)Object.assign(shader.uniforms,rig.plinth.userData.reflection)
    else{
      const sun=rig.meta.stages['19'].sun
      const direct=new T.Vector3(...sun.rgb).multiplyScalar(sun.power*sun.z[2]/Math.PI)
      Object.assign(shader.uniforms,rig.floor.userData.reflection,{apronDirect:{value:direct}})
    }
    Object.assign(shader.uniforms,{
      platformFlux:{value:new T.Vector3(o.sun??1,o.loss??.56,o.scatter??1)},
      platformFit:{value:new T.Vector4(o.down??1,o.ambient??1,o.fill??.46,o.bearing??1)}
    })
    shader.fragmentShader=(studio?platformShader:apronShader)+'uniform vec4 platformFit; uniform vec3 platformFlux;\n'+shader.fragmentShader
      .replace('reflectedLight.directSpecular+=softbox.directSpecular;',`\n        float groundSun=mix(1.,panelSample.irradiance.w,panelSample.reach*platformFlux.x);\n        reflectedLight.directSpecular*=groundSun;\n        reflectedLight.directSpecular+=softbox.directSpecular;`)
      .replace('float stay=1.-.84',`
        // At a shallow viewing angle the metallic belly reflects the
        // particular piece of ground beneath it, including the shadow.
        vec3 outerLight=reflectedLight.indirectSpecular/max(.2,specularAccess);
        float blur=max(.04,gloss*gloss);
        float floorPart=1.-smoothstep(-2.*blur,.3*blur,ray.z);
        if(floorPart>0.){
          vec2 landing=vSurface.xy-vec2(35.,0.)+ray.xy*(vSurface.z+.004)/max(.025,-ray.z);
          vec3 plinth=platformLight(landing,normalize(vec3(-ray.xy,max(.02,-ray.z))));
          outerLight=mix(outerLight,plinth*gain,floorPart*platformFit.x);
        }
        vec3 resolved=panelSample.metal.rgb*gain*platformFit.z+outerLight*panelSample.metal.w*platformFit.y;
        float stay=1.-.84`)
      .replace('local,amount*studyControls.z*stay);',`local,amount*studyControls.z*stay);
        // As the reflection broadens it approaches the cosine-weighted
        // integral. The measured mean avoids bright sky leaks under a wing.
        vec3 broad=panelSample.incoming.rgb*gain*platformFlux.y;
        resolved=mix(resolved,broad,platformFlux.z*smoothstep(.33,.66,gloss));
        float measured=platformFit.w*amount;
        reflectedLight.indirectSpecular=mix(reflectedLight.indirectSpecular,resolved,measured);`)
    if(scatter)applyScatter(shader,this)
  }
  install(shader){
    Object.assign(shader.uniforms,studyBindings(this),{
      bayLimit:{value:this.limit},
      studyControls:{value:new T.Vector4(options.bayFit??1,options.bayDiffuse??1,options.bayGloss??.24,options.bayAngular??.55)},
      studyGloss:{value:new T.Vector4(options.bayScale??1.04,options.bayFixture??1,options.bayEta??1.19,options.bayAO??.04)}
    })
    shader.fragmentShader=`#define BAY_FINE
      uniform vec4 bayLimit;
    `+detailShader+shader.fragmentShader
      .replace('#include <lights_physical_pars_fragment>','#include <lights_physical_pars_fragment>\n'+lobe)
      .replace('if(serviceControl.x>.5){',`
        vec3 bayFace=normalize(cross(dFdx(vSurface),dFdy(vSurface)));
        if(serviceControl.x>.5){`)
      .replace('vec3 panelGloss=softbox.directSpecular*sqrt(sunAccess);',`
        vec3 panelGloss=softbox.directSpecular*sqrt(sunAccess);
        float atStop=smoothstep(.86,.999,u)*bayLimit.x*weight;
        bool same=(float(area)==bayLimit.z||area==2&&bayLimit.z==1.);
        Detail fine;
        fine.reach=0.;
        mat3 fit;
        if(same&&atStop>.0001){
          fine=readStudy(vSurface,bayFace);
          fine.reach*=atStop;
          if(fine.reach>0.){
            // The sun and extended sources are in the diffuse integral.
            // Specular energy keeps its own view-dependent response.
            // Allow for grazing light at the rim of the wing recess.
            // The pavement map used in the indirect integral is diffuse.
            float rim=area==0?wingBay*smoothstep(.35,2.25,vSurface.z):0.;
            float bounce=1.+rim*mix(.10,.51,sheltered);
            if(area==3)bounce=.965;
            reflectedLight.directDiffuse*=1.-fine.reach;
            reflectedLight.indirectDiffuse=mix(reflectedLight.indirectDiffuse,
              fine.irradiance.rgb*material.diffuseColor*(studyControls.y*bounce),fine.reach);
            vec3 local=localLobe(fine,bayFace,wi,r)*brdf*studyGloss.x;
            local*=mix(1.,specularAccess,area==3?.22:studyGloss.w);
            if(area==3)local*=.80;
            float stay=1.-.84*escaped*smoothstep(.025,.7,fine.escape);
            reflectedLight.indirectSpecular=mix(reflectedLight.indirectSpecular,local,
               fine.reach*(studyControls.z+(area==3?.43:0.))*stay);
            fit=studyTransform(geometryNormal,geometryViewDir,r);
          }
        }`)
      .replace('#if NUM_RECT_AREA_LIGHTS > 0 && defined(RE_Direct_RectArea)',`
        #if NUM_RECT_AREA_LIGHTS > 0 && defined(RE_Direct_RectArea)
          if(fine.reach>0.){
            ReflectedLight weighted=ReflectedLight(vec3(0.),vec3(0.),vec3(0.),vec3(0.));
            for(int j=0;j<2;j++){
              RectAreaLight panel=rectAreaLights[j];
              float vis=studyCoverage(fine.boxes[j],panel,geometryPosition,fit);
              panel.color*=pow(saturate(vis),studyGloss.z);
              RE_Direct_RectArea(panel,geometryPosition,geometryNormal,geometryViewDir,geometryClearcoatNormal,material,weighted);
            }
            vec3 prior=panelGloss*(1.-weight*(1.-field.first.w));
            reflectedLight.directSpecular=max(vec3(0.),reflectedLight.directSpecular+
              fine.reach*(weighted.directSpecular-prior));
          }`)
      .replace('if(intensity>.002){','if(intensity>.002||fine.reach>0.){')
      .replace('panel.color=serviceLamp[lamp+3].rgb*intensity;',`
          if(fine.reach>0.){
            float vis=studyCoverage(fine.boxes[2+k],panel,geometryPosition,fit);
            intensity=mix(intensity,pow(saturate(vis),studyGloss.z)*studyGloss.y,fine.reach);
          }
          panel.color=serviceLamp[lamp+3].rgb*intensity;`)
  }
}
