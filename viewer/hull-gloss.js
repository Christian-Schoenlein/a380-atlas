import {unpackAsync} from './transfer.js'
import * as T from 'three'
import {block} from './library.js'
import {unbase64} from './decode.js'

// An octahedral visibility map and its returning radiance are interpolated
// between rays leaving the surface. Keep a continuous angular response,
// especially at grazing angles under the wing and inside the tracks.
const field=`
  uniform highp sampler2DArray hullBricks;
  uniform vec4 hullFrom,hullSize;
  uniform ivec2 hullFormat;
  uniform ivec4 panelLayers;
  uniform ivec3 panelSize;
  uvec4 shellRead(int index){
    return uvec4(texelFetch(hullBricks,ivec3(index&1023,(index>>10)&1023,panelLayers.x+(index>>20)),0)*255.+.5);
  }
  int unsignedCode(uvec4 q){return int(q.x+(q.y<<8u)+((q.z&3u)<<16u));}
  vec4 shellField(vec3 point,vec3 face){
    vec3 pos=point-hullFrom.xyz;
    vec3 n=face;
    vec3 a=abs(n);
    ivec3 dims=panelSize;
    int start=dims.y*dims.z+dims.z*dims.x;
    if(a.x>max(a.y,a.z)){
      pos=pos.yzx;n=face.yzx;dims=dims.yzx;
      start=0;
    }else if(a.y>a.z){
      start=dims.y*dims.z;
      pos=pos.zxy;n=face.zxy;dims=dims.zxy;
    }
    float rate=float(panelLayers.y),pitch=1./rate;
    vec2 grid=pos.xy*rate-.5;
    ivec2 ij=ivec2(floor(grid));
    if(any(lessThan(ij,ivec2(0)))||any(greaterThanEqual(ij,dims.xy-1)))return vec4(0.);
    vec2 t=fract(grid);
    start+=ij.x+dims.x*ij.y;
    vec4 weighted=vec4(0.);
    for(int k=0;k<4;k++){
      ivec2 neighbor=ivec2(k&1,k>>1);
      vec2 off=(vec2(neighbor)-t)*pitch;
      vec2 w=1.-abs(vec2(neighbor)-t);
      uvec4 h=shellRead(start+neighbor.x+neighbor.y*dims.x);
      int count=int((h.w<<1u)+(h.z>>7u));
      if(count<1)continue;
      int base=int(h.x+(h.y<<8u)+((h.z&127u)<<16u));
      float target=1024.*(pos.z-dot(n.xy,off)/n.z)+(n.z>0.?131072.:0.);
      int left=base,right=base+count;
      int chosen=-1;float minD=1.e7;
      uvec4 best=uvec4(0u);
      for(int j=0;j<9;j++){
        if(left>=right)break;
        int mid=(left+right)>>1;
        uvec4 raw=shellRead(panelLayers.z+mid);
        float dz=float(unsignedCode(raw))-target;
        if(abs(dz)<minD){
          best=raw;
          chosen=mid;
          minD=abs(dz);
        }
        if(dz<0.)left=mid+1;else right=mid;
      }
      float dist=minD*abs(n.z)/1024.;
      if(chosen<0||dist>.35*pitch)continue;
      vec2 tangent=(vec2((best.z>>2u)+((best.w&1u)<<6u),best.w>>1u)-64.)/79.;
      float agreement=dot(n.xy,tangent)+abs(n.z)*sqrt(max(0.,1.-dot(tangent,tangent)));
      float test=smoothstep(.72,.93,agreement)*(1.-smoothstep(.078,.345,dist*rate));
      vec3 energy=vec3(shellRead(panelLayers.w+chosen).rgb);
      weighted+=vec4((exp2(energy*(12./255.))-1.)/512.,1.)*(w.x*w.y*test);
    }
    return vec4(weighted.rgb/max(weighted.a,.0001),smoothstep(.02,.6,weighted.a));
  }
  vec2 extendedOct(vec3 n){
    n/=dot(abs(n),vec3(1.));
    vec2 side=mix(vec2(-1.),vec2(1.),step(vec2(0.),n.xy));
    return ((n.z<0.?(1.-abs(n.yx))*side:n.xy)*.5+.5);
  }
  vec3 sheetNormal(vec2 oct){
    vec3 n=vec3(oct,1.-dot(abs(oct),vec2(1.)));
    float t=min(n.z,0.);
    n.xy+=mix(vec2(-t),vec2(t),step(vec2(0.),n.xy));
    return normalize(n);
  }
  vec4 hullRay(vec3 point,vec3 n,vec3 ray,float rough){
    vec3 q=(point-hullFrom.xyz)*hullFrom.w+n*.60;
    if(any(lessThan(q,vec3(0.)))||any(greaterThanEqual(q,hullSize.xyz-1.)))return vec4(0.);
    ivec3 cell=ivec3(floor(q));
    vec3 fraction=fract(q);
    vec3 dominant=normalize(mix(ray,n,rough*rough*.6));
    vec2 uv=extendedOct(dominant)*float(hullFormat.x)+1.;
    int row=hullFormat.y;
    vec4 sum=vec4(0.);
    float weight=0.;
    for(int k=0;k<8;k++){
      ivec3 shift=ivec3(k&1,k>>1&1,k>>2);
      ivec3 p=cell+shift;
      int address=p.x+int(hullSize.x)*(p.y+int(hullSize.y)*p.z);
      ivec3 idx=ivec3(address&1023,(address>>10)&1023,address>>20);
      ivec4 meta=ivec4(texelFetch(hullBricks,idx,0)*255.+.5);
      int slot=meta.x+256*meta.y+65536*(meta.z&3);
      if(slot==0)continue;
      vec3 axis=sheetNormal(vec2(meta.z>>2,meta.w)*vec2(2./63.,2./255.)-1.);
      vec3 trilinear=mix(1.-fraction,fraction,vec3(shift));
      float a=trilinear.x*trilinear.y*trilinear.z*smoothstep(-.05,.8,dot(n,axis));
      int level=slot/(row*row);
      vec2 off=vec2(slot%row,(slot/row)%row)*float(hullFormat.x+2);
      vec4 texel=textureLod(hullBricks,vec3((off+uv)/1024.,float(level)+hullSize.w),0.);
      texel.rgb=(exp2(11.*texel.rgb)-1.)/256.;
      sum+=a*texel;
      weight+=a;
    }
    float strength=smoothstep(.01,.18,weight);
    return vec4(sum.rgb/max(sum.a,.014*weight+.00001),strength*sum.a/max(weight,.001));
  }
`
const apply=`
  float shellCoverage=0.;
  if(hullSize.w>.5&&max(cover,outlet.w)<.98){
    if(panelLayers.x>0&&cabinPart<.5){
      float rangeWeight=1.-smoothstep(12.,28.,length(vSurface-cameraPosition));
      if(rangeWeight>.001){
        vec4 sheet=shellField(vSurface,worldN);
        shellCoverage=sheet.w*rangeWeight;
        vec3 diffuse=material.diffuseColor*sheet.rgb*mix(1.,ambient,.045);
        reflectedLight.indirectDiffuse=mix(reflectedLight.indirectDiffuse,diffuse,shellCoverage);
      }
    }
    vec3 observer=normalize(vec3(vec4(geometryViewDir,0.)*viewMatrix));
    vec3 direction=reflect(-observer,worldN);
    float width=material.roughness;
    #ifdef USE_CLEARCOAT
      width=mix(width,material.clearcoatRoughness,material.clearcoat);
    #endif
    vec4 hit=hullRay(vSurface,worldN,direction,width);
    float fit=hit.a*(1.-max(cover,outlet.w));
    if(fit>.001){
      vec3 env=hit.rgb*mix(1.,specularAccess,.52);
      vec3 base=EnvironmentBRDF(worldN,observer,material.specularColor,material.specularF90,material.roughness);
      float strength=fit*(1.-.32*smoothstep(.45,.97,material.roughness));
      reflectedLight.indirectSpecular=mix(reflectedLight.indirectSpecular,env*base,strength);
      reflectedLight.directSpecular=max(vec3(.0),reflectedLight.directSpecular-softbox.directSpecular*(strength*sqrt(sunAccess)));
      #ifdef USE_CLEARCOAT
        vec3 coat=EnvironmentBRDF(worldN,observer,material.clearcoatF0,material.clearcoatF90,material.clearcoatRoughness);
        clearcoatSpecularIndirect=mix(clearcoatSpecularIndirect,env*coat,fit);
      #endif
    }
  }
`
function panelData(encoded){
  const packed=unbase64(encoded)
  const [rate,x,y,z,table,n]=new Int32Array(packed.buffer,packed.byteOffset,8)
  if(table!==x*y+y*z+z*x||n<1||n>=8388608)throw Error('Invalid exterior panel table')
  const layers=Math.ceil((table+2*n)/1048576)
  return {x,y,z,rate,layers,table,n,pixels:unpackAsync(packed,32,'panels',[table,n])}
}
async function decode(encoded,panels){
  const packed=unbase64(encoded)
  const [x,y,z,rate,nx,ny,nz,first,w,h,side,across]=new Float32Array(packed.buffer,packed.byteOffset,12)
  const n=w*w*h,plain=w*w*first
  if(w!==1024||h<2||h>256||first>=h||side<4||side>64)throw Error('Invalid hull grid')
  const extra=panels?.layers||0
  const [rgba,addition]=await Promise.all([
    unpackAsync(packed,48,'hull',[n,plain,extra*w*w]),panels?.pixels])
  if(extra)new Uint32Array(rgba.buffer,4*n).set(addition)
  const tex=new T.DataArrayTexture(rgba,w,w,h+extra)
  tex.magFilter=tex.minFilter=T.LinearFilter
  tex.needsUpdate=true
  return {tex,h,from:new T.Vector4(x,y,z,rate),size:new T.Vector4(nx,ny,nz,first),side,across}
}
export class OuterLight {
  constructor(){
    this.u={panelSize:{value:new Int32Array(3)},panelLayers:{value:new Int32Array(4)},hullFormat:{value:new Int32Array(2)},hullBricks:{value:null},hullFrom:{value:new T.Vector4()},hullSize:{value:new T.Vector4(0,0,0,0)}}
    this.task=Promise.resolve()
    this.key=null
  }
  install(shader){
    Object.assign(shader.uniforms,this.u)
    shader.fragmentShader=field+shader.fragmentShader.replace('vec3 totalDiffuse =',apply+'\nvec3 totalDiffuse =')
  }
  set(key,info){
    if(key===this.key)return this.task
    this.key=key
    const u=this.u
    u.hullSize.value.w=0
    u.hullBricks.value?.dispose()
    u.hullBricks.value=null
    if(!key)return this.task=Promise.resolve()
    const task=Promise.all([block('gloss-'+key),info?.[key]&&window.LIGHT_TUNE?.panels!==false&&block('panels-'+key)])
    .then(async([encoded,details])=>{
      if(this.task!==task)return
      const panels=details?panelData(details):null
      const {tex,h,from,size,side,across}=await decode(encoded,panels)
      if(this.task!==task){tex.dispose();return}
      u.panelLayers.value.fill(0)
      if(panels){
        const {x,y,z,rate,n,table}=panels
        u.panelSize.value.set([x,y,z])
        u.panelLayers.value.set([h,rate,table,table+n])
      }
      u.hullFormat.value.set([side,across])
      u.hullFrom.value.copy(from)
      u.hullSize.value.copy(size)
      u.hullBricks.value=tex
    }).catch(error=>{
      if(this.task!==task)return
      this.key=null
      this.task=Promise.resolve()
      throw error
    })
    return this.task=task
  }
}
