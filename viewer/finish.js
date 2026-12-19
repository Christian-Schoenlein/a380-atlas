import * as T from 'three'
import {Tracking,trackSample} from './tracking.js'

// Every pair has zero mean. The first draw is always unshifted, even when
// the camera remains still. Jitter never enters the scene or pick matrices.
const offsets=[[.303,.082],[-.303,-.082],[-.082,.303],[.082,-.303],
  [.185,-.416],[-.185,.416],[.416,.185],[-.416,-.185],
  [.137,.227],[-.137,-.227],[.227,-.137],[-.227,.137],
  [.352,-.268],[-.352,.268],[.268,.352],[-.268,-.352]]

// Screen-space contact shading with radii expressed in the aircraft's metres.
// Depth comes from the same draw as the material pass, so high-detail meshes
// and 509 seat instances are submitted once. Retain the transparent background.
export class Finish {
  constructor(renderer,small){
    this.r=renderer
    this.count=T.MathUtils.clamp(window.LIGHT_TUNE?.samples??(small?5:9),1,offsets.length+1)
    this.delta=small?1.26:1.
    this.base=new T.Matrix4()
    this.copy=null
    this.scene=new T.Scene()
    this.camera=new T.OrthographicCamera(-1,1,1,-1,0,1)
    this.target=new T.WebGLRenderTarget(1,1,{
      type:T.HalfFloatType,format:T.RGBAFormat,
      depthTexture:new T.DepthTexture(1,1,T.UnsignedIntType),
      samples:window.LIGHT_TUNE?.msaa??(small?0:4),
      depthBuffer:true,stencilBuffer:false
    })
    this.u={
      agx:{value:null},exposure:{value:1},
      colour:{value:this.target.texture},depth:{value:this.target.depthTexture},
      ip:{value:new T.Matrix4()},pixels:{value:new T.Vector2()},
      radius:{value:.3},strength:{value:1.75},stratum:{value:0}
    }
    const shader=new T.ShaderMaterial({
      uniforms:this.u,depthTest:false,depthWrite:false,
      vertexShader:`
      varying vec2 uv0;
      void main(){
        gl_Position=vec4(position.xy,0.,1.); uv0=uv;
      }`,
      fragmentShader:`
      uniform highp sampler3D agx;
      uniform float exposure;
      uniform sampler2D colour;
      uniform highp sampler2D depth;
      uniform mat4 ip;
      uniform vec2 pixels;
      uniform float radius;
      uniform float strength,stratum;
      varying vec2 uv0;
      #ifdef TRACKING
      ${trackSample}
      #endif
      vec3 eye(vec2 uv) {
        float z=texture2D(depth,uv).x;
        vec4 p=ip*vec4(uv*2.-1.,z*2.-1.,1.);
        return p.xyz/p.w;
      }
      float random(vec2 p){
        return fract(52.9820789*fract(dot(p,vec2(.06711056,.00583715))));
      }
      void main(){
        #ifdef TRACKING
        vec2 st=uv0+temporal.xy;
        vec4 image=follow(st,texture2D(colour,st));
        #else
        vec2 st=uv0;
        vec4 image=texture2D(colour,st);
        #endif
        #ifndef DEVELOP
        vec3 p=eye(st);
        vec3 dx=dFdx(p),dy=dFdy(p);
        vec3 core=cross(dx,dy);
        float attenuation=1.;
        // A 24-bit perspective depth step grows quadratically with range.
        // Through a close-focus windshield it can exceed the slope across
        // a pixel. At that point the reconstructed normal follows the depth
        // staircase and casts moving stripes on the apron. Fade only that
        // unreliable contact term. Orthographic cameras have ip[2].w=0.
        float range=abs(p.z*ip[2].w);
        float pitch=max(1.e-8,min(abs(ip[0].x)*pixels.x,abs(ip[1].y)*pixels.y));
        float quant=range*(1./16777216.)/pitch;
        float contact=1.-smoothstep(.42,1.,max(quant/.12,range/740.));
        if(contact>.001 && dot(core,core)>1.e-28 && image.a>.94 && texture2D(depth,st).x<.9999989){
          vec3 n=normalize(core);
          float angle=6.2831853*fract(random(floor(gl_FragCoord.xy*.5))+stratum*.754877666);
          vec2 dir=vec2(cos(angle),sin(angle));
          const mat2 rotor=mat2(-.737368879,.675490294,-.675490294,-.737368879);
          float unit=max(.00001,min(length(dx),length(dy)));
          float reach=clamp(radius/unit,5.,62.);
          float bias=.45*unit;
          float occ=0.;
          #ifdef TRACKING
          const int count=10;
          #else
          const int count=${small?13:24};
          #endif
          for(int i=0;i<count;++i){
            float f=(float(i)+.5)/float(count);
            vec2 pos=st+dir*(1.4+reach*f*f)*pixels;
            vec3 v=eye(pos)-p;
            float d=length(v);
            float shade=max(0.,(dot(n,v)-bias)/max(d,.00001)-.063);
            occ+=shade*(1.-smoothstep(.20,1.,d/radius));
            dir=rotor*dir;
          }
          attenuation=mix(1.,clamp(1.-strength*occ/float(count),.34,1.),contact);
        }
        image.rgb*=attenuation;
        #endif
        #ifdef ACCUMULATE
        gl_FragColor=image;
        #else
        // Unassociate antialiased edge colours during the display transform.
        vec3 linear=max(vec3(0.),image.rgb*(exposure/max(image.a,.000001)));
        // Sample the OCIO display response once, after accumulating light.
        // The cube includes the display encoding, including desaturation in
        // bright reflections. Dither only the very last quantisation step.
        vec3 encoded=clamp(log2(1.+256.*linear)/12.,0.,1.);
        vec3 display=texture(agx,(.5+63.*encoded)/64.).rgb;
        float dither=(random(gl_FragCoord.xy)-.5)/255.;
        gl_FragColor=vec4((display+dither)*image.a,image.a);
        #endif
      }`
    })
    this.direct=shader
    this.tracking=new Tracking(shader,this.u)
    this.add=new T.ShaderMaterial({
      uniforms:this.u,vertexShader:shader.vertexShader,fragmentShader:shader.fragmentShader,
      defines:{ACCUMULATE:1},depthTest:false,depthWrite:false,transparent:true,
      blending:T.CustomBlending,blendSrc:T.ConstantAlphaFactor,blendDst:T.OneMinusConstantAlphaFactor
    })
    this.show=new T.ShaderMaterial({
      uniforms:this.u,vertexShader:shader.vertexShader,fragmentShader:shader.fragmentShader,
      defines:{DEVELOP:1},depthTest:false,depthWrite:false
    })
    const plane=this.quad=new T.Mesh(new T.PlaneGeometry(2,2),shader)
    plane.frustumCulled=false;this.scene.add(plane)
  }
  display(curve,ev) {
    this.u.agx.value=curve
    this.u.exposure.value=2**ev
  }
  cancel(){
    clearTimeout(this.wait)
    cancelAnimationFrame(this.frame)
    this.frame=this.wait=0
  }
  accumulate(i){
    const r=this.r,t=this.target
    if(!this.copy)this.copy=new T.WebGLRenderTarget(t.width,t.height,{
      type:T.HalfFloatType,depthBuffer:false,stencilBuffer:false
    })
    this.copy.setSize(t.width,t.height)
    // Keep an HDR mean in place. Constant-alpha blending includes coverage,
    // handles values above one and doesn't require a second history buffer.
    this.quad.material=this.add
    this.add.blendAlpha=1/i
    this.u.stratum.value=i-1
    this.u.colour.value=t.texture
    r.setRenderTarget(this.copy)
    const auto=r.autoClear
    r.autoClear=i===1
    r.render(this.scene,this.camera)
    r.autoClear=auto
  }
  settle(stage){
    if(this.count<=1)return
    const r=this.r,c=stage.live,t=this.target
    let i=1
    const refine=()=>{
      if(!stage.enabled||stage.live!==c||stage.initial||stage.queue||r.getContext().isContextLost())return
      if(i===1){
        this.base.copy(c.projectionMatrix)
        const mirrors=stage.radiance.mirrors
        const updateGlass=mirrors.draft
        if(updateGlass)mirrors.draw(c,true)
        if(this.tracking.active||updateGlass){
          // Repaint a native, unshifted first sample before progressive AA.
          this.tracking.active=false
          this.u.pixels.value.set(1/t.width,1/t.height)
          this.u.ip.value.copy(c.projectionMatrixInverse)
          this.u.depth.value=t.depthTexture
          this.u.stratum.value=0
          r.setRenderTarget(t)
          r.render(stage.scene,c)
        }
        this.accumulate(1)
      }
      const [x,y]=offsets[i-1]
      const e=c.projectionMatrix.elements
      const k=c.isPerspectiveCamera?8:12
      const d=c.isPerspectiveCamera?-2*this.delta:2*this.delta
      e[k]+=d*x/t.width
      e[k+1]+=d*y/t.height
      c.projectionMatrixInverse.copy(c.projectionMatrix).invert()
      this.u.ip.value.copy(c.projectionMatrixInverse)
      try{
        stage.radiance.onDraw(c)
        this.u.stratum.value=i
        r.setRenderTarget(t)
        r.render(stage.scene,c)
      }finally{
        c.projectionMatrix.copy(this.base)
        c.projectionMatrixInverse.copy(this.base).invert()
        stage.radiance.onDraw(c)
        r.setRenderTarget(null)
      }
      this.accumulate(++i)
      this.quad.material=this.show
      this.u.colour.value=this.copy.texture
      r.setRenderTarget(null)
      r.render(this.scene,this.camera)
      stage.canvas.dataset.samples=String(i)
      if(i<this.count)this.frame=requestAnimationFrame(refine)
    }
    this.wait=setTimeout(()=>{this.frame=requestAnimationFrame(refine)},window.LIGHT_TUNE?.delay??155)
  }
  draw(stage,camera,room,width) {
    this.cancel()
    const r=this.r,scene=stage.scene
    const px=r.getDrawingBufferSize(this.u.pixels.value)
    this.target.setSize(px.x,px.y)
    const tracked=this.count>1&&this.tracking.choose(stage,camera,px.x,px.y)
    const t=tracked||this.target
    this.quad.material=tracked?this.tracking.post:this.direct
    this.u.colour.value=t.texture
    this.u.depth.value=t.depthTexture
    this.u.stratum.value=0
    this.u.pixels.value.set(1/t.width,1/t.height)
    this.u.radius.value=T.MathUtils.clamp(width*(room?.106:.054),.035,5.6)
    this.u.strength.value=room?.88:1.04
    if(tracked)this.tracking.begin(stage,camera)
    try{
      this.u.ip.value.copy(camera.projectionMatrixInverse)
      r.setRenderTarget(t)
      r.render(scene,camera)
    }finally{
      if(tracked)this.tracking.restore(stage,camera)
    }
    const calls=r.info.render.calls
    r.setRenderTarget(null)
    r.render(this.scene,this.camera)
    stage.canvas.dataset.samples='1'
    this.settle(stage)
    return calls
  }
}
