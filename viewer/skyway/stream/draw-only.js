// Only merged copies use this path. The full model keeps the source vertices
// for raycasts, labels and context. Batches live in one WebGL context, have
// immutable buffers and are rebuilt when the viewer recovers a lost context.
function release(){ this.array=null }
export function drawOnly(geometry){
  if(window.LIGHT_TUNE?.retainCPU)return geometry
  for(const a of Object.values(geometry.attributes))a.onUpload(release)
  geometry.index.onUpload(release)
  return geometry
}
