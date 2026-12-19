import * as T from 'three'

// A short focus pull between the interior studies. Use the same
// multisampled scene and one resolved colour copy. The two out-of-focus
// plates need only a ninth as many pixels each, and no depth buffers.
export function splice(renderer){
  const scene=new T.Scene(),camera=new T.Camera()
  const geo=new T.PlaneGeometry(2,2)
  const uniforms={sharp:{value:null},left:{value:null},right:{value:null},
    clock:{value:0},tech:{value:0},
    motion:{value:new T.Matrix4()},planeZ:{value:0},
    fade:{value:0},pixel:{value:new T.Vector2()}}
  const shader=(fragmentShader)=>new T.ShaderMaterial({
    uniforms,depthWrite:false,depthTest:false,
    vertexShader:`varying vec2 p;
    void main(){p=uv; gl_Position=vec4(position.xy,0.,1.);}`,
    fragmentShader:`varying vec2 p;
    uniform sampler2D sharp,left,right;
    uniform float fade;
    uniform vec2 pixel;
    vec3 powerAt(vec2 uv){vec3 c=texture2D(sharp,uv).rgb;return c*c;}
    `+fragmentShader})
  const reduce=shader(`
    void main(){
      vec2 x=vec2(pixel.x,.44*pixel.y),y=vec2(-.44*pixel.x,pixel.y);
      vec3 light=powerAt(p)*.2+(powerAt(p-x)+powerAt(p+x)+powerAt(p-y)+powerAt(p+y))*.2;
      gl_FragColor=vec4(sqrt(light),1.);
    }`)
  // Match the launch film's contrast, warm highlights and blue line glow.
  // Reuse the downsampled plate for bloom instead of another full-size pass.
  const stock=shader(`
    uniform float clock,tech;
    vec3 power(float mip){
      vec3 a=textureLod(left,p,mip).rgb;
      return a*a;
    }
    void main(){
      vec3 a=texture2D(sharp,p).rgb;
      vec3 mid=power(.9),wide=power(3.9);
      float neutral=step(16.78,clock)*(1.-step(33.75,clock));
      vec3 haze=wide*mix(.124,.085,neutral)+mid*.137;
      vec3 c=a+(a-sqrt(mid))*.067*(1.-tech);
      c=mix((c-.39)*1.064+.378,c,tech);
      float y=dot(c,vec3(.2126,.7152,.0722));
      c=mix(vec3(y),c,1.081);
      c+=vec3(.006,.011,.022)*(1.-smoothstep(.15,.55,y))*(1.-tech);
      c+=vec3(.017,.002,-.009)*smoothstep(.45,.84,y)*(1.-neutral);
      c+=(haze*(1.-c)*.81+max(vec3(0.),wide-vec3(.44))*.082)*(1.-tech);
      c+=tech*(wide*.77+mid*.49)*(1.-c);
      c*=1.-.235*smoothstep(.22,.84,length(p-.5));
      float fadeIn=smoothstep(.0,.8,clock)*(1.-smoothstep(38.45,40.,clock));
      gl_FragColor=vec4(mix(a,c,fadeIn),1.);
    }`)
  const focus=shader(`
    vec3 disk(sampler2D source,vec2 uv,float radius){
      vec2 x=vec2(radius,0.)*pixel,y=vec2(0.,radius)*pixel;
      vec2 a=(x+y)*.707,b=(x-y)*.707;
      float level=log2(max(1.,radius*.36));
      vec3 c=textureLod(source,uv,level).rgb*.18;
      c+=.1025*(textureLod(source,uv+x,level).rgb+textureLod(source,uv-x,level).rgb+
       textureLod(source,uv+y,level).rgb+textureLod(source,uv-y,level).rgb+
       textureLod(source,uv+a,level).rgb+textureLod(source,uv-a,level).rgb+
       textureLod(source,uv+b,level).rgb+textureLod(source,uv-b,level).rgb);
      return c;
    }
    void main(){
      float f=smoothstep(.19,.81,fade);
      float r=smoothstep(.0,.48,min(fade,1.-fade));
      float lens=min(.014/pixel.y,.011/pixel.x)*r;
      vec2 uv=.5+(p-.5)*(1.-.024*r);
      vec3 a=disk(left,uv,lens),b=disk(right,uv,lens);
      vec3 c=mix(a*a,b*b,f);
      float soft=smoothstep(.0,.18,min(fade,1.-fade));
      gl_FragColor=vec4(sqrt(mix(powerAt(uv),c,soft)),1.);
    }`)
  // Reproject a point at focus distance through the moving camera. This
  // gives the pan, zoom and roll their actual directions at each pixel.
  // Limit the footprint to protect fine edges during the closest pass.
  const shutter=shader(`
    uniform mat4 motion;
    uniform float planeZ;
    void main(){
      vec4 projected=motion*vec4(p*2.-1.,planeZ,1.);
      vec2 travel=(projected.xy/projected.w*.5+.5-p)/pixel;
      float extent=min(14.,.014/min(pixel.x,pixel.y));
      float radial=smoothstep(.03,.51,length(p-.5));
      vec2 stride=travel*pixel*.125*(.26+.74*radial)*
          inversesqrt(1.+dot(travel,travel)/(extent*extent));
      vec3 sum=powerAt(p);
      for(int i=1;i<=4;i++){
        vec2 shift=stride*float(i);
        sum+=powerAt(p+shift)+powerAt(p-shift);
      }
      gl_FragColor=vec4(sqrt(sum/9.),1.);
    }`)
  // When the intake fills the frame, a screen-door dissolve between
  // the two engine meshes becomes visible on the rim. Keep both plates
  // sharp and let the existing multisampled canvas blend them directly.
  const overlay=shader(`
    void main(){gl_FragColor=vec4(texture2D(sharp,p).rgb,1.-fade);}`)
  overlay.transparent=true
  const quad=new T.Mesh(geo,reduce)
  quad.frustumCulled=false
  scene.add(quad)
  let plate,first,last
  function release(){
    if(!plate)return
    plate.dispose();first.dispose();last.dispose()
    plate=uniforms.sharp.value=uniforms.left.value=uniforms.right.value=null
    first=last=null
  }
  function plateCopy(){
    const {width:w,height:h}=renderer.domElement
    if(!plate||plate.image.width!==w||plate.image.height!==h){
      release()
      plate=new T.FramebufferTexture(w,h)
      plate.minFilter=plate.magFilter=T.LinearFilter
      const make=()=>new T.WebGLRenderTarget(Math.ceil(w/3),Math.ceil(h/3),
        {depthBuffer:false,generateMipmaps:true,minFilter:T.LinearMipmapLinearFilter})
      first=make();last=make()
      uniforms.sharp.value=plate
      uniforms.pixel.value.set(1/w,1/h)
    }
    // A prior focus pull samples three textures, leaving the last one
    // active. Three can skip binding the sharp plate already on unit 0.
    renderer.state.activeTexture(renderer.getContext().TEXTURE0)
    renderer.copyFramebufferToTexture(plate)
  }
  function expose(eye,next,distance){
    plateCopy()
    const l=eye.projectionMatrix.elements
    uniforms.planeZ.value=-l[10]+l[14]/distance
    uniforms.motion.value.copy(next.projectionMatrix).multiply(next.matrixWorldInverse)
      .multiply(eye.matrixWorld).multiply(eye.projectionMatrixInverse)
    quad.material=shutter
    renderer.render(scene,camera)
  }
  function save(second){
    plateCopy()
    quad.material=reduce
    // Do not sample either texture while rendering to it.
    renderer.setRenderTarget(second?last:first)
    try{renderer.render(scene,camera)}finally{renderer.setRenderTarget(null)}
  }
  function mix(t){
    uniforms.fade.value=t
    uniforms.left.value=t<.81?first.texture:last.texture
    uniforms.right.value=t>.19?last.texture:first.texture
    quad.material=focus
    renderer.render(scene,camera)
  }
  function grade(t,section){
    save(false)
    uniforms.left.value=first.texture
    uniforms.clock.value=t
    uniforms.tech.value=section?1:0
    quad.material=stock
    renderer.render(scene,camera)
  }
  function blend(t){
    uniforms.fade.value=t
    quad.material=overlay
    const clear=renderer.autoClear
    renderer.autoClear=false
    try{renderer.render(scene,camera)}finally{renderer.autoClear=clear}
  }
  function warm(){
    for(const material of [reduce,focus,shutter,overlay,stock]){
      quad.material=material
      renderer.render(scene,camera)
    }
  }
  return {save,mix,expose,plateCopy,blend,grade,warm,release,
    get fitted(){
      return plate?.image.width===renderer.domElement.width&&plate.image.height===renderer.domElement.height
    },
    dispose(){
      release();geo.dispose();reduce.dispose();focus.dispose();shutter.dispose();overlay.dispose();stock.dispose()
    }
  }
}
