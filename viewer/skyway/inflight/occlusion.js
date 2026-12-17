// The ceiling, closets and wall panels each span most of a deck. Test
// local spans of their indexed triangles, then let Three do the exact
// surface test on the spans in front of this piece of glass. No changes
// to the renderer's geometry or the ray used for measurements.
import * as T from 'three'
import {A} from '../../library.js'
import {pickedPart} from '../../placards.js'

const batch=96*3,cache=new WeakMap()
function spans(g){
  if(cache.has(g))return cache.get(g)
  const ix=g.index.array,p=g.attributes.position.array
  const boxes=new Float32Array(6*Math.ceil(ix.length/batch))
  for(let i=0,k=0;i<ix.length;i+=batch){
    const end=Math.min(ix.length,i+batch)
    let x=Infinity,y=Infinity,z=Infinity,u=-Infinity,v=-Infinity,w=-Infinity
    for(let j=i;j<end;j++){
      const a=ix[j]*3
      x=Math.min(x,p[a]);y=Math.min(y,p[a+1]);z=Math.min(z,p[a+2])
      u=Math.max(u,p[a]);v=Math.max(v,p[a+1]);w=Math.max(w,p[a+2])
    }
    boxes[k++]=x;boxes[k++]=y;boxes[k++]=z;boxes[k++]=u;boxes[k++]=v;boxes[k++]=w
  }
  cache.set(g,boxes)
  return boxes
}

export function onGlass(stage,panel,u,v){
  const caster=new T.Raycaster()
  caster.setFromCamera(new T.Vector2(u*2-1,1-v*2),stage.live)
  const glass=new T.Plane().setFromNormalAndCoplanarPoint(panel.front,panel.center)
  const distance=caster.ray.distanceToPlane(glass)
  if(!distance||distance<0)return false
  caster.far=distance+.002
  const hits=[],local=new T.Ray(),inverse=new T.Matrix4(),box=new T.Box3()
  const probe=new T.Mesh(),target=caster.ray.at(caster.far,new T.Vector3()),end=new T.Vector3()
  const fixed=!stage.assembly&&!stage.motion&&!stage.workshop&&!stage.travel&&!stage.departure
  const within=id=>{
    const b=A.items[id].box
    return b.distanceToPoint(caster.ray.origin)<=caster.far&&caster.ray.intersectsBox(b)
  }
  for(const part of stage.model.children){
    const ids=part.userData.ids,g=part.geometry
    if(!caster.layers.test(part.layers))continue
    if(fixed&&ids&&!ids.some(within))continue
    if(!fixed||!ids||part.userData.placards||!g.index||g.index.count<batch*5||
        g.morphAttributes.position||g.attributes.position.isInterleavedBufferAttribute){
      part.raycast(caster,hits)
      continue
    }
    const bounds=spans(g),range={start:0,count:batch}
    probe.geometry=Object.create(g)
    probe.geometry.drawRange=range
    probe.material=part.material
    for(let n=0;n<ids.length;n++){
      if(!within(ids[n]))continue
      if(part.isInstancedMesh){
        part.getMatrixAt(n,probe.matrixWorld)
        probe.matrixWorld.premultiply(part.matrixWorld)
      }else probe.matrixWorld.copy(part.matrixWorld)
      inverse.copy(probe.matrixWorld).invert()
      local.copy(caster.ray).applyMatrix4(inverse)
      const reach=end.copy(target).applyMatrix4(inverse).distanceTo(local.origin)
      const from=hits.length
      for(let b=0;b<bounds.length;b+=6){
        box.min.fromArray(bounds,b)
        box.max.fromArray(bounds,b+3)
        if(!local.intersectsBox(box)||box.distanceToPoint(local.origin)>reach)continue
        range.start=b/6*batch
        probe.raycast(caster,hits)
      }
      for(let i=from;i<hits.length;i++){
        hits[i].object=part
        hits[i].instanceId=n
      }
    }
  }
  const hit=hits.sort((a,b)=>a.distance-b.distance)[0]
  return !!hit&&pickedPart(hit)===panel.id&&Math.abs(glass.distanceToPoint(hit.point))<=.002
}
