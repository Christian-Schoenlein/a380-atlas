import {Matrix4,PerspectiveCamera,Vector3,MathUtils} from 'three'
import {pose,flying} from './director.js'
import edge from './extent.json' with {type:'json'}

// The dock can occupy a third of a phone in landscape. Constrain the
// default overview by its measured top edge. A visitor remains free to
// pan or zoom past that frame. Only do this survey on a resize or switch.
export function overview(kind,aspect,height,dockTop){
  const view=flying(aspect,kind)
  if(kind==='flight'||!(height>0&&dockTop>0))return view
  const camera=new PerspectiveCamera()
  pose(camera,{...view,sx:0,sy:0,width:1})
  const m=new Matrix4().multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse)
  const p=new Vector3()
  let left=Infinity,top=Infinity,right=-Infinity,bottom=-Infinity
  for(const point of edge[kind]){
    p.fromArray(point).applyMatrix4(m)
    left=Math.min(left,p.x*.5)
    right=Math.max(right,p.x*.5)
    top=Math.min(top,-p.y*.5)
    bottom=Math.max(bottom,-p.y*.5)
  }
  const pad=MathUtils.clamp(height*.024,7,28)
  const y0=aspect>1.3?.051:Math.max(.066,Math.min(.125,70/height))
  const y1=Math.max(y0+.24,(dockTop-pad)/height)
  const width=view.width=Math.max(view.width,(bottom-top)*aspect/(y1-y0),(right-left)/.94)
  view.sx=MathUtils.clamp(view.sx||0,right/width-.47,left/width+.47)
  view.sy=MathUtils.clamp(view.sy||0,(y0-.5)/aspect-top/width,(y1-.5)/aspect-bottom/width)
  return view
}
