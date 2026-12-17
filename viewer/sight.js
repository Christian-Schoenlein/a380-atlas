import * as T from 'three'

// Some assemblies opt out of sphere culling because a single bounding
// sphere in the parked pose can lose articulated parts. Instead, test the
// current world transforms of each rigid instance. Never discard an object
// from the shadow map, the reflected eye or the pick geometry.
const bounds=new WeakMap(),relative=new WeakMap()
const unit=new T.Matrix4(),instance=new T.Matrix4()
const projection=new T.Matrix4(),frame=new T.Frustum()

// Relative shape keys can deform the wing in several directions at
// once. Enclose the sum of *all* displacements, including negative
// weights, before testing a rigid instance transform. Independent morph
// textures stay on the unculled path.
function deformation(g,mesh,row){
  const weights=mesh.morphTargetInfluences
  if(!weights||mesh.morphTexture||!g.morphTargetsRelative)return null
  let data=relative.get(g)
  if(!data){
    const bounds=a=>new T.Box3().setFromBufferAttribute(a)
    data={base:bounds(g.attributes.position),keys:g.morphAttributes.position.map(bounds)}
    relative.set(g,data)
  }
  if(!row.weights||row.weights.some((a,i)=>weights[i]!==a)){
    row.weights=weights.slice()
    row.version=-1
    const box=(row.extent??=new T.Box3()).copy(data.base)
    for(let i=0;i<weights.length;i++){
      const a=weights[i]
      if(!a)continue
      const {min,max}=data.keys[i]
      box.min.addScaledVector(a>0?min:max,a)
      box.max.addScaledVector(a>0?max:min,a)
    }
  }
  return row.extent
}

function visible(mesh){
  const g=mesh.geometry
  const morph=g.morphAttributes.position?.length
  const n=mesh.isInstancedMesh?mesh.count:1
  let row=bounds.get(mesh)
  if(!row){
    if(!g.boundingBox&&!morph)g.computeBoundingBox()
    row={matrix:new T.Matrix4(),boxes:[],version:-1}
    bounds.set(mesh,row)
  }
  const local=morph?deformation(g,mesh,row):g.boundingBox
  if(!local)return true
  const version=mesh.instanceMatrix?.version??0
  if(row.version!==version||row.boxes.length!==n||!row.matrix.equals(mesh.matrixWorld)){
    row.matrix.copy(mesh.matrixWorld)
    row.version=version
    row.boxes.length=n
    for(let i=0;i<n;++i){
      const box=row.boxes[i]??=new T.Box3()
      if(mesh.isInstancedMesh){
        mesh.getMatrixAt(i,instance)
        unit.multiplyMatrices(row.matrix,instance)
      }else unit.copy(row.matrix)
      box.copy(local).applyMatrix4(unit).expandByScalar(.0004)
    }
  }
  for(const box of row.boxes)if(frame.intersectsBox(box))return true
  return false
}

export function clipSight(stage,eye,hidden){
  // Include a guard band for the subpixel offsets in Finish.settle().
  const e=projection.copy(eye.projectionMatrix).elements
  const w=Math.max(.90,1.-4./Math.max(1.,stage.width))
  const h=Math.max(.90,1.-4./Math.max(1.,stage.height))
  for(let i=0;i<16;i+=4){e[i]*=w;e[i+1]*=h}
  frame.setFromProjectionMatrix(projection.multiply(eye.matrixWorldInverse))
  stage.model.updateMatrixWorld()
  for(const mesh of stage.model.children){
    if(!mesh.visible||!mesh.layers.isEnabled(0)||visible(mesh))continue
    hidden.push(mesh)
    mesh.layers.disable(0)
  }
}
