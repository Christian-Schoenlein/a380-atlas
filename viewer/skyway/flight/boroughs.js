import * as T from 'three'
import ground from './coast-common.glsl'
import buildings from './boroughs.glsl'

// Only submit the blocks inside the lens. With a wide window view, skip
// the small homes whose walls project to a fraction of a pixel.
function districts(records){
  const blocks=[]
  for(let i=0,end=0;i<records.length;i=end){
    const x=Math.floor((records[i]-32768)/400)
    const y=Math.floor((records[i+1]-32768)/400)
    end=i+4
    while(end<records.length&&Math.floor((records[end]-32768)/400)===x&&
      Math.floor((records[end+1]-32768)/400)===y)end+=4
    const lots=records.subarray(i,end)
    const key=[]
    for(let j=0;j<lots.length;j+=4){
      const size=lots[j+2],z=(lots[j+3]>>8)&127
      if(z>=11||(size&255)*(size>>8)>=730)key.push(lots[j],lots[j+1],size,lots[j+3])
    }
    const distant=key.length===lots.length?lots:key.length?new Uint16Array(key):null
    blocks.push({x:(x+.5)*.4-23.3,y:(y+.5)*.4-1.6,lots,distant,draw:null})
  }
  return blocks
}

export async function boroughs({base,signal,uniforms,link,scene,camera,touch}){
  const limit=AbortSignal.any?AbortSignal.any([signal,AbortSignal.timeout(24000)]):signal
  const response=await fetch(base+'boroughs.bin',{signal:limit})
  if(!response.ok)throw Error('Missing approach buildings')
  const bytes=await response.arrayBuffer()
  if(!bytes.byteLength||bytes.byteLength%8||bytes.byteLength>2200000)throw Error('Invalid building survey')
  signal.throwIfAborted()
  const records=new Uint16Array(bytes)
  const cells=districts(records)
  const parcel=new T.InstancedBufferAttribute(new Uint16Array(records.length),4).setUsage(T.DynamicDrawUsage)
  const geometry=new T.InstancedBufferGeometry()
  // Four walls, gables, pitched or industrial roof and a soft ground shadow.
  geometry.setAttribute('position',new T.Float32BufferAttribute([
    -.5,-.5,0, .5,-.5,0, .5,.5,0, -.5,.5,0,
    -.5,-.5,1, .5,-.5,1, .5,.5,1, -.5,.5,1, -.5,0,2, .5,0,2,
    -.5,-.5,-1, .5,-.5,-1, .5,.5,-1, -.5,.5,-1],3))
  geometry.setIndex([0,1,5,0,5,4, 1,2,6,1,6,5, 2,3,7,2,7,6, 3,0,4,3,4,7,
    4,8,7,5,6,9, 4,5,9,4,9,8, 8,9,6,8,6,7, 10,11,12,10,12,13])
  geometry.setAttribute('parcel',parcel)
  geometry.instanceCount=0
  const distance={value:0}
  const common=`
    const float tau=6.28318530718;
    uniform sampler2D transport;
    uniform vec4 climate,solar;
    uniform float time;
    uniform vec3 sun;
  `+ground+buildings
  const material=new T.ShaderMaterial({uniforms:{...uniforms,houses:distance},
    vertexShader:'#define BUILDINGS\n'+common,fragmentShader:common,
    blending:T.CustomBlending,blendSrc:T.SrcAlphaFactor,blendDst:T.OneMinusSrcAlphaFactor})
  const town=new T.Mesh(geometry,material)
  town.frustumCulled=town.visible=false
  town.renderOrder=10004
  town.name='New Jersey'
  function dispose(){
    scene.remove(town)
    material.dispose()
    geometry.dispose()
  }
  try{
    const scratch=new T.Scene()
    scratch.children=[town]
    await link(scratch)
    signal.throwIfAborted()
    scene.add(town)
  }catch(error){dispose();throw error}

  const matrix=new T.Matrix4(),frustum=new T.Frustum()
  const center=new T.Vector3()
  function update(){
    town.visible=false
    const survey=uniforms.survey.value
    if(survey.y*uniforms.climate.value.x<.0001)return
    const {x,y,z:c,w:s}=uniforms.chart.value
    // Projection spans metres on the aircraft and km on the chart.
    // Use just the four lateral planes, as in the custom far-depth shader.
    matrix.copy(camera.matrixWorldInverse)
    const e=matrix.elements
    e[12]*=.001;e[13]*=.001;e[14]*=.001
    matrix.premultiply(camera.projectionMatrix)
    frustum.setFromProjectionMatrix(matrix)
    // Tie roof detail to lens angle. Adaptive resolution changes while
    // panning should never move the edge of a visible neighbourhood.
    const magnification=camera.projectionMatrix.elements[5]
    const range=distance.value=T.MathUtils.clamp(1.95*magnification,touch?3.9:4.7,touch?6.5:8.6)
    let changed=false
    for(const cell of cells){
      const dx=cell.x-x,dy=cell.y-y
      const r2=dx*dx+dy*dy
      let draw=r2<(range+.5)**2?cell.lots:r2<29*29?cell.distant:null
      if(draw){
        center.set(dx*c+dy*s,dy*c-dx*s,.09-survey.x)
        for(let i=0;i<4;i++)if(frustum.planes[i].distanceToPoint(center)<-.53){
          draw=null;break
        }
      }
      if(draw!==cell.draw){cell.draw=draw;changed=true}
    }
    if(changed){
      let n=0
      for(const cell of cells)if(cell.draw){
        parcel.array.set(cell.draw,n)
        n+=cell.draw.length
      }
      geometry.instanceCount=n/4
      if(n){
        parcel.clearUpdateRanges()
        parcel.addUpdateRange(0,n)
        parcel.needsUpdate=true
      }
    }
    town.visible=geometry.instanceCount>0
  }
  return {dispose,update}
}
