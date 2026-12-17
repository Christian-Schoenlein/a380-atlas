// The cockpit's nine circular sources are large and close to its controls.
// Evaluate the actual disks at the live viewpoint. Visibility is measured
// from the centre and around each rim, in lamp-space paraboloid maps.
import * as T from 'three'
import {block} from './library.js'
import {unbase64} from './decode.js'
import {unpackAsync} from './transfer.js'

const options=window.LIGHT_TUNE||{}
export const flightDecl=`
  uniform highp usampler2DArray flightDepth;
  uniform vec4 flightCenter[9];
  uniform vec3 flightRight[9],flightUp[9],flightRadiance[9];
  uniform vec3 flightOptions;

  float diskShadow(int slice,vec3 delta,vec3 n,vec3 x,vec3 y,float height){
    float len=length(delta);
    vec2 uv=vec2(dot(delta,x),dot(delta,y))/(height+len);
    int size=textureSize(flightDepth,0).x;
    ivec2 ij=ivec2(clamp((.5+.5*uv)*float(size),vec2(0.),vec2(float(size-1))));
    float depth=float(texelFetch(flightDepth,ivec3(ij,slice),0).r)/8192.;
    // Compare at the actual texel centre on the receiver tangent plane.
    // Thin trim at grazing incidence otherwise shadows itself.
    vec2 o=(vec2(ij)+.5)*(2./float(size))-1.;
    float r=dot(o,o);
    vec3 dir=(2.*(x*o.x+y*o.y)+cross(x,y)*(1.-r))/(1.+r);
    float toward=dot(delta,n);
    float shift=clamp(toward/max(.06,dot(n,dir))-len,-.04,.04);
    float bias=.0009+flightOptions.z*len/float(size);
    float access=smoothstep(-bias*2.,0.,depth-len-shift);
    return mix(1.,access,flightOptions.y);
  }
  float tapWeight(vec3 t){
    float d=1./max(1.e-7,dot(t,t));
    return max(0.,t.z)*d*d;
  }
  float diskIntegral(int id,vec3 p,vec3 n,mat3 ltc){
    vec4 center=flightCenter[id];
    vec3 d=center.xyz-p,x=flightRight[id],y=flightUp[id];
    float radius=center.w;
    float height=dot(d,cross(x,y));
    if(height<=.0003||dot(n,d)<-radius)return 0.;
    vec3 c=ltc*d,u=ltc*x*radius,v=ltc*y*radius;
    // Equal-area octagon, with visibility integrated over the lobe rather
    // than averaged uniformly. The central tap covers a ninth of the disk.
    vec3 start=normalize(c+u*1.053907);
    vec3 previous=start,omega=vec3(0.);
    float area=tapWeight(c);
    float openArea=area*diskShadow(9*id,d,n,x,y,height);
    vec2 stepDir=vec2(1.,0.);
    for(int k=0;k<8;++k){
      vec3 delta=d+(.75*radius)*(stepDir.x*x+stepDir.y*y);
      float w=tapWeight(c+.75*(stepDir.x*u+stepDir.y*v));
      if(w>0.)openArea+=w*diskShadow(9*id+1+k,delta,n,x,y,height);
      area+=w;
      stepDir=.7071067812*vec2(stepDir.x-stepDir.y,stepDir.x+stepDir.y);
      // Clockwise in world space, since the emission side is -cross(x,y).
      vec3 current=k==7?start:normalize(c+1.053907*(stepDir.x*u-stepDir.y*v));
      omega+=LTC_EdgeVectorFormFactor(previous,current);
      previous=current;
    }
    float solidAngle=LTC_ClippedSphereFormFactor(omega);
    return solidAngle*clamp(openArea/max(1.e-7,area),0.,1.);
  }
  vec3 panelHighlights(vec3 p,vec3 n,vec3 eye,float r,vec3 color){
    vec2 uv=LTC_Uv(n,eye,max(.055,r));
    vec4 a=texture2D(ltcCabinA,uv);
    vec2 b=texture2D(ltcCabinB,uv).xy;
    mat3 M=mat3(vec3(a.x,0,a.y),vec3(0,1,0),vec3(a.z,0,a.w));
    vec3 axis=eye-n*dot(n,eye);
    if(dot(axis,axis)<1.e-8)axis=cross(n,abs(n.x)<.8?vec3(1.,0.,0.):vec3(0.,1.,0.));
    axis=normalize(axis);
    mat3 ltc=M*transposeMat3(mat3(axis,-cross(n,axis),n));
    vec3 radiance=vec3(0.);
    for(int i=0;i<9;++i)radiance+=flightRadiance[i]*diskIntegral(i,p,n,ltc);
    return radiance*(color*b.x+(1.-color)*b.y)*flightOptions.x;
  }
`

function depthTexture(pixels,side=1,layers=1){
  const tex=new T.DataArrayTexture(pixels,side,side,layers)
  tex.format=T.RedIntegerFormat
  tex.type=T.UnsignedShortType
  tex.internalFormat='R16UI'
  tex.minFilter=tex.magFilter=T.NearestFilter
  tex.needsUpdate=true
  return tex
}

const empty=depthTexture(new Uint16Array(1))

export class FlightLamps{
  constructor(){
    const array=n=>({value:new Float32Array(9*n)})
    this.u={
      flightDepth:{value:empty},flightCenter:array(4),flightRight:array(3),flightUp:array(3),
      flightRadiance:array(3),flightOptions:{value:new T.Vector3(0,options.deckShadow??.86,options.deckBias??1.4)}
    }
  }
  async set(key,stage){
    const meta=stage.radiance.meta.flight,u=this.u
    const here=key&&meta&&options.deckLights!==false&&stage.live.position.x<8.5
    u.flightOptions.value.x=0
    this.active=!!here
    if(!here)return
    if(!this.promise){
      this.promise=(async()=>{
        const side=meta.size
        const src=unbase64(await block('cabin-lamps'))
        const pixels=await unpackAsync(src,0,'flight',[side,81])
        u.flightCenter.value.set(meta.center.flat())
        u.flightRight.value.set(meta.right.flat())
        u.flightUp.value.set(meta.up.flat())
        u.flightDepth.value=depthTexture(pixels,side,81)
      })()
    }
    await this.promise
    if(!this.active)return
    u.flightRadiance.value.set((stage.night?meta.night:meta.day).flat())
    u.flightOptions.value.x=options.deckLights??1.10
  }
}
