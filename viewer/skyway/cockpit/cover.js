import * as T from 'three'
import {glossDecl} from '../../cabin-gloss.js'

// Each LCD keeps its live emission canvas. The anti-reflection cover samples
// the same local parallax-corrected light field as the surrounding hardware.
// It is visible even on a powered-down display.
const vertexShader=`
  varying vec3 pane,axis;
  varying vec2 cell;
  void main(){
    cell=uv;
    pane=(modelMatrix*vec4(position,1.)).xyz;
    axis=normalize(mat3(modelMatrix)*normal);
    // Match the exact transform used by the cabin's mobile depth prepass.
    // World-to-view roundoff here otherwise opens holes down to the sky.
    vec4 mvPosition=modelViewMatrix*vec4(position,1.);
    gl_Position=projectionMatrix*mvPosition;
  }`
const fragmentShader=glossDecl+`
  varying vec3 pane,axis;
  varying vec2 cell;
  uniform sampler2D face;
  uniform highp sampler2D maskDepth;
  uniform bool refresh;
  uniform float power,kind,cabinGain,contrast;
  void main(){
    // The accumulator display sits in a round recess. Leave the bezel
    // exposed beyond it instead of drawing four square black corners.
    vec3 n=normalize(axis);
    vec3 eye=normalize(cameraPosition-pane);
    float mu=clamp(dot(n,eye),0.,1.);
    vec3 ray=reflect(-eye,n);
    vec3 ignored;
    vec3 ambient=vec3(.066,.079,.095);
    vec3 room=localGloss(pane,n,ray,.259,ambient,1.,ignored);
    vec3 tint=vec3(.73,.88,1.08);
    vec3 softened=room*(1./(1.+.32*max(max(room.x,room.y),room.z)));
    float fresnel=.067+.37*pow(1.-mu,4.);
    vec3 reflected=(softened+.60*ambient)*tint*fresnel*mix(.7,1.,cabinGain);
    if(kind==3.)reflected*=.32;

    // Slight falloff under the seal, along with a low, optically spread
    // fraction of bright symbols. Fade it away below the glyph footprint.
    vec3 pixels=texture2D(face,cell).rgb;
    if(refresh){
      // Match the footprint of the progressive still. A single bilinear
      // tap otherwise makes every character snap sharper at the first tick.
      vec2 dx=dFdx(cell),dy=dFdy(cell);
      vec2 u=.382*dx+.103*dy,v=.382*dy-.103*dx;
      pixels=(pixels+textureGrad(face,cell+u,dx,dy).rgb+textureGrad(face,cell-u,dx,dy).rgb+
        textureGrad(face,cell+v,dx,dy).rgb+textureGrad(face,cell-v,dx,dy).rgb)*.2;
    }
    if(kind==0.){
      float resolved=1.-smoothstep(1.6,4.2,length(fwidth(cell)*vec2(textureSize(face,0))));
      pixels+=.054*resolved*textureLod(face,cell,2.).rgb;
      if(contrast!=1.)pixels=pow(max(pixels,vec3(.0001)),vec3(contrast));
    }
    vec2 inset=min(cell,1.-cell);
    if(kind==2.&&length(cell-.5)>.636)discard;
    if(refresh){
      // The retained depth is a subpixel sample. Leave the bezel alone
      // and reject pixels behind a column, handwheel or lever.
      float z=texelFetch(maskDepth,ivec2(gl_FragCoord.xy),0).r;
      if(any(lessThan(inset,fwidth(cell)*1.5))||
         gl_FragCoord.z>z+1.5*fwidth(gl_FragCoord.z)+.0000005)discard;
    }
    float lip=.72+.28*smoothstep(0.,.019,min(inset.x,inset.y));
    float offaxis=mix(.67,1.,smoothstep(.11,.88,mu));
    gl_FragColor=vec4((pixels*power*offaxis+reflected)*lip,1.);
    #include <colorspace_fragment>
  }`

export function cover(stage,map,kind){
  const type=kind==='BRAKE'?2:kind==='keys'?3:kind==='CLOCK'||kind==='digits'?1:0
  return new T.ShaderMaterial({
    uniforms:{...stage.radiance.cabin.u,face:{value:map},kind:{value:type},power:{value:1},
      maskDepth:{value:null},refresh:{value:false},contrast:{value:1}},
    // The depth-only shader cannot reproduce the circular bezel mask.
    alphaTest:type===2?.5:0,vertexShader,fragmentShader,toneMapped:false
  })
}

// Keep the panel's antialiased background. When only instrument data
// has changed, paint its quads into the settled HDR image and develop it
// with the regular display transform. Never accumulate against old symbols.
export function retainedFaces(stage){
  const layer=new T.Scene(),faces=new Map()
  function watch(material,paint){
    material.onBeforeRender=(renderer,scene,camera,geometry,source)=>{
      if(camera===stage.live&&scene===stage.scene&&!Array.isArray(source.material)){
        let quad=faces.get(source)
        if(!quad){
          quad=new T.Mesh(geometry,material)
          quad.matrixAutoUpdate=false
          layer.add(quad)
          faces.set(source,quad)
        }else if(quad.visible)return // Freeze every sample of this accumulation.
        quad.visible=true
      }
      paint()
    }
  }
  function reset(){
    for(const quad of faces.values())quad.visible=false
  }
  function present(changed){
    if(!changed.size)return true
    let active=false
    for(const [source,quad] of faces){
      if(!quad.visible||!changed.has(quad.material))continue
      quad.matrix.copy(source.matrixWorld)
      active=true
    }
    if(!active)return true
    const f=stage.finish,r=stage.renderer
    if(!f||f.count<=1)return false
    // Let the first high-quality frame finish. Starting a new still here
    // would reset the refinement timer on each engine/clock tick.
    if(+stage.canvas.dataset.samples<f.count)return Boolean(f.frame||f.wait)
    if(!f.copy||f.quad.material!==f.show)return false
    const auto=r.autoClear
    for(const m of changed){
      m.uniforms.maskDepth.value=f.target.depthTexture
      m.uniforms.refresh.value=true
    }
    for(const quad of faces.values())if(!changed.has(quad.material))quad.layers.disable(0)
    try{
      r.autoClear=false
      r.setRenderTarget(f.copy)
      r.render(layer,stage.live)
      r.setRenderTarget(null)
      r.render(f.scene,f.camera)
    }finally{
      r.autoClear=auto
      r.setRenderTarget(null)
      for(const quad of faces.values())quad.layers.enable(0)
      for(const m of changed){
        m.uniforms.maskDepth.value=null
        m.uniforms.refresh.value=false
      }
    }
    return true
  }
  return {watch,reset,present}
}
