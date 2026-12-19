// Crowns grow from the red / near IR vegetation channel. Centre positions
// are fixed in the UTM chart, including while the aircraft is banking.
uniform highp sampler3D vapor;
varying vec4 tint;
varying vec4 shape;
varying vec3 light;
#ifdef SAPLINGS
attribute vec2 square;
uniform sampler2D harbour,approach,bankView;
uniform vec4 bank;
uniform vec3 skies;
uniform float wards,dusk;
uniform vec2 resolution;
void main(){
  vec2 root=position.xy+square;
  vec3 seed=fract(vec3(root.xyx)*vec3(.1031,.1030,.0973));
  seed+=dot(seed,seed.yzx+33.33);
  vec3 kind=fract((seed.xxy+seed.yxx)*seed.zyx);
  vec2 local=.001*(root+(kind.xy-.5)*22.7);
  vec2 fine=.5+atan(local/8.)*vec2(.43478261,-.43478261);
  vec2 land=textureLod(approach,fine,0.).rg;
  float canopy=smoothstep(.178,.591,land.x);
  float tree=smoothstep(.0,.234,canopy-.61*kind.x);
  gl_PointSize=1.;
  gl_Position=vec4(0.,0.,2.,1.);
  if(tree<=.001)return;
  vec2 km=local-vec2(23.3,1.6);
  vec2 r=mat2(chart.z,-chart.w,chart.w,chart.z)*(km-chart.xy);
  float soil=max(0.,textureLod(harbour,harbourUV(km),2.64).a*1.02-.384);
  float radius=2.87+2.385*land.x+5.11*kind.z*kind.z;
  vec3 line=vec3(r,soil+.00162*radius-survey.x-dot(r,r)/12742.)-.001*cameraPosition;
  vec3 eye=mat3(viewMatrix)*line;
  gl_Position=projectionMatrix*vec4(eye,1.);
  gl_Position.z=gl_Position.w-.002*max(2.4,survey.z);
  if(max(abs(gl_Position.x),abs(gl_Position.y))>gl_Position.w*1.05||eye.z>=-.05){
    gl_Position=vec4(0.,0.,2.,1.);
    return;
  }
  vec3 d=normalize(line);
  float size=resolution.y*projectionMatrix[1].y*.0005*radius/max(.05,-eye.z);
  float alpha=wards*tree*smoothstep(.49,1.39,size)*(1.-smoothstep(8.43,9.52,length(local)));
  alpha*=approachWeight(km,d)*climate.x*(1.-dusk)*(1.-skies.y);
  alpha*=1.-smoothstep(6.6,10.97,length(r));
  if(alpha<.001){gl_Position=vec4(0.,0.,2.,1.);return;}
  alpha*=pow(max(0.,1.-cumulus(d).g),2.32);
  if(bank.z>.001)alpha*=1.-textureLod(bankView,.5+.5*gl_Position.xy/gl_Position.w,0.).a;
  float cloud=cumulus(normalize(d+vec3(sun.xy,0.)*.195)).g;
  vec3 leaf=mix(vec3(.115,.215,.137),vec3(.278,.369,.166),kind.y);
  leaf*=.55+.807*land.g+.26*kind.y;
  leaf*=1.-.49*cloud;
  light=mat3(viewMatrix)*sun;
  gl_PointSize=ceil(size*2.52+1.);
  shape=vec4(gl_PointSize/max(size,.35),kind.xy,groundFog(length(line)));
  tint=vec4(leaf,alpha);
}
#else
void main(){
  vec2 p=(gl_PointCoord-.5)*vec2(1.,-1.)*shape.x;
  vec3 st=vec3(shape.yz+p*.064,.415);
  float tuft=textureLod(vapor,st,0.).r-.5;
  float sprigs=textureLod(vapor,st*3.13,0.).r-.5;
  float leaf=.739*tuft+.46*sprigs;
  float radius=dot(p,p)+.13*sin(9.*p.x+11.*shape.y)*cos(8.*p.y+21.*shape.z);
  float w=clamp(.19*shape.x,.075,.39);
  float alpha=tint.w*(1.-smoothstep(.831-w,.831+w,radius-leaf));
  vec3 n=vec3(p,sqrt(max(.0,1.-radius)));
  float key=max(.0,dot(n,light)+.805*tuft);
  vec3 col=tint.rgb*(.41+.74*key+.42*leaf+.34*sprigs);
  col*=1.-.22*radius;
  col=mix(col,vec3(.621,.737,.869),shape.w);
  gl_FragColor=vec4(col,alpha);
}
#endif
