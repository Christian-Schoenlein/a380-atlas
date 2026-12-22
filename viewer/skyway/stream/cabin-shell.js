import * as T from 'three'

// Distance from a single box is a poor guide to a long line of sight.
// The closed flight deck door and the returns beside it are visible
// through the next two cabins. They are separate Blender collections.
const entrance=/^(FD · (Flight deck bulkhead|Carpet and structural floor|Door •)|Flight deck approach •|M • Raised flight deck entrance header)/
export function passageWall(item){
  if(entrance.test(item.name))return 2
  // The underside of the upper deck is visible through the stairwell
  // even when a visitor has already crossed into the next cabin.
  if(item.name==='M • Ceiling & curved outboard panels')return 1
  return 0
}

// In the full installation, the pilot-rest wall stops at the higher
// cockpit floor. Return the lower door jambs to the curved M1 lining,
// including the rebate behind the narrow service panel. XYZ in metres.
// The samples are half(x,z) from section.py minus 135 mm of wall depth.
const profiles=[
  [5.12,2.658,2.706],[5.26,2.668,2.718],[5.50,2.674,2.728],
  [5.72,2.665,2.725],[5.96,2.635,2.701],[6.20,2.588,2.659],
  [6.44,2.526,2.602],[6.68,2.451,2.532],[6.92,2.364,2.449],
  [7.16,2.266,2.355],[7.40,2.157,2.250],[7.64,2.035,2.132],
  [7.88,1.899,2.001],[8.04,1.798,1.905]
]
export function buildReturn(){
  const pos=[],normal=[],finish=[],access=[],index=[]
  const a=new T.Vector3(),b=new T.Vector3(),c=new T.Vector3()
  function quad(p,q,r,s,side,coat,ao){
    a.fromArray(p);b.fromArray(q).sub(a);c.fromArray(r).sub(a)
    const n=b.cross(c).normalize().multiplyScalar(127*side).round()
    const base=finish.length
    for(const point of [p,q,r,s]){
      pos.push(...point);normal.push(n.x,n.y,n.z);finish.push(coat);access.push(ao,Math.round(ao*.51))
    }
    if(side>0)index.push(base,base+1,base+2,base,base+2,base+3)
    else index.push(base,base+2,base+1,base,base+3,base+2)
  }
  for(const s of [-1,1]){
    for(let i=1;i<profiles.length;i++){
      const [z,y,w]=profiles[i-1],[top,r,t]=profiles[i]
      const f=5.465,x=5.75
      // Behind the two door leaves and the bottom ends of the jambs.
      const inner=z<5.96?0:.428
      quad([f,s*inner,z],[f,s*y,z],[f,s*r,top],[f,s*inner,top],s,19,88)
      // Close the join between the shoulder trim and the M1 portal.
      quad([f,s*y,z],[x,s*w,z],[x,s*t,top],[f,s*r,top],s,20,186)
      const l=Math.min(2.19,y-.014),h=Math.min(2.19,r-.014)
      quad([5.525,s*l,z],[5.525,s*(y+.027),z],[5.525,s*(r+.027),top],[5.525,s*h,top],s,i===1?19:20,178)
    }
  }
  const g=new T.BufferGeometry()
  g.setAttribute('position',new T.Float32BufferAttribute(pos,3))
  g.setAttribute('normal',new T.Int8BufferAttribute(normal,3,true))
  g.setAttribute('finish',new T.Uint16BufferAttribute(finish,1))
  g.setAttribute('access',new T.Uint8BufferAttribute(access,2,true))
  g.setIndex(index)
  return g
}

// Use the same physical material, night slot, picking ID and contact
// lighting as the stairs. One geometry per WebGL context across surveys.
export function fitJambs(stage,model,A){
  const front=model.children.find(obj=>{
    const ids=obj.userData.ids
    return ids?.length===1&&A.items[ids[0]].name.startsWith('Flight deck approach •')&&!obj.geometry.attributes.uv
  })
  if(!front)return
  const mesh=new T.Mesh(stage.jambs??=buildReturn(),front.material)
  mesh.userData.ids=front.userData.ids
  mesh.castShadow=front.castShadow
  mesh.receiveShadow=front.receiveShadow
  model.add(mesh)
}
