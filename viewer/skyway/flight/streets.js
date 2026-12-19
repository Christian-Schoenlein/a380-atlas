import * as T from 'three'
import {landBlend} from './land-blend.js'
import ground from './coast-common.glsl'
import {groves} from './groves.js'
import pavement from './streets.glsl'

export async function streets({base,signal,uniforms,link,scene,renderer,camera,touch}){
  const limit=AbortSignal.any?AbortSignal.any([signal,AbortSignal.timeout(24000)]):signal
  const response=await fetch(base+'blocks.bin',{signal:limit})
  if(!response.ok)throw Error('Missing local streets')
  const bytes=await response.arrayBuffer()
  if(!bytes.byteLength||bytes.byteLength%8||bytes.byteLength>1500000)throw Error('Invalid street file')
  signal.throwIfAborted()
  const records=new Int16Array(bytes)
  // Sorted by 768 m squares in coast_streets.py. Only upload when
  // a square enters or leaves the view, never per individual street.
  const districts=[]
  for(let i=0;i<records.length;i+=4){
    const x=Math.floor((records[i]+records[i+2])/3072)
    const y=Math.floor((records[i+1]+records[i+3])/3072)
    const tail=districts.at(-1)
    if(!tail||tail.x!==x||tail.y!==y)districts.push({x,y,first:i,on:false})
  }
  for(const [i,tile] of districts.entries()){
    tile.data=records.subarray(tile.first,districts[i+1]?.first)
  }
  const lines=new T.InstancedBufferAttribute(new Int16Array(records.length),4).setUsage(T.DynamicDrawUsage)
  const geometry=new T.InstancedBufferGeometry()
  geometry.setAttribute('position',new T.Float32BufferAttribute([-.5,-.5,0,.5,-.5,0,.5,.5,0,-.5,.5,0],3))
  geometry.setIndex([0,2,1,2,0,3])
  geometry.setAttribute('segment',lines)
  geometry.instanceCount=0
  const resolution=new T.Vector2(),wards={value:0}
  const common=`
    const float tau=6.28318530718;
    uniform sampler2D transport;
    uniform vec4 climate,solar;
    uniform float time;
    uniform vec3 sun;
  `+ground
  const maps={...uniforms,wards,resolution:{value:resolution}}
  const frustum=new T.Frustum(),matrix=new T.Matrix4(),point=new T.Vector3()
  function inside(east,north,radius,limit){
    const {x,y,z:c,w:s}=uniforms.chart.value
    const dx=east-23.3-x,dy=north-1.6-y
    if(dx*dx+dy*dy>limit*limit)return false
    point.set(dx*c+dy*s,dy*c-dx*s,.13-uniforms.survey.value.x)
    for(let i=0;i<4;i++)if(frustum.planes[i].distanceToPoint(point)<-radius)return false
    return true
  }
  const canopy=groves(common,maps,inside,touch)
  const road=new T.Mesh(geometry,new T.ShaderMaterial({
    uniforms:maps,
    depthWrite:false,...landBlend,
    vertexShader:'#define PAVEMENT\n'+common+pavement,fragmentShader:common+pavement
  }))
  road.frustumCulled=road.visible=false
  road.name='Local streets'
  road.renderOrder=10002
  function dispose(){
    scene.remove(road,canopy.wood)
    canopy.dispose()
    geometry.dispose()
    road.material.dispose()
  }
  try{
    const scratch=new T.Scene()
    scratch.children=[road,canopy.wood]
    await link(scratch)
    signal.throwIfAborted()
    scene.add(road,canopy.wood)
  }catch(error){dispose();throw error}
  function update(fade=0){
    wards.value=fade*Math.max(0,uniforms.localMaps.value.y)
    road.visible=wards.value*uniforms.climate.value.x*uniforms.survey.value.y>.001
    if(!road.visible){canopy.update(false);return}
    renderer.getDrawingBufferSize(resolution)
    matrix.copy(camera.matrixWorldInverse)
    const e=matrix.elements
    e[12]*=.001;e[13]*=.001;e[14]*=.001
    matrix.premultiply(camera.projectionMatrix)
    frustum.setFromProjectionMatrix(matrix)
    canopy.update(true)
    let change=false
    for(const tile of districts){
      const on=inside(.768*(tile.x+.5),.768*(tile.y+.5),.752,14.57)
      if(on!==tile.on){tile.on=on;change=true}
    }
    if(change){
      let end=0
      for(const tile of districts){
        if(!tile.on)continue
        lines.array.set(tile.data,end)
        end+=tile.data.length
      }
      geometry.instanceCount=end/4
      if(end){
        lines.clearUpdateRanges()
        lines.addUpdateRange(0,end)
        lines.needsUpdate=true
      }
    }
    road.visible=geometry.instanceCount>0
  }
  return {dispose,update}
}
