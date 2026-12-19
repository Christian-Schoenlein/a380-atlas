import * as T from 'three'

// Use screen-facing quads so the glow can cross the viewport edge
// and keep its projected size independently of GL point-size limits.
export function haloGeometry(centres){
  const geometry=new T.InstancedBufferGeometry()
  geometry.setAttribute('position',new T.Float32BufferAttribute([-1,-1,0,1,-1,0,-1,1,0,1,1,0],3))
  geometry.setAttribute('fixture',new T.InstancedBufferAttribute(centres,3))
  geometry.setIndex([0,1,2,2,1,3])
  geometry.instanceCount=centres.length/3
  return geometry
}

export const haloVertex=`
  attribute vec3 fixture;
  uniform float pixels;
  varying vec2 offset;
  float pxPerMetre(vec4 view){
    return .5*pixels*abs(projectionMatrix[1].y)/max(1.,-view.z);
  }
  void halo(vec4 view,float bias,float diameter){
    vec4 projected=projectionMatrix*view;
    // Bias only depth past the surface of the lens. Projecting an
    // offset point instead would make its centre slide with the camera.
    view.z+=bias;
    gl_Position=projectionMatrix*view;
    gl_Position.xy=projected.xy*(gl_Position.w/max(.001,projected.w));
    float aspect=projectionMatrix[0].x/projectionMatrix[1].y;
    gl_Position.xy+=position.xy*vec2(aspect,1.)*diameter*gl_Position.w/pixels;
    offset=position.xy*.5;
  }`
