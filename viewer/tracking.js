// Two consecutive, independently sampled camera frames. There is no
// recursive feedback. An old highlight cannot trail behind a moving part.
import * as T from 'three'
const options=window.LIGHT_TUNE||{}
const fullscreen=(w,h)=>new T.WebGLRenderTarget(w,h,{
  type:T.HalfFloatType,format:T.RGBAFormat,depthBuffer:true,stencilBuffer:false,
  depthTexture:new T.DepthTexture(w,h,T.UnsignedIntType)
})
export const trackSample=`
  uniform highp sampler2D lastDepth;
  uniform sampler2D lastColour;
  uniform mat4 previous;
  uniform vec4 temporal;
  vec4 follow(vec2 uv,vec4 fresh){
    if(temporal.z<=.0||fresh.a<.98)return fresh;
    float z=texture2D(depth,uv).x;
    vec4 projected=previous*vec4(uv*2.-1.,z*2.-1.,1.);
    if(projected.w<=.0)return fresh;
    vec3 q=projected.xyz/projected.w*.5+.5;
    if(any(lessThan(q,vec3(0.)))||any(greaterThan(q,vec3(1.00001))))return fresh;
    float prevZ=texture2D(lastDepth,q.xy).x;
    float width=temporal.w>0.?temporal.w:max(.000002,(1.-q.z)*.027);
    float valid=1.-smoothstep(.2*width,width,abs(q.z-prevZ));
    if(valid<=0.)return fresh;
    // Clip the previous radiance to the current neighbourhood. Thin struts,
    // glossy handles and decals cross surface boundaries in just one frame.
    vec3 a=texture2D(colour,uv+vec2(pixels.x,0.)).rgb;
    vec3 b=texture2D(colour,uv-vec2(pixels.x,0.)).rgb;
    vec3 c=texture2D(colour,uv+vec2(0.,pixels.y)).rgb;
    vec3 d=texture2D(colour,uv-vec2(0.,pixels.y)).rgb;
    vec3 lo=min(fresh.rgb,min(min(a,b),min(c,d)));
    vec3 hi=max(fresh.rgb,max(max(a,b),max(c,d)));
    vec4 old=texture2D(lastColour,q.xy);
    vec3 history=clamp(old.rgb,lo,hi);
    vec3 center=mix(fresh.rgb,history,temporal.z*valid*old.a);
    return vec4(clamp(center+${(options.trackSharp??.18).toFixed(3)}*(center-.25*(a+b+c+d)),lo,hi),fresh.a);
  }
`
export class Tracking{
  constructor(shader,u){
    this.previous=new T.Matrix4()
    this.projection=new T.Matrix4()
    this.eye=new T.Matrix4()
    this.base=new T.Matrix4()
    this.active=false
    this.temporal=new T.Vector4()
    this.u={...u,lastColour:{value:null},lastDepth:{value:null},
      previous:{value:new T.Matrix4()},temporal:{value:this.temporal}}
    this.post=new T.ShaderMaterial({uniforms:this.u,defines:{TRACKING:1},depthTest:false,
      depthWrite:false,vertexShader:shader.vertexShader,fragmentShader:shader.fragmentShader})
  }
  choose(stage,cam,w,h){
    const t=performance.now(),dt=t-this.time
    const reset=stage.epoch!==this.epoch||this.camera!==cam||w!==this.w||h!==this.h
    const moving=!this.eye.equals(cam.matrixWorld)||!this.projection.equals(cam.projectionMatrix)
    const link=!reset&&dt>3&&dt<99&&moving
    if(reset){
      this.epoch=stage.epoch;this.camera=cam;this.w=w;this.h=h
      this.late=this.step=0
      this.scale=1
    }
    const wasActive=this.active
    if(link){
      // A single stutter from loading a texture should not change antialiasing.
      // Demand several missed vsync intervals on a continuous camera move.
      if(dt>19)this.late=Math.min(8,this.late+1)
      else if(this.late<4)this.late=Math.max(0,this.late-.65)
    }else if(!reset&&(this.late<4||dt>600))this.late=0
    this.time=t
    this.eye.copy(cam.matrixWorld)
    this.projection.copy(cam.projectionMatrix)
    this.active=link&&options.tracking!==false&&(this.late>=4||options.tracking===true)
    if(!this.active)return
    // Detailed studies integrate up to 24 source regions per pixel. The
    // cabin also evaluates nearby shaped lamps and trim. Bound that work
    // only during a sustained slowdown. A pause resets the estimate, and
    // the first sample after release always uses full sensor resolution.
    const budget=stage.radiance.exhibit.detail?820000:stage.radiance.cabin?.current?860000:2350000
    this.scale=options.trackScale??Math.min(1,Math.sqrt(budget/(w*h)))
    const tw=Math.ceil(w*this.scale),th=Math.ceil(h*this.scale)
    const resized=this.current?.width!==tw||this.current.height!==th
    if(resized){
      this.old?.dispose()
      this.current?.dispose()
      this.old=fullscreen(tw,th)
      this.current=fullscreen(tw,th)
    }else{
      const prior=this.current
      this.current=this.old;this.old=prior
    }
    const reuse=!resized&&wasActive&&this.revision===stage.revision
    this.revision=stage.revision
    // Do not sample an uninitialized history target. Three may allocate
    // its previous-sized depth image before its color buffer on a resize.
    const history=reuse?this.old:this.current
    this.u.lastColour.value=history.texture
    this.u.lastDepth.value=history.depthTexture
    const offset=options.trackOffset??.245
    const dx=this.step++&1?offset:-offset
    this.temporal.set(dx/tw,-dx/th,reuse?(options.trackBlend??.44):0,cam.isOrthographicCamera?.16/(cam.far-cam.near):0)
    return this.current
  }
  begin(stage,cam){
    this.base.copy(cam.projectionMatrix)
    const k=cam.isPerspectiveCamera?8:12,sgn=cam.isPerspectiveCamera?-2:2
    cam.projectionMatrix.elements[k]+=sgn*this.temporal.x
    cam.projectionMatrix.elements[k+1]+=sgn*this.temporal.y
    cam.projectionMatrixInverse.copy(cam.projectionMatrix).invert()
    this.u.previous.value.multiplyMatrices(this.previous,cam.matrixWorld).multiply(cam.projectionMatrixInverse)
    this.previous.multiplyMatrices(cam.projectionMatrix,cam.matrixWorldInverse)
    stage.radiance.onDraw(cam)
  }
  restore(stage,cam){
    cam.projectionMatrix.copy(this.base)
    cam.projectionMatrixInverse.copy(this.base).invert()
    stage.radiance.onDraw(cam)
  }
}
