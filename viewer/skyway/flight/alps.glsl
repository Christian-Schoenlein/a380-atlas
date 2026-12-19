uniform highp sampler2D terrain;
uniform highp sampler3D vapor;
uniform vec4 eyeGeo;
uniform float day,night,sweep,amount,nearPlane;
varying vec3 geo,ray;

vec4 samplePeak(vec2 xy){
  vec2 p=vec2(xy.x+7.,10.-xy.y);
  vec2 texel=sign(p)*(min(abs(p),14.)/.025+max(abs(p)-14.,0.)/.15);
  return textureLod(terrain,(texel+832.5)/1664.,0.);
}
float level(vec2 xy){
  return dot(samplePeak(xy).rg,vec2(256.,1.))*.255;
}
