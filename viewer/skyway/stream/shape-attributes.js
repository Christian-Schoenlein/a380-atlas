import * as T from 'three'

// For selection, the inspector and Three must get precisely the same floats
// from a vertex as the original uncompressed BufferAttribute would return.
class ShapeAxis extends T.InterleavedBufferAttribute{
  constructor(buffer,field,layer,normal){
    super(buffer,3,0,false)
    this.field=field
    this.axis=layer*3
    this.normal=normal
  }
  getComponent(at,component){
    const {count,layers,data,units}=this.field
    const a=4*(at+this.axis/3*count)
    if(!this.normal)return Math.fround((data[a+component]-32768)*units[this.axis+component])
    const tag=data[a+3]
    return tag?Math.fround((data[4*(count*layers+tag-1)+component]-128)/63.5):0
  }
  getX(at){return this.getComponent(at,0)}
  getY(at){return this.getComponent(at,1)}
  getZ(at){return this.getComponent(at,2)}
}

export function assignShapes(geometry,field){
  if(!field)return 0
  const {data,count,layers}=field
  const positions=[],normals=[]
  for(let t=0;t<layers;t++){
    const buffer=new T.InterleavedBuffer(data.subarray(t*count*4,(t+1)*count*4),4)
    positions.push(new ShapeAxis(buffer,field,t,false))
    normals.push(new ShapeAxis(buffer,field,t,true))
  }
  geometry.morphTargetsRelative=true
  geometry.morphAttributes.position=positions
  geometry.morphAttributes.normal=normals
  return data.byteLength+field.units.byteLength
}
