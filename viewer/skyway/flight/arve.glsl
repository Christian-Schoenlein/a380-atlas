varying vec4 power;
varying vec4 sprite;
#ifdef BEAMS
uniform vec2 resolution;
uniform float illuminated;
attribute vec4 beam;
void main(){
  vec3 p=position*.001;
  vec2 flatPosition=transpose(orientation())*(p.xy-valley)-eyeGeo.xy;
  flatPosition.x-=56.*floor((flatPosition.x+28.)/56.);
  vec3 line=vec3(flatPosition,p.z-eyeGeo.z)-cameraPosition*.001;
  float range=length(line);
  vec3 eye=mat3(viewMatrix)*line;
  gl_Position=projectionMatrix*vec4(eye,1.);
  gl_Position.z=gl_Position.w-.002*nearPlane;
  float ppm=resolution.y*projectionMatrix[1][1]*.0005/max(.1,-eye.z);
  float energy=illuminated*amount*(1.-day)*(.51+.49*night)*beam.x;
  energy*=1.-smoothstep(11.,20.,range);
  energy*=smoothstep(.0,.13,ppm)*(1.1+.35*smoothstep(.15,.43,ppm));
  // Extinction through the cloud slab between the lamp and the camera.
  vec3 top=groundPoint(line);
  top.xy+=orientation()*line.xy*(p.z-2.45)/max(.21,-line.z);
  top.xy-=orientation()[0]*(.011*snowTime);
  float cloud=fbm(vec3(top.xy*vec2(.012,.017),.527));
  energy*=1.-.94*smoothstep(.53,.69,cloud);
  if(beam.y>=0.){
    vec3 glass=mix(vec3(1.,.452,.102),vec3(.864,.918,1.),beam.y);
    power=vec4(glass*energy,1.);
    float core=sqrt(.525+ppm*ppm*.835);
    float spread=clamp(9.14*ppm,2.4,17.);
    sprite=vec4(1./core,1./spread,0.,ceil(spread*4.2));
  }else{
    vec2 heading=transpose(orientation())*beam.zw;
    vec3 tangent=mat3(viewMatrix)*vec3(heading,0.);
    vec2 axis=ppm*(tangent.xy+tangent.z*eye.xy/max(.1,-eye.z));
    float face=dot(heading,-line.xy)/range;
    power=vec4(energy*(.66+.78*face),energy*(.54-.68*face),0.,0.);
    sprite=vec4(2.42*axis,inversesqrt(.469+ppm*ppm*.636),ceil(7.1*ppm+8.));
  }
  gl_PointSize=sprite.w;
}
#else
float filament(vec2 p){
  float r=dot(p,p);
  return exp(-r)+.127*exp(-r*.194);
}
void main(){
  vec2 q=(gl_PointCoord-.5)*vec2(1.,-1.)*sprite.w;
  vec3 rgb;
  if(power.w>.5){
    float r=dot(q,q);
    float halo=.211*exp(-r*sprite.y*sprite.y);
    rgb=power.rgb*(1.76*filament(q*sprite.x)+halo);
  }else{
    vec2 energy=max(power.xy,vec2(0.));
    float head=filament((q-sprite.xy)*sprite.z);
    float tail=filament((q+.86*sprite.xy)*sprite.z);
    rgb=vec3(1.031,1.26,1.52)*energy.x*head+vec3(1.5,.127,.046)*energy.y*tail;
  }
  gl_FragColor=vec4(rgb,0.);
}
#endif
