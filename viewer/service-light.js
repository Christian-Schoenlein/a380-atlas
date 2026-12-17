import {WorkLight} from './worklight.js'
import {unpackAsync} from './transfer.js'
import * as T from 'three'
import {block} from './library.js'
import {unbase64} from './decode.js'

// Full-resolution inspection fields at the open stops. The smaller grids at
// the closed stops and half travel have identical extents in aircraft space.
// Reading in world space lights moving linkages from their current position.
const declarations=`
uniform highp sampler3D serviceGrid;
uniform vec4 serviceStart[8],serviceSize[8],serviceTile[8];
uniform vec4 serviceTravel[4],serviceControl;
uniform vec4 serviceLamp[76];
struct ServiceSample { vec4 mean,first,second,third,visibility; };
ServiceSample serviceFetch(int i,vec3 q,vec3 n,int state){
  vec3 size=serviceSize[i].xyz;
  vec3 tile=serviceTile[i].xyz;
  if(state<2){
    q*=(.5*size-1.)/(size-1.);
    size*=.5;
    tile=.5*tile+vec3(120.*float(state),0.,160.);
  }
  vec3 point=clamp(q+n*serviceControl.y,vec3(0.),size-1.);
  vec3 inv=1./vec3(textureSize(serviceGrid,0));
  vec3 uvw=(tile+point+.5)*inv,stepZ=vec3(0.,0.,size.z*inv.z);
  vec4 a=texture(serviceGrid,uvw);
  vec4 b=texture(serviceGrid,uvw+stepZ);
  vec4 c=texture(serviceGrid,uvw+2.*stepZ);
  vec4 d=texture(serviceGrid,uvw+3.*stepZ);
  float energy=(exp2(a.r*13.*255./256.)-1.)/1024.;
  vec2 rb=a.gb*(255./128.);
  vec3 colour=vec3(rb.x,max(0.,(1.-.2126*rb.x-.0722*rb.y)/.7152),rb.y);
  a.rgb=energy*colour;
  b.xyz=(b.xyz*255.-128.)/64.;
  c=(c*255.-128.)/64.;
  d=(d*255.-128.)/128.;
  d.x*=2.;
  vec4 visibility=vec4(0.);
  if(i>=3){
    vec3 loc;
    if(state<2)loc=vec3(72.*float(state),184.,64.+34.*float(i-3))+point.xzy;
    else if(i==3)loc=vec3(0.,168.,0.)+point.xzy;
    else loc=vec3(200.,120.,56.*float(i-4))+point.zyx;
    visibility=texture(serviceGrid,(loc+.5)*inv);
  }
  return ServiceSample(a,b,c,d,visibility);
}
ServiceSample serviceRead(int i,vec3 q,vec3 n,float u){
  if(u>=1.)return serviceFetch(i,q,n,2);
  if(u<=0.)return serviceFetch(i,q,n,0);
  int k=u<.5?0:1;
  ServiceSample a=serviceFetch(i,q,n,k);
  ServiceSample b=serviceFetch(i,q,n,k+1);
  float t=smoothstep(0.,1.,2.*u-float(k));
  return ServiceSample(mix(a.mean,b.mean,t),mix(a.first,b.first,t),
                       mix(a.second,b.second,t),mix(a.third,b.third,t),mix(a.visibility,b.visibility,t));
}
float serviceSun(int i,vec3 q,vec3 n,float u){
  // Read only outside the camera's high-resolution direct shadow map.
  vec3 size=serviceSize[i].xyz;
  vec3 point=q*(.5*size-1.)/(size-1.);
  point=clamp(point+.32*n,vec3(0.),.5*size-1.);
  vec3 loc=vec3(120.,184.,0.)+(.5*serviceTile[i].xyz+point).xzy;
  vec3 visibility=texture(serviceGrid,(loc+.5)/vec3(textureSize(serviceGrid,0))).rgb;
  float t=smoothstep(0.,1.,2.*u-step(.5,u));
  return u<.5?mix(visibility.r,visibility.g,t):mix(visibility.g,visibility.b,t);
}
float serviceLobe(ServiceSample s,vec3 n){
  return max(.022,1.+dot(n,s.first.xyz)+dot(s.second,vec4(n.xyz*n.yzx,n.x*n.x-n.y*n.y))
                   +s.third.x*(3.*n.z*n.z-1.));
}
float serviceGloss(ServiceSample s,vec3 n,float r){
  // Remove part of the cosine convolution on smooth finishes. A sharp
  // reflection sees a smaller cone than the neighbouring diffuse layer.
  float sharp=1.-r*r;
  vec4 q=vec4(n.xyz*n.yzx,n.x*n.x-n.y*n.y);
  float quad=dot(s.second,q)+s.third.x*(3.*n.z*n.z-1.);
  return max(.022,1.+(.68+.76*sharp)*dot(n,s.first.xyz)+(.58+2.*sharp*sharp)*quad);
}
float servicePosition(int i,vec3 p){
  if(i==0)return mix(serviceTravel[0].y,serviceTravel[0].z,smoothstep(34.85,35.68,p.x));
  if(i==1||i==2){
    float well=max(smoothstep(2.15,3.15,p.x),smoothstep(.15,.80,p.x)*(1.-smoothstep(3.40,3.90,p.z)));
    return mix(serviceTravel[1].y,serviceTravel[0].x,well);
  }
  if(i==3)return mix(serviceTravel[0].w,serviceTravel[1].x,smoothstep(8.42,8.98,p.z));
  int j=i-4;
  vec4 pair=serviceTravel[2+j/2];
  vec2 hinges=(j%2)==0?pair.xy:pair.zw;
  float split=(j==0||j==3)?33.74:26.03;
  return mix(hinges.x,hinges.y,smoothstep(split-.32,split+.32,p.x));
}
`

// Decompose incoming radiance into visible HDR and locally reflected light.
// Keep the sun's live shadow map and the material's actual directional BRDF.
const apply=`
  if(serviceControl.x>.5){
    float side=abs(vSurface.y);
    int area=vSurface.x<10.?(vSurface.x>2.65||(vSurface.z<3.65&&vSurface.x>.4)?1:2):
      vSurface.x>60.?3:side<9.?0:
      vSurface.y<0.?(side>20.?4:5):(side>20.?7:6);
    vec3 q=(vSurface-serviceStart[area].xyz)*serviceStart[area].w;
    vec3 margin=min(q,serviceSize[area].xyz-1.-q);
    float edge=min(margin.x,margin.y);
    if(area!=0&&area!=1)edge=min(edge,margin.z);
    else edge=min(edge,serviceSize[area].z-1.-q.z);
    float weight=smoothstep(.15,3.,edge)*(1.-cover);
    if(weight>0.){
      float u=servicePosition(area,vSurface);
      // The service panels expose the outer bypass duct to side light.
      // Keep the installed nozzle response in the enclosed hot channel.
      if(outlet.w>0.)weight*=1.-outlet.w*(1.-u*smoothstep(.785,.97,length(fp.yz)));
      ServiceSample field=serviceRead(area,q,worldN,u);
      float sheltered=1.-smoothstep(.035,.30,field.mean.w);
      // Preserve the outward-facing side of the wing recess. Its open
      // panels receive broad reflected light from the slabs beyond the gear.
      float wingBay=1.-smoothstep(34.85,35.68,vSurface.x);
      float openSide=smoothstep(.08,.70,worldN.y*sign(vSurface.y))*smoothstep(1.05,1.55,vSurface.z);
      float shade=area==0?.38*(1.-.76*smoothstep(2.15,3.55,vSurface.z))*(1.-wingBay*openSide):
                  area==1?.22:area==3?.065:0.;
      vec3 flux=serviceControl.z*field.mean.rgb*(1.-shade*sheltered);
      float reach=serviceLobe(field,worldN);
      vec3 diffuse=material.diffuseColor*flux*reach*mix(1.,ambient,.46);
      reflectedLight.indirectDiffuse=mix(reflectedLight.indirectDiffuse,diffuse,weight);
      vec3 wo=normalize(vec3(vec4(geometryViewDir,0.)*viewMatrix));
      vec3 wi=reflect(-wo,worldN);
      float r=material.roughness;
      float sky=clamp(field.mean.w+(1.54-.54*r*r)*dot(field.third.yzw,wi),0.,1.);
      float shine=area<2?serviceGloss(field,wi,r):mix(serviceLobe(field,wi),1.,.34+.42*r*r);
      vec3 room=flux*shine;
      float fill=max(max(field.visibility.r,field.visibility.g),max(field.visibility.b,field.visibility.a));
      room*=1.-(area==3?.36:.27)*fill;
      vec3 brdf=EnvironmentBRDF(geometryNormal,geometryViewDir,material.specularColor,material.specularF90,r);
      vec3 exterior=reflectedLight.indirectSpecular/max(.065,specularAccess);
      float escaped=area<2?pow(sky,1.26):area>=4?pow(sky,1.6):sky*sky;
      vec3 spec=mix(room*brdf*serviceControl.w,exterior,escaped)*mix(1.,specularAccess,area<2?.36:.58);
      reflectedLight.indirectSpecular=mix(reflectedLight.indirectSpecular,spec,weight);
      vec3 panelGloss=softbox.directSpecular*sqrt(sunAccess);
      float fallback=weight;
      #if defined(USE_SHADOWMAP) && NUM_DIR_LIGHT_SHADOWS > 0
        vec3 proj=vDirectionalShadowCoord[0].xyz/vDirectionalShadowCoord[0].w;
        if(receiveShadow&&all(greaterThanEqual(proj,vec3(0.)))&&all(lessThanEqual(proj,vec3(1.))))fallback=0.;
      #endif
      if(fallback>0.){
        float direct=mix(1.,serviceSun(area,q,worldN,u),fallback);
        reflectedLight.directDiffuse*=direct;
        reflectedLight.directSpecular=mix(panelGloss,reflectedLight.directSpecular,direct);
        #ifdef USE_CLEARCOAT
          clearcoatSpecularDirect*=direct;
        #endif
      }
      reflectedLight.directSpecular=max(vec3(0.),reflectedLight.directSpecular-panelGloss*weight*(1.-field.first.w));
      #if NUM_RECT_AREA_LIGHTS > 0 && defined(RE_Direct_RectArea)
        if(area>=3){
          // The two inboard and two outboard nacelles each have four
          // independently powered area fixtures. The tail has three.
          int bank=area==3?0:3+(area-4)*4;
          ReflectedLight work=ReflectedLight(vec3(0.),vec3(0.),vec3(0.),vec3(0.));
          for(int k=0;k<4;k++){
            if(area==3&&k==3)break;
            float intensity=field.visibility[k];
            if(area>3){
              int j=area-4;
              intensity*=serviceTravel[2+j/2][(j%2)*2+k%2];
            }
            if(intensity>.002){
              int lamp=(bank+k)*4;
              RectAreaLight panel;
              panel.position=(viewMatrix*vec4(serviceLamp[lamp].xyz,1.)).xyz;
              panel.halfWidth=mat3(viewMatrix)*serviceLamp[lamp+1].xyz;
              panel.halfHeight=mat3(viewMatrix)*serviceLamp[lamp+2].xyz;
              panel.color=serviceLamp[lamp+3].rgb*intensity;
              RE_Direct_RectArea(panel,geometryPosition,geometryNormal,geometryViewDir,geometryClearcoatNormal,material,work);
            }
          }
          // Diffuse and secondary energy are included in the SH integral.
          reflectedLight.directSpecular+=weight*work.directSpecular*sunAccess;
        }
      #endif
      #ifdef USE_CLEARCOAT
        clearcoatSpecularIndirect=mix(clearcoatSpecularIndirect,
          mix(room*F_Schlick(material.clearcoatF0,material.clearcoatF90,saturate(dot(worldN,wo))),
              clearcoatSpecularIndirect,sky),weight);
      #endif
    }
  }
`

function unpack(bytes){
  const header=new Float32Array(bytes.buffer,bytes.byteOffset,404)
  const [w,h,d,count]=header
  const n=w*h*d
  if(count!==8||w!==240||d!==240||h!==208||bytes.length!==1616+4*n)throw new Error('Invalid service light field')
  const rgba=new Uint8Array(4*n)
  for(let c=0;c<4;c++){
    let src=1616+c*n
    for(let i=c;i<4*n;){
      let sum=0
      for(let x=0;x<w;x++,i+=4)rgba[i]=sum+=bytes[src++]
    }
  }
  const texture=new T.Data3DTexture(rgba,w,h,d)
  texture.magFilter=texture.minFilter=T.LinearFilter
  texture.needsUpdate=true
  return {texture,header}
}

export class ServiceLight{
  constructor(stage){
    this.work=new WorkLight(stage)
    const t=window.LIGHT_TUNE||{}
    const doors=new Float32Array(16).fill(1)
    this.u={
      serviceGrid:{value:null},serviceLamp:{value:new Float32Array(304)},
      serviceStart:{value:new Float32Array(32)},serviceSize:{value:new Float32Array(32)},
      serviceTile:{value:new Float32Array(32)},
      serviceControl:{value:new T.Vector4(0,t.serviceBias??1.07,t.serviceGain??1,t.serviceSpec??.85)},
      serviceTravel:{get value(){
        // The full motion rig already maps named channels to workshop
        // travel, including high-lift clearance limits on the panels.
        const rig=stage.motion?.airframe?.gates||stage.workshop
        if(rig)doors.set(rig.values)
        else doors.fill(1)
        return doors
      }}
    }
    this.key=null
    this.task=Promise.resolve()
  }
  install(shader,fine){
    Object.assign(shader.uniforms,this.u)
    shader.fragmentShader=declarations+shader.fragmentShader
      .replace('vec3 totalDiffuse =',apply+'\nvec3 totalDiffuse =')
    if(fine)this.work.install(shader)
  }
  set(key){
    if(key!=='48'||window.LIGHT_TUNE?.service===false)key=null
    if(key===this.key)return this.task
    this.key=key
    const u=this.u
    u.serviceControl.value.x=0
    u.serviceGrid.value?.dispose()
    u.serviceGrid.value=null
    if(!key)return this.task=Promise.resolve()
    const task=block('service-48').then(encoded=>unpackAsync(unbase64(encoded))).then(raw=>{
      if(this.task!==task)return
      const {texture,header}=unpack(raw)
      for(let j=0;j<8;j++){
        const offset=4+j*12
        u.serviceStart.value.set(header.subarray(offset,offset+4),4*j)
        u.serviceSize.value.set(header.subarray(offset+4,offset+8),4*j)
        u.serviceTile.value.set(header.subarray(offset+8,offset+12),4*j)
      }
      u.serviceLamp.value.set(header.subarray(100))
      u.serviceGrid.value=texture
      u.serviceControl.value.x=1
    })
    this.task=task
    return task
  }
}
