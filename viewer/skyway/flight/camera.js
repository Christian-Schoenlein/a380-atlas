import * as T from 'three'
const V=T.Vector3, Z=new V(0,0,1)

export function sensor(camera,width,x=0,y=0){
  camera.fov=2*Math.atan(.5*width/camera.aspect)*180/Math.PI
  const w=1024,h=w/camera.aspect
  camera.setViewOffset(w,h,x*w,-y*w,w,h)
  camera.updateProjectionMatrix()
  camera.updateMatrixWorld(true)
}

export function marker(cam,record,scale=1,sx=0,sy=0){
  const m=new T.Matrix4().fromArray(record.world)
  cam.position.setFromMatrixPosition(m)
  cam.quaternion.setFromRotationMatrix(m)
  cam.near=24
  cam.far=640
  sensor(cam,36/(scale*record.lens),scale*record.sx+sx,scale*record.sy+sy)
}
export function quarter(cam,eye,target,width,bank=0,sx=0,sy=0){
  cam.up.copy(Z)
  cam.position.fromArray(eye)
  cam.lookAt(new V().fromArray(target))
  cam.rotateZ(bank)
  cam.near=Math.max(.15,cam.position.distanceTo(new V().fromArray(target))*.1)
  cam.far=750
  sensor(cam,width/cam.position.distanceTo(new V().fromArray(target)),sx,sy)
}
