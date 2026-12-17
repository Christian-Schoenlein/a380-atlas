import * as T from 'three'
import {inlet} from './inlet.js'

// Files are ordered by the compressed byte offsets of their meshes. An
// instanced object shares its local visibility and one in-situ measurement.
export function locate(meshes){
  const files=new Map()
  for(const m of meshes)for(const level of ['l','h']){
    const ref=m[level+'f']
    if(!ref)continue
    if(!files.has(ref[0]))files.set(ref[0],[])
    files.get(ref[0]).push({m,level,offset:ref[1]})
  }
  for(const list of files.values()){
    let p=0
    for(const {m,level} of list.sort((a,b)=>a.offset-b.offset)){
      m[level+'vis']=p
      for(const prim of m[level])p+=2*prim[2]
    }
  }
}

export function access(shader,light,features,block){
  Object.assign(shader.uniforms,light.u)
  const bounce=features.includes('b')
  const outside=!features.includes('c')
  if(bounce)light.bounce.install(shader)
  else shader.fragmentShader=`
    const vec4 exteriorBounds=vec4(0.);
    vec3 exteriorBounce(vec3 p,vec3 n,vec3 e){return e;}
  `+shader.fragmentShader
  const io='centroid varying vec2 vAccess; centroid varying vec3 vSurface;\n'
  shader.vertexShader=io+'attribute vec2 access;\n'+shader.vertexShader.replace(
    '#include <project_vertex>',`
      vAccess=access;
      vec4 site=vec4(transformed,1.);
      #ifdef USE_INSTANCING
        site=instanceMatrix*site;
      #endif
      vSurface=(modelMatrix*site).xyz;
      #include <project_vertex>`)
  // Under an intact roof the indoor field can completely replace the
  // sky, shadow and studio lamp calculations. Keep both at openings.
  const partition=features.includes('i')
  const accessValues=`
      vec3 worldN=normalize(vec3(vec4(normal,0.)*viewMatrix));
      float v=clamp(mix(vAccess.r,vAccess.g,closed),0.,1.);
      float ambient=mix(1.,.17+.83*pow(v,1.22),occlusion);
      float specularAccess=mix(1.,.055+.945*pow(v,.92),occlusion);
  `
  shader.fragmentShader=io+'uniform float closed,occlusion; uniform bool transferLamp;\n'+shader.fragmentShader
    .replace('#include <lights_fragment_begin>',`
      ${partition?`${accessValues}
      bool skipOuter=false;
      CabinSample room;
      if(cabinPart>.5&&cabinOrigin.w>.5){
        room=interiorAt(vSurface+worldN*(cabinBias/cabinScale.w));
        skipOuter=room.weight==1.&&entryCount==0;
      }
      vec3 geometryNormal=normal;
      vec3 geometryViewDir=isOrthographic?vec3(0.,0.,1.):normalize(vViewPosition);
      vec3 geometryClearcoatNormal=normal;
      if(!skipOuter){`:''}
      ReflectedLight softbox=ReflectedLight(vec3(0.),vec3(0.),vec3(0.),vec3(0.));
      ReflectedLight portable=softbox;
      ${T.ShaderChunk.lights_fragment_begin.replace(/RE_Direct_RectArea\([^;]+;/,call=>
        // The large rectangles are included in the diffuse transfer bake.
        // Keep portable lamps on the live lighting path, including the
        // small transfer lamp in the aft freight doorway.
        '#if UNROLLED_LOOP_INDEX < 2\n'+call.replace('reflectedLight','softbox')+
        '\n#else\n'+call.replace('reflectedLight','portable')+'\n#endif')}
      if(transferLamp&&exteriorBounds.w>.5){
        reflectedLight.directDiffuse+=portable.directDiffuse;
        reflectedLight.directSpecular+=portable.directSpecular;
      }else{
        softbox.directDiffuse+=portable.directDiffuse;
        softbox.directSpecular+=portable.directSpecular;
      }
    `)
    .replace('#include <aomap_fragment>',`
      ${partition?'':accessValues}
      float sunAccess=mix(1.,.26+.74*sqrt(v),occlusion);
      reflectedLight.directSpecular+=softbox.directSpecular;
      reflectedLight.indirectDiffuse+=softbox.directDiffuse;
      if(exteriorBounds.w>.5){
        vec3 irradiance=reflectedLight.indirectDiffuse/max(material.diffuseColor,vec3(.001));
        vec3 lit=exteriorBounce(vSurface,worldN,irradiance);
        reflectedLight.indirectDiffuse=lit*material.diffuseColor;
        ambient=mix(1.,ambient,.61);
      }
      reflectedLight.directDiffuse*=sunAccess;
      reflectedLight.indirectDiffuse*=ambient;
      reflectedLight.indirectSpecular*=specularAccess;
      reflectedLight.directSpecular*=sqrt(sunAccess);
      #ifdef USE_CLEARCOAT
        clearcoatSpecularIndirect*=specularAccess;
        clearcoatSpecularDirect*=sqrt(sunAccess);
      #endif
      #ifdef USE_SHEEN
        sheenSpecularIndirect*=ambient;
        sheenSpecularDirect*=sunAccess;
      #endif
      ${partition?' }else if(exteriorBounds.w>.5)ambient=mix(1.,ambient,.61);':''}
    `)
  if(features.includes('h'))light.outer.install(shader)
  else shader.fragmentShader='const float shellCoverage=0.;\n'+shader.fragmentShader
  if(outside||features.includes('s'))inlet(shader,light)
  if(features.includes('e'))light.exhibit.install(shader,block,features.includes('q'),features.includes('v'))
  if(features.includes('s'))light.service.install(shader,features.includes('j'))
  if(features.includes('u')||features.includes('o'))light.service.work.hatch(shader,features.includes('o'),features.includes('a'),features.includes('z'))
  if(bounce&&outside)light.underbody.install(shader)
}
