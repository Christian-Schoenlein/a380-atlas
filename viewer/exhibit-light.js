import {bladeField} from './foils.js'
import {inspectField,installStudy} from './inspect-light.js'
import {unpackAsync} from './transfer.js'
import * as T from 'three'
import {block,A} from './library.js'
import {unbase64} from './decode.js'

// Sparse 4x4x4 cells with shared interpolation endpoints. The seven RGBA
// layers store incoming diffuse SH, directional access to the studio HDR,
// bounced energy and independently sampled sun and softbox visibility.
const declarations=`
uniform highp sampler3D exhibitVolume;
uniform vec3 exhibitPose;
uniform vec4 displayShift;
uniform float exhibitMode;
// Hardware interpolation follows each chord. The other coordinates
// interpolate span and the two surrounding angular samples. All three
// are attached to the physical engine, independent of the viewing orbit.
vec4 bladeRow(int i){
    int begin=textureSize(exhibitVolume,0).x-64;
    return round(255.*texelFetch(exhibitVolume,ivec3(begin+i%64,176+i/64%4,i/256),0));
}
vec3 bladeCapture(int i,vec2 uv,float u) {
    vec3 loc=vec3(float(textureSize(exhibitVolume,0).x-64+i%4*16),float(i/4%11*16),float(i/44*3));
    vec4 enc=texture(exhibitVolume,(loc+vec3(uv,u)+.5)/vec3(textureSize(exhibitVolume,0)));
    float light=(exp2(enc.r*(255./24.))-1.)/32.;
    float g=(enc.b*255.-16.)/32.;
    float t=(enc.g*255.-24.)/18.;
    return light*max(vec3(0.),1.+vec3(t-.5*g,g,-t-.5*g));
}
vec4 bladeRadiance(vec3 p,vec3 n,vec3 wi){
    float x=1024.*(p.x-2.)-.5;
    int i=int(floor(x));
    if(i<0||i>=4096)return vec4(0.);
    vec4 params=bladeRow(i);
    vec4 next=bladeRow(min(i+1,4095));
    if(next.x==params.x)params=mix(params,next,fract(x));
    if(params.x<.5)return vec4(0.);
    int row=int(round(params.x))-1;
    float r=length(p.yz);
    float v=(r*255.-params.z)/(params.w-params.z);
    if(v<-.05||v>1.05)return vec4(0.);
    vec3 er=vec3(0.,p.yz/r);
    vec3 t=cross(er,n);
    float lean=t.x;
    float fade=smoothstep(.04,.31,abs(lean))*(1.-smoothstep(.82,.975,abs(dot(n,er))));
    if(fade<=0.)return vec4(0.);
    float hand=row>=8&&row<=14?-1.:1.;
    float slope=row<8?1.12:row<14?1.35:.47;
    vec3 axis=normalize(vec3(-hand*slope,-er.z,er.y))*sign(lean);
    t=normalize(cross(er,axis));
    vec3 q=vec3(dot(wi,t),dot(wi,er),max(.0001,dot(wi,axis)));
    q/=abs(q.x)+abs(q.y)+q.z;
    vec2 uv=clamp(7.5+8.*vec2(q.x-q.y,q.x+q.y),0.,15.);
    float a=atan(p.z,p.y)*2.546479+19.5;
    float cut=mix(1.,row>=14?.839:.727,v)+.048*sin(3.141593*v);
    float u=.5+((params.y/255.-.5)*1.25-(row>=14?.049:.078)*(v*v-.32)-.03*sin(3.141593*v))/cut;
    float s=clamp((u-.12)/.38,0.,2.);
    float h=clamp((v-.075)*3./.85,0.,2.999);
    int surf=(2*row+(lean>0.?1:0))*64+int(h);
    int j=surf+(int(a)%16)*4,k=surf+((int(a)+1)%16)*4;
    vec3 L0=mix(bladeCapture(j,uv,s),bladeCapture(j+1,uv,s),fract(h));
    vec3 L1=mix(bladeCapture(k,uv,s),bladeCapture(k+1,uv,s),fract(h));
    return vec4(mix(L0,L1,fract(a)),fade);
}

uniform vec4 exhibitOrigin,exhibitBounds,exhibitTuning,exhibitResponse;
struct Exhibit {
  vec4 mean,first,second,third,fourth,fifth,sixth;
  float weight;
};
Exhibit exhibitRead(vec3 p,vec3 n) {
  Exhibit f;
  f.weight=0.;
  if(exhibitBounds.w<=0.)return f;
  float pose=mix(exhibitPose.x,mix(exhibitPose.y,exhibitPose.z,smoothstep(34.55,35.18,p.x)),smoothstep(15.,18.,p.x));
  p+=displayShift.xyz;
  pose*=displayShift.w;
  if(pose<=0.)return f;
  vec3 q=(p-exhibitOrigin.xyz)*exhibitOrigin.w+n*exhibitTuning.x;
  vec3 cell=floor(q*.25);
  if(any(lessThan(cell,vec3(0.)))||any(greaterThanEqual(cell,exhibitBounds.xyz)))return f;
  vec4 tile=texelFetch(exhibitVolume,ivec3(cell),0);
  if(tile.a<.5)return f;
  vec3 inv=1./vec3(textureSize(exhibitVolume,0));
  vec3 at=(round(tile.xyz*255.)*vec3(5.,5.,35.)+vec3(0.,0.,exhibitBounds.z)+q-cell*4.+.5)*inv;
  vec3 stride=vec3(0.,0.,5.*inv.z);
  f.mean=texture(exhibitVolume,at);
  f.first=texture(exhibitVolume,at+stride);
  f.second=texture(exhibitVolume,at+2.*stride);
  f.third=texture(exhibitVolume,at+3.*stride);
  f.fourth=texture(exhibitVolume,at+4.*stride);
  f.fifth=texture(exhibitVolume,at+5.*stride);
  f.sixth=texture(exhibitVolume,at+6.*stride);
  if(exhibitMode==3.||exhibitMode==16.){
    vec3 position=exhibitMode==3.?vec3(16.,-2.,2.55):vec3(10.25,62.59,-.42);
    vec3 region=exhibitMode==3.?vec3(76.,38.,27.):vec3(138.,70.,21.);
    float stepSize=exhibitMode==3.?.11:.042;
    vec3 local=(p-position)/stepSize+n*exhibitTuning.x;
    if(exhibitMode==16.){
      vec3 point=p+n*(exhibitTuning.x*stepSize);
      local=(vec3(point.z,point.x-.538*(point.z-10.46),point.y)-position)/stepSize;
    }
    vec3 edge=min(local,region-1.-local);
    float live=smoothstep(.15,3.8,min(min(edge.x,edge.y),edge.z));
    if(live>.0){
      vec3 base=(local+vec3(0.,float(textureSize(exhibitVolume,0).y)-region.y,0.)+.5)*inv;
      vec3 layer=vec3(0.,0.,region.z*inv.z);
      vec4 intensity=texture(exhibitVolume,base);
      // The short diffuse path budget underestimates the light returned
      // between the white walls of the sealed crew rest.
      if(exhibitMode==3.)intensity.rgb*=sqrt(1.28);
      f.mean=mix(f.mean,intensity,live);
      f.first=mix(f.first,texture(exhibitVolume,base+layer),live);
      f.second=mix(f.second,texture(exhibitVolume,base+2.*layer),live);
      f.third=mix(f.third,texture(exhibitVolume,base+3.*layer),live);
      f.fourth=mix(f.fourth,texture(exhibitVolume,base+4.*layer),live);
      f.fifth=mix(f.fifth,texture(exhibitVolume,base+5.*layer),live);
      f.sixth=mix(f.sixth,texture(exhibitVolume,base+6.*layer),live);
    }
  }
  float confidence=f.fifth.y;
  if(confidence<.005)return f;
  float scale=1./max(.074,confidence);
  f.mean*=scale;f.first*=scale;f.second*=scale;f.third*=scale;
  f.fourth*=scale;f.fifth*=scale;f.sixth*=scale;
  f.mean.rgb=4.*f.mean.rgb*f.mean.rgb;
  f.first.w=4.*f.first.w*f.first.w;
  f.first.xyz=(f.first.xyz-.5)*4.;
  f.second=(f.second-.5)*4.;
  f.third-=.5;
  f.third.x*=4.;
  f.fourth-=.5;
  f.fifth.x-=.5;
  f.weight=pose*exhibitBounds.w*smoothstep(.005,.074,confidence);
  return f;
}
vec4 exhibitQuadratic(vec3 d){
  return vec4(d.xyz*d.yzx,d.x*d.x-d.y*d.y);
}
float exhibitLighting(Exhibit s,vec3 d){
  return max(.026,1.+dot(s.first.xyz,d)+dot(s.second,exhibitQuadratic(d))+s.third.x*(3.*d.z*d.z-1.));
}
float exhibitSky(Exhibit s,vec3 d,float r){
  float k=1.-r*r;
  float a=dot(s.third.yzw,d);
  float b=dot(s.fourth,exhibitQuadratic(d))+s.fifth.x*(3.*d.z*d.z-1.);
  return clamp(s.mean.w+(1.+.47*k)*a+(1.+2.45*k)*b,0.,1.);
}
float exhibitLamp(Exhibit s,int i){
  int j=i%6;
  #if NUM_RECT_AREA_LIGHTS == 10
    j=i%5;
  #endif
  if(j<2)return s.fifth[j+2];
  return s.sixth[j-2];
}
`

const apply=`
  if(exhibit.weight>0.){
    vec3 wo=normalize(vec3(vec4(geometryViewDir,0.)*viewMatrix));
    vec3 wi=reflect(-wo,worldN);
    float r=material.roughness;
    float fresh=exhibitSky(exhibit,wi,r);
    float reach=exhibitLighting(exhibit,worldN);
    vec3 flux=exhibit.mean.rgb*exhibitTuning.y;
    float contact=mix(1.,ambient,exhibitTuning.z);
    reflectedLight.indirectDiffuse=mix(reflectedLight.indirectDiffuse,material.diffuseColor*flux*reach*contact,exhibit.weight);
    // Keep the high-frequency HDR and rectangular highlights on escaping
    // paths. Closed paths see the locally reflected illumination instead.
    vec3 brdf=EnvironmentBRDF(geometryNormal,geometryViewDir,material.specularColor,material.specularF90,r);
    float secondary=exhibit.first.w/max(.18,1.-exhibit.mean.w);
    vec3 tint=exhibit.mean.rgb/max(.001,dot(exhibit.mean.rgb,vec3(.2126,.7152,.0722)));
    vec3 fill=secondary*tint*mix(exhibitLighting(exhibit,wi),1.,.36+.5*r*r)*exhibitTuning.w;
    float micro=mix(1.,specularAccess,exhibitResponse.x);
    vec3 ambientReflection=reflectedLight.indirectSpecular/max(.065,specularAccess);
    vec3 reflection=mix(fill*brdf,ambientReflection,pow(fresh,exhibitResponse.y))*micro;
    reflectedLight.indirectSpecular=mix(reflectedLight.indirectSpecular,reflection,exhibit.weight);
    if(exhibitMode==37.&&metalnessFactor>.70&&material.roughness<.40){
      vec4 value=bladeRadiance(vSurface,worldN,wi);
      // Direct softbox and secondary paths are both present in this
      // angular estimate. Fade to the standard BRDF on rough bevels.
      float blend=value.w*(1.-smoothstep(.325,.40,material.roughness));
      reflectedLight.indirectSpecular=mix(reflectedLight.indirectSpecular,value.rgb*brdf*1.19,blend);
      reflectedLight.directSpecular*=1.-blend;
    }
    /* blade reflections */
    #ifdef USE_CLEARCOAT
      clearcoatSpecularIndirect*=mix(1.,fresh+.13*(1.-fresh),exhibit.weight);
    #endif
    #ifdef USE_SHEEN
      sheenSpecularIndirect*=mix(1.,clamp(exhibitSky(exhibit,worldN,1.)+.18,0.,1.),exhibit.weight);
    #endif
  }
`
// The three landing-gear linkages move independently. Follow the actual
// axle displacement from the deployed or stowed rig. Between endpoints
// the moving meshes retain their intrinsic AO and live studio irradiance.
function axles(){
  const wheels=A.scenes['44'].items.map(id=>A.items[id]).filter(i=>i.props?.tyre)
  return ['N','W','B'].map(tag=>A.travel.tracks[wheels.find(i=>i.props.system===tag).props.travel])
}
function access(track,frame,up){
  const n=track.length/10-1
  const p=(frame-1)*n/(A.travel.frames-1)
  const i=Math.min(n-1,Math.floor(p))
  let d=0
  for(let k=0;k<3;k++){
    const x=T.MathUtils.lerp(track[i*10+k],track[(i+1)*10+k],p-i)
    d+=(x-track[(up?n:0)*10+k])**2
  }
  return 1.-T.MathUtils.smoothstep(d,.0001,.0361)
}
const keys=new Set(['03','04','05','06','07','08','09','10','11','12','13','14','15','16','17','18',
                    '20','21','23','26','37','38','39','40','41','44','45'])
function decode(raw){
  const header=new Float32Array(raw.buffer,raw.byteOffset,12)
  const [w,h,d,bz]=header
  const n=w*h*d
  if(![w,h,d].every(x=>Number.isInteger(x)&&x>0&&x<=256)||bz!==header[10]||raw.length!==48+n*4)
    throw new Error('Invalid exhibit lighting volume')
  const rgba=new Uint8Array(n*4)
  for(let i=0;i<n;i++){
    rgba[4*i]=raw[48+i];rgba[4*i+1]=raw[48+i+n]
    rgba[4*i+2]=raw[48+i+2*n];rgba[4*i+3]=raw[48+i+3*n]
  }
  if(header[11]<0){
    // A neighbouring tile owns each common face. Restore the upper
    // endpoints in reverse spatial order, including edges and corners.
    const data=new Uint32Array(rgba.buffer)
    const nx=header[8],ny=header[9],plane=w*h
    function address(i){
      return 5*rgba[i*4]+5*w*rgba[i*4+1]+plane*(bz+35*rgba[i*4+2])
    }
    function copy(i,j,step,along,across){
      if(!rgba[j*4+3])return
      const dest=address(i)+4*step,src=address(j)
      for(let layer=0;layer<7;layer++)for(let y=0;y<5;y++){
        const a=5*layer*plane+across*y
        for(let x=0;x<5;x++)data[dest+a+along*x]=data[src+a+along*x]
      }
    }
    for(let z=bz-1;z>=0;z--)for(let y=ny-1;y>=0;y--)for(let x=nx-1;x>=0;x--){
      const i=x+y*w+z*plane
      if(!rgba[i*4+3])continue
      if(x+1<nx)copy(i,i+1,1,w,plane)
      if(y+1<ny)copy(i,i+w,w,1,plane)
      if(z+1<bz)copy(i,i+plane,plane,1,w)
    }
  }
  const texture=new T.Data3DTexture(rgba,w,h,d)
  texture.magFilter=texture.minFilter=T.LinearFilter
  texture.needsUpdate=true
  return {texture,mode:Math.abs(header[11]),start:new T.Vector4(...header.slice(4,7),1/header[7]),
    bounds:new T.Vector4(...header.slice(8,11),1)}
}

export class ExhibitLight {
  constructor(stage){
    this.stage=stage
    const t=window.LIGHT_TUNE||{}
    this.fields=[]
    this.tracks=null
    const here=this
    // Distinguish the stationary core and case. Their polished surfaces
    // are close to neighbouring shells, which block narrow lobes.
    const engine=()=>here.key==='38'||here.key==='39'||here.key==='39-open'
    const general=new T.Vector4(t.exBias??.72,t.exGain??1.015,t.exAO??.33,t.exBounce??1.45)
    const visibility=new T.Vector4(t.exSpec??.35,t.exPower??1.08,t.exLamp??1,t.exSun??1)
    const core=new T.Vector4(t.exBias??.645,t.exGain??1.015,t.exAO??.33,t.exBounce??1.02)
    const shielding=new T.Vector4(t.exSpec??.165,t.exPower??1.51,t.exLamp??1.19,t.exSun??1)
    const pose=new T.Vector3(1,1,1)
    const none=new T.Vector4(0,0,0,0)
    const frame=()=>stage?.travel?.frame??1
    const up=()=>here.fields.length===2&&frame()>(A.travel.frames+1)*.5
    const active=()=>here.fields[up()?1:0]
    this.u={
      exhibitMode:{get value(){return active()?.mode??0}},
      exhibitVolume:{get value(){return active()?.texture??null}},
      exhibitOrigin:{get value(){return active()?.start??none}},
      exhibitBounds:{get value(){return active()?.bounds??none}},
      exhibitPose:{get value(){
        if(!here.tracks)return pose.set(1,1,1)
        const f=frame(),end=up()
        const [n,w,b]=here.tracks
        // The wing truck sits under the adjacent body linkage and loses
        // its baked shadow when that linkage starts to retract.
        const body=access(b,f,end)
        return pose.set(access(n,f,end),Math.min(body,access(w,f,end)),body)
      }},
      exhibitTuning:{get value(){return engine()?core:general}},
      exhibitResponse:{get value(){return engine()?shielding:visibility}}
    }
    this.key=null
    this.task=Promise.resolve()
  }
  install(shader,block=-1,detailed=false,sky=false){
    Object.assign(shader.uniforms,this.u)
    // Each exploded batch translates without rotating. Carry the local
    // field with its ribs, frames and fittings through the full stroke,
    // easing out as neighbouring blocks close in on them.
    const delta=new T.Vector4(0,0,0,1),stage=this.stage
    shader.uniforms.displayShift={get value(){
      const a=block>=0&&stage.assembly
      if(a){
        const {d,offset}=a.blocks[block]
        delta.set(d.x-offset.x,d.y-offset.y,d.z-offset.z,
          a.scope&&!a.scope.startsWith('@')?1:T.MathUtils.smoothstep(a.p,.115,.672))
      }
      return delta
    }}
    shader.fragmentShader=declarations+shader.fragmentShader
      .replace('vec3 geometryPosition =',`
        Exhibit exhibit=exhibitRead(vSurface,normalize(vec3(vec4(normal,0.)*viewMatrix)));
        vec3 geometryPosition =`)
      .replace('getDirectionalLightInfo( directionalLight, directLight );',`
        getDirectionalLightInfo( directionalLight, directLight );
        #if NUM_RECT_AREA_LIGHTS < 6
        if(exhibit.weight>0.)directLight.color*=mix(1.,exhibit.sixth.w,exhibit.weight*exhibitResponse.w);
        #endif
      `)
      .replace('rectAreaLight = rectAreaLights[ i ];',`
        rectAreaLight = rectAreaLights[ i ];
        if(exhibit.weight>0.)rectAreaLight.color*=mix(1.,pow(clamp(exhibitLamp(exhibit,UNROLLED_LOOP_INDEX),0.,1.),exhibitResponse.z),exhibit.weight);
      `)
      .replace('vec3 totalDiffuse =',apply+'\nvec3 totalDiffuse =')
    if(detailed)installStudy(shader,this,sky)
  }
  set(key,studies){
    if(!keys.has(key)||window.LIGHT_TUNE?.exhibit===false)key=null
    // Match the physical removal of the near-side inspection sector in
    // Plane.selection(). Both poses use the same sky, rig and exposure.
    if(key==='39'&&this.stage?.activeShot?.native===4)key='39-open'
    if(key===this.key)return this.task
    this.key=key
    for(const field of this.fields)field.texture.dispose()
    this.fields.length=0
    this.detail?.dispose()
    this.detail=null
    this.foil?.dispose()
    this.foil=null
    this.tracks=null
    if(!key)return this.task=Promise.resolve()
    const names=key==='44'?['44','44-up']:[key]
    const refine=studies?.[key]&&window.LIGHT_TUNE?.studies!==false
    const task=Promise.all([
      Promise.all(names.map(async k=>unpackAsync(unbase64(await block('exhibit-'+k))))),
      refine?inspectField(this.stage,key,studies[key],true):null,
      key==='37'?bladeField(this.stage.radiance.meta):null
    ]).then(([encoded,detail,foil])=>{
      if(this.task!==task){detail?.dispose();foil?.dispose();return}
      this.detail=detail
      this.foil=foil
      for(const blob of encoded)this.fields.push(decode(blob))
      if(key==='44')this.tracks=axles()
    }).catch(error=>{
      if(this.task!==task)return
      for(const field of this.fields)field.texture.dispose()
      this.fields.length=0
      this.detail?.dispose()
      this.detail=null
      this.foil?.dispose()
      this.foil=null
      this.key=null
      this.task=Promise.resolve()
      throw error
    })
    return this.task=task
  }
}
