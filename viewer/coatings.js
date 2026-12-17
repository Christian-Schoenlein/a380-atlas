import * as T from 'three'
import {inflate,unbase64} from './decode.js'
const options=window.LIGHT_TUNE||{}

// Raw Cycles reflectance measurements at regularly spaced cosines. The two
// diffuse endpoints form a line. Metals need the midtone as well.
function materialTable(rows,standards){
  if(!standards)return new T.DataTexture(new Float32Array(rows.flat()),4,rows.length,T.RGBAFormat,T.FloatType)
  const {count,width,data}=standards
  const samples=width*count
  const buffer=inflate(unbase64(data))
  if(rows.length!==count||buffer.length!==samples*10)throw Error('Incorrect reflectance profiles')
  const stride=4+2*width
  const table=new Float32Array(stride*count*4)
  for(let i=0;i<count;++i){
    const row=i*4*stride
    table.set(rows[i],row)
    // Mip levels beyond the last yarn or grain octave still carry the
    // average pigment, including ramps clamped at white in the master.
    const a=rows[i]
    if(a[4]>0&&a[15]>a[11]){
      const f=T.MathUtils.clamp((.5-a[11])/(a[15]-a[11]),0,1)
      for(let j=0;j<3;j++)table[row+20+j]=T.MathUtils.lerp(a[8+j],a[12+j],f)
    }else table.set([1,1,1],row+20)
    const previous=new Uint16Array(5)
    for(let k=0;k<width;++k){
      const offset=row+16+8*k
      for(let c=0;c<5;++c){
        const index=i*width+k+2*c*samples
        previous[c]+=buffer[index]+(buffer[index+samples]<<8)
        table[offset+(c===4?7:c)]=previous[c]/65535
      }
    }
  }
  return new T.DataTexture(table,stride,count,T.RGBAFormat,T.FloatType)
}


// One table shares finish IDs with the original vertex pigment lookup.
// The noise volume and yarn scan are linear data. Filtering their mip levels
// in hardware avoids evaluating (or displaying) subpixel octaves.
export function setupCoatings(lib,metadata,standards,harness){
  if(!metadata)return
  const {rows,grain,size,cells,weave}=metadata
  const bytes=s=>Uint8Array.fromBase64?Uint8Array.fromBase64(s):Uint8Array.from(atob(s),x=>x.charCodeAt(0))
  const table=materialTable(rows,standards)
  lib.reflectance=!!standards
  table.needsUpdate=true
  const volume=new T.Data3DTexture(bytes(grain),size,size,size)
  const twill=bytes(weave),threads=new Uint8Array(256*256*2)
  const loom=harness&&options.braids!==false?bytes(harness.fibre):null
  lib.loom=loom?harness.links:null
  for(let i=0;i<twill.length;++i){
    threads[2*i]=twill[i]
    threads[2*i+1]=loom?loom[i]:255
  }
  const fabric=new T.DataTexture(threads,256,256,T.RGFormat)
  for(const t of [volume,fabric]){
    t.minFilter=T.LinearMipmapLinearFilter
    t.magFilter=T.LinearFilter
    t.wrapS=t.wrapT=t.wrapR=T.RepeatWrapping
    t.generateMipmaps=true
    t.needsUpdate=true
  }
  // Acrylic transmission is spectral. Draw its filter into the linear HDR
  // buffer first, then alpha-composite the dielectric response at the actual
  // incidence angle. Both calls share geometry and the same depth test.
  const transmission=rows.find((_,i)=>lib.table.image.data[i*12+3]<1)?.slice(4,7)
  if(transmission){
    lib.laminate=new T.MeshBasicMaterial({
      color:new T.Color().fromArray(transmission),toneMapped:false,side:T.DoubleSide,
      transparent:true,premultipliedAlpha:true,depthWrite:false,blending:T.MultiplyBlending
    })
    lib.laminate.forceSinglePass=true
  }
  lib.surfaceUniforms={
    surfaceTable:{value:table}, surfaceVolume:{value:volume},
    weaveScan:{value:fabric}, grainPeriod:{value:cells}
  }
}

export function harnessUV(lib,g,id,level,n){
  const payload=lib.loom?.[id+level]
  if(!payload)return false
  const pairs=new Uint16Array(unbase64(payload).buffer)
  const count=pairs.length/3,uvw=new Float32Array(3*n)
  for(let j=0;j<count;j++){
    const i=3*pairs[j],a=2*Math.PI*pairs[j+count]/65535
    uvw[i]=Math.cos(a);uvw[i+1]=Math.sin(a);uvw[i+2]=pairs[j+2*count]/512
  }
  g.setAttribute('braid',new T.BufferAttribute(uvw,3))
  return true
}

const attributes=`
  uniform highp sampler2D surfaceTable;
  varying vec4 vSubstrate;
  varying vec4 vLobes;
  varying vec4 vRelief;
`

// Differentiate in the undeformed geometric coordinates so the pattern stays
// fixed on turning fans and on bending wings. Project the height gradient into
// view space using the local surface Jacobian, independent of atlas UV seams.
const relief=`
  vec3 du=dFdx(vSubstrate.xyz),dv=dFdy(vSubstrate.xyz);
  vec3 px=dFdx(-vViewPosition),py=dFdy(-vViewPosition);
  float luminanceHeight=dot(diffuseColor.rgb,vec3(.2126,.7152,.0722));
  vec2 reliefGrad=vec2(dFdx(luminanceHeight),dFdy(luminanceHeight))*vRelief.w;
  vec3 uCell=du*vRelief.xyz, vCell=dv*vRelief.xyz;
  float footprint=max(length(uCell),length(vCell));
  float resolved=1.-smoothstep(.25,1.1,footprint);
  vec3 meanReading=vec3(1.);
  #ifdef PRESERVE_DYE
    if(vRelief.x>0.&&resolved<1.)
      meanReading=texelFetch(surfaceTable,ivec2(5,int(vSubstrate.w+.5)),0).rgb;
    if(resolved<=0.)diffuseColor.rgb*=meanReading;
  #endif
  if(vRelief.x>0. && resolved>0.){
    vec3 cell=vSubstrate.xyz*vRelief.xyz;
    vec4 texel=textureGrad(surfaceVolume,cell/grainPeriod,uCell/grainPeriod,vCell/grainPeriod);
    vec3 slope=2.*texel.rgb-1.;
    int row=int(vSubstrate.w+.5);
    vec4 low=texelFetch(surfaceTable,ivec2(2,row),0);
    vec4 high=texelFetch(surfaceTable,ivec2(3,row),0);
    if(low.a>0.){
      // A second orientation breaks up short repeats in the albedo of upholstery and veneers.
      const mat3 turn=mat3(.36,.8,-.48, -.48,.6,.64, .8,0.,.6);
      vec4 second=textureGrad(surfaceVolume,turn*cell/grainPeriod,
        turn*uCell/grainPeriod,turn*vCell/grainPeriod);
      slope=.8*slope+.6*((2.*second.rgb-1.)*turn);
      texel.a=.5+.8*(texel.a-.5)+.6*(second.a-.5);
    }
    reliefGrad=vec2(dot(slope,uCell),dot(slope,vCell))*abs(vRelief.w);
    if(vRelief.w<0.){
      // Original box projection at 25 repeats per metre.
      vec3 weights=abs(cross(du,dv));
      weights/=max(max3(weights),1.e-18);
      weights*=weights;
      weights*=weights;
      weights/=max(dot(weights,vec3(1.)),1.e-7);
      vec3 uvw=vSubstrate.xyz*25.;
      vec3 tx=du*25.,ty=dv*25.;
      float yarn=dot(weights,vec3(textureGrad(weaveScan,uvw.zy,tx.zy,ty.zy).r,
                                   textureGrad(weaveScan,uvw.xz,tx.xz,ty.xz).r,
                                   textureGrad(weaveScan,uvw.xy,tx.xy,ty.xy).r));
      texel.a=mix(texel.a,yarn,.67);
    }
    vec3 fibres=mix(low.rgb,high.rgb,clamp((texel.a-low.a)/(high.a-low.a),0.,1.));
    diffuseColor.rgb*=mix(meanReading,fibres,resolved);
    reliefGrad*=resolved;
  }
  #ifdef HARNESS_WEAVE
    // Carry phase around the seam. Derivatives of atan itself would
    // spuriously force the coarsest mip level at every complete turn.
    vec3 ex=dFdx(vBraid),ey=dFdy(vBraid);
    float radius=dot(vBraid.xy,vBraid.xy);
    if(radius>.01){
      vec2 gradU=vec2(-vBraid.y,vBraid.x)*(.15915494309/radius);
      vec2 uv=vec2(atan(vBraid.y,vBraid.x)*.15915494309,vBraid.z);
      vec2 ux=vec2(dot(gradU,ex.xy),ex.z),uy=vec2(dot(gradU,ey.xy),ey.z);
      float yarn=textureGrad(weaveScan,uv,ux,uy).g;
      diffuseColor.rgb*=mix(1.,yarn,.88);
      vec2 slope=vec2(
        textureGrad(weaveScan,uv+vec2(.5/256.,0.),ux,uy).g-textureGrad(weaveScan,uv-vec2(.5/256.,0.),ux,uy).g,
        textureGrad(weaveScan,uv+vec2(0.,.5/256.),ux,uy).g-textureGrad(weaveScan,uv-vec2(0.,.5/256.),ux,uy).g);
      reliefGrad=vec2(dot(slope,ux),dot(slope,uy))*(256.*vRelief.w);
    }
  #endif
  if(vRelief.w!=0. && resolved>0.){
    vec3 a=cross(py,normal),b=cross(normal,px);
    float det=dot(px,a);
    vec3 grad=(a*reliefGrad.x+b*reliefGrad.y)*sign(det)/max(1.e-18,abs(det));
    normal=normalize(normal-grad*min(1.,.32/max(.0001,length(grad))));
  }
`

const glazing=`
  // studio.glazing mixes a transparent, subtly blue laminate with a glossy
  // dielectric using Layer Weight / Facing. The first draw applied the tint.
  float facingPower=texelFetch(surfaceTable,ivec2(2,int(vSubstrate.w+.5)),0).a;
  float seeThrough=(1.-vRelief.a)*pow(clamp(dot(normal,normalize(vViewPosition)),0.,1.),facingPower);
  diffuseColor.a=1.-seeThrough;
`

// The directional energy is measured on the material alone. The real
// light distribution, surface normal and shadows still come from the scene.
const calibrate=`
  float profileNV=clamp(dot(normal,isOrthographic?vec3(0.,0.,1.):normalize(vViewPosition)),0.,1.);
  int width=(textureSize(surfaceTable,0).x-4)/2;
  float xProfile=clamp(float(width)*profileNV-.5,0.,float(width-1)-.0001);
  ivec2 indexProfile=ivec2(4+2*int(floor(xProfile)),int(vSubstrate.w+.5));
  vec4 aL=mix(texelFetch(surfaceTable,indexProfile,0),texelFetch(surfaceTable,indexProfile+ivec2(2,0),0),fract(xProfile));
  float aH=mix(texelFetch(surfaceTable,indexProfile+ivec2(1,0),0).a,texelFetch(surfaceTable,indexProfile+ivec2(3,0),0).a,fract(xProfile));
  vec3 chip=clamp(diffuseColor.rgb,0.,1.);
  vec3 measuredDiffuse=mix(vec3(aL.x),vec3(aL.y),chip);
  vec3 measuredGloss=mix(vec3(aL.z),vec3(aH),chip)+chip*(1.-chip)*(4.*aL.w-2.*(aL.z+aH));
  vec3 viewProfile=isOrthographic?vec3(0.,0.,1.):normalize(vViewPosition);
  vec3 baseProfile=EnvironmentBRDF(normal,viewProfile,material.specularColor,material.specularF90,material.roughness);
  vec3 layerTransmission=vec3(1.);
  #ifdef USE_CLEARCOAT
    vec3 clearEnergy=EnvironmentBRDF(normal,viewProfile,material.clearcoatF0,material.clearcoatF90,material.clearcoatRoughness);
    measuredGloss=max(vec3(.0),measuredGloss-clearEnergy*material.clearcoat);
    layerTransmission-=F_Schlick(material.clearcoatF0,material.clearcoatF90,profileNV)*material.clearcoat;
  #endif
  // Cycles records the soft, retroreflective textile lobe in the diffuse
  // albedo. Avoid applying a second layer of sheen in the standard shader.
  float dWeight=vLobes.y>0.?responseMix.z:responseMix.x;
  material.diffuseColor=mix(material.diffuseColor,measuredDiffuse/max(layerTransmission,vec3(.02)),dWeight);
  #ifdef USE_SHEEN
    material.sheenColor*=1.-dWeight;
  #endif
  vec3 gainProfile=mix(vec3(1.),clamp(measuredGloss/max(vec3(.002),layerTransmission*baseProfile),.5,2.),responseMix.y);
`

export function coat(shader,lib,alpha,braid=false){
  if(braid){
    shader.vertexShader='attribute vec3 braid; varying vec3 vBraid;\n'+shader.vertexShader
      .replace('#include <begin_vertex>','#include <begin_vertex>\n vBraid=braid;')
    shader.fragmentShader='#define HARNESS_WEAVE\nvarying vec3 vBraid;\n'+shader.fragmentShader
  }
  const calibrated=lib.reflectance&&alpha!==2&&options.profiles!==false
  if(calibrated){
    shader.uniforms.responseMix={value:new T.Vector3(options.kd??1,options.ks??1,options.sheen??1)}
    shader.fragmentShader='uniform vec3 responseMix;\n'+shader.fragmentShader
      .replace('vec3 outgoingLight =','totalSpecular*=gainProfile;\n vec3 outgoingLight =')
  }
  const active=!!lib.surfaceUniforms
  if(active){
    Object.assign(shader.uniforms,lib.surfaceUniforms)
    if(lib.reflectance&&options.dye!==false)shader.fragmentShader='#define PRESERVE_DYE\n'+shader.fragmentShader
    shader.vertexShader=attributes+shader.vertexShader.replace('#include <begin_vertex>',`
      #include <begin_vertex>
      vSubstrate=vec4(position,finish);
      vLobes=texelFetch(surfaceTable,ivec2(0,int(finish+.5)),0);
      vRelief=texelFetch(surfaceTable,ivec2(1,int(finish+.5)),0);
    `)
    shader.fragmentShader=attributes+`
      uniform highp sampler3D surfaceVolume;
      uniform highp sampler2D weaveScan;
      uniform float grainPeriod;
    `+shader.fragmentShader.replace('#include <normal_fragment_maps>',
        '#include <normal_fragment_maps>\n'+(alpha===2?glazing:relief))
  }
  shader.fragmentShader=shader.fragmentShader.replace('#include <lights_physical_fragment>',`
    #include <lights_physical_fragment>
    ${active?'':'vec4 vLobes=vec4(.17,0.,.5,.04);'}
    material.specularColor=mix(vec3(vLobes.w),diffuseColor.rgb,metalnessFactor);
    #ifdef USE_CLEARCOAT
      material.clearcoat=clamp(vFinish.b,0.,1.);
      material.clearcoatRoughness=clamp(vLobes.x+geometryRoughness,.0525,1.);
    #endif
    #ifdef USE_SHEEN
      material.sheenColor=vec3(vLobes.y);
      material.sheenRoughness=clamp(vLobes.z,.07,1.);
    #endif
    ${calibrated?calibrate:''}
  `)
}
