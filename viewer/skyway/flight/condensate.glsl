// Bake a moving volume once, in metres relative to the centre of the aircraft.
// R is extinction, G and B are its sunlit and skylit fractions. Interpolating
// premultiplied terms keeps the thin edge of a curl bright.
uniform highp sampler3D vapor;
uniform float height;
varying vec2 corner;
float noiseAt(vec3 p){
  return textureLod(vapor,p,0.).r-.5;
}
float puff(vec3 d){
  vec3 c=vec3(mat2(-.577,.817,-.817,-.577)*d.xy,d.z);
  float q=length((c-vec3(-39.,-8.,-9.))*vec3(.039,.039,.063));
  float e=length((c-vec3(-20.,-17.,-16.))*vec3(.051,.07,.075));
  float b=length((c-vec3(21.,-38.,-26.))*vec3(.035,.071,.069));
  float h=length((c-vec3(36.,44.,-16.))*vec3(.038,.044,.058));
  float raw=1.-min(min(q,e),min(b,h));
  if(raw<-.54)return 0.;
  vec3 st=d*.00186+vec3(.417,.821,.163);
  float f=noiseAt(st)*.85+noiseAt(st*2.15+.28)*.49+noiseAt(st*4.74)*.32
    +noiseAt(st*9.67)*.21+noiseAt(st*21.35)*.13+noiseAt(st*42.1)*.056;
  return smoothstep(-.066,.7,raw+f);
}
void main(){
  vec3 p=vec3(corner.x*82.,corner.y*94.,height);
  float edge=smoothstep(.0,.11,1.-max(abs(corner.x),abs(corner.y)));
  float water=puff(p)*edge*smoothstep(-54.,-43.,height);
  if(water<=.0001){gl_FragColor=vec4(0.);return;}
  vec3 beam=vec3(.7518,-.6593,-.02);
  float optical=.34*puff(p+beam*1.2)+.68*puff(p+beam*3.6)+puff(p+beam*7.)
    +1.62*puff(p+beam*13.)+2.*puff(p+beam*23.);
  float up=puff(p+vec3(.0,.0,7.)),top=puff(p+vec3(0.,0.,15.));
  float fill=clamp(.592+.021*(p.z+6.)-.246*up-.195*top+.24*noiseAt((p+vec3(35.,0.,6.))*.005),0.,1.);
  float light=exp(-.76*optical);
  gl_FragColor=water*vec4(1.,light*(.44+.56*min(1.,light*2.1)),fill,exp(-up-top*1.8));
}
