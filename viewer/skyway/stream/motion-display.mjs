// The moving image can have far fewer depth samples than display pixels.
// Differentiating nearest depth on the display grid alternates flat and
// steep normals on a flat surface. Reconstruct the actual source texels,
// including the occlusion taps. Keep colour bilinear and the still shader
// (including its progressive sample pattern) exactly as authored.
export function motionDisplay(js,patch){
  // Use the last native progressive draws as a load measurement. Measuring
  // from the third sample skips the first double draw and allocation. If
  // the view consistently missed vsync, don't force the user to sit through
  // several more dropped frames when they begin moving the same camera.
  js=patch(js,'const refine=()=>{',`let started
    const refine=(time)=>{
      if(i===3)started=time
      if(i===this.count-1&&i>=7&&(stage.rotor||stage.rowSeat||stage.eyeline?.active||stage.seated&&!stage.walk))
        this.tracking.slow=time-started>21*(i-3)`)
  js=patch(js,'vec3 eye(vec2 uv) {',`vec3 eye(vec2 uv) {
        #ifdef TRACKING
        uv=(floor(uv/pixels)+.5)*pixels;
        #endif`)
  return patch(js,'vec3 dx=dFdx(p),dy=dFdy(p);',`
        #ifdef TRACKING
        vec3 dx=eye(st+vec2(pixels.x,0.))-p;
        vec3 dy=eye(st+vec2(0.,pixels.y))-p;
        vec3 left=p-eye(st-vec2(pixels.x,0.));
        vec3 down=p-eye(st-vec2(0.,pixels.y));
        if(abs(left.z)<abs(dx.z))dx=left;
        if(abs(down.z)<abs(dy.z))dy=down;
        #else
        vec3 dx=dFdx(p),dy=dFdy(p);
        #endif`)
}

export function motionTracking(js,patch){
  js=patch(js,'const moving=!this.eye',`const spinning=stage.rotor?.running&&stage.rotor.on.size>0
    const moving=spinning||!this.eye`)
  js=patch(js,'const link=!reset&&dt>3&&dt<99&&moving',`if(reset)this.slow=false
    // A survey upload can delay a frame. Keep the moving target during
    // this brief pause instead of flashing a single full-size draw.
    const link=!reset&&moving&&(this.slow||dt>3&&dt<99||stage.walk&&this.active&&dt<340)`)
  js=patch(js,'(this.late>=4||options.tracking===true)','(this.slow||this.late>=4||options.tracking===true)')
  // The cabin prepass is warm already. Re-probing with four full MSAA
  // frames during an upload queues GPU work behind the pointer.
  js=patch(js,'    this.active=link&&options.tracking!==false',
    '    if(stage.seated&&(stage.relight||stage.incomingLight)&&moving)this.late=4\n    this.active=link&&options.tracking!==false')
  // The shaft transforms change independently of the camera. Don't reuse
  // a previous blade position or jitter the stationary nacelle. Preserve
  // a little more spatial detail for the tightly spaced compressor blades.
  js=patch(js,'const budget=stage.radiance.exhibit.detail?820000',`const engine=spinning&&stage.finish.target.samples?1900000:1000000
    const budget=stage.rowSeat&&stage.finish.target.samples?1800000:stage.radiance.exhibit.detail?(stage.rotor?engine:820000)`)
  // Only free look and walking have warmed the single-sample depth pass.
  // Keep the desktop MSAA target for other views, including row cutaways.
  js=patch(js,'const resized=this.current?',`const samples=!stage.walk&&(stage.seated?window.LIGHT_TUNE?.relight===false:stage.rowSeat||stage.eyeline?.active)?stage.finish.target.samples:0
    const resized=this.current?.samples!==samples||this.current?`)
  js=patch(js,'this.old=fullscreen(tw,th)','this.old=samples?null:fullscreen(tw,th)')
  js=patch(js,'this.current=fullscreen(tw,th)\n    }else{',`this.current=fullscreen(tw,th)
      this.current.samples=samples
    }else if(!samples){`)
  js=patch(js,'const reuse=!resized','const reuse=!samples&&!spinning&&dt<99&&!resized')
  return patch(js,'const offset=options.trackOffset','const offset=spinning||samples?0:options.trackOffset')
}
