import * as T from 'three'
import {landBlend} from './land-blend.js'
import common from './alps.glsl'
import buildings from './alps-chalets.glsl'

// A village is a single draw. Reject groups beyond the current lens
// before sending any of their buildings to the phone.
export async function chalets({base,signal,uniforms,link,scene}){
  const limit=AbortSignal.any?AbortSignal.any([signal,AbortSignal.timeout(24000)]):signal
  const response=await fetch(base+'chalets.bin',{signal:limit})
  if(!response.ok)throw Error('Missing Chamonix survey')
  const bytes=await response.arrayBuffer()
  if(!bytes.byteLength||bytes.byteLength%8||bytes.byteLength>512000)throw Error('Invalid Chamonix survey')
  signal.throwIfAborted()
  const records=new Int16Array(bytes)
  const tiles=new Map()
  const side=384,occupied=new Uint8Array(side*side)
  const {data:height,width}=uniforms.terrain.value.image
  for(let i=0;i<records.length;i+=4){
    const east=records[i],north=records[i+1]
    const x=Math.floor(east/640),y=Math.floor(north/640),key=x*128+y
    if(!tiles.has(key))tiles.set(key,{x:.64*(x+.5)+7,y:.64*(y+.5)-10,lots:[],low:5,high:0,shown:false})
    const tile=tiles.get(key)
    tile.lots.push(east,north,records[i+2],records[i+3])
    // All buildings lie in the central 25 m grid. Keep generous bounds
    // around its measured heights when rejecting a group of rooftops.
    const u=Math.round((east+7000)/25)+width/2,v=Math.round((10000-north)/25)+width/2
    const j=4*(u+width*v),z=(32*height[j]+.125*height[j+1])*.001
    tile.low=Math.min(tile.low,z-.16)
    tile.high=Math.max(tile.high,z+.16)
    const col=Math.floor(side*(.5+(east+6000)/22000)),row=Math.floor(side*(.5+(north-7600)/22000))
    if(col>=0&&col<side&&row>=0&&row<side)occupied[row*side+col]=255
  }
  for(const tile of tiles.values()){
    tile.lots=new Int16Array(tile.lots)
    tile.floors=new Float32Array(3*tile.lots.length/4)
  }
  const map=new T.DataTexture(occupied,side,side,T.RedFormat)
  map.generateMipmaps=true
  map.magFilter=T.LinearFilter
  map.minFilter=T.LinearMipmapLinearFilter
  map.needsUpdate=true
  const parcels=new T.InstancedBufferAttribute(new Int16Array(records.length),4).setUsage(T.DynamicDrawUsage)
  const footing=new T.InstancedBufferAttribute(new Float32Array(3*records.length/4),3).setUsage(T.DynamicDrawUsage)
  const geometry=new T.InstancedBufferGeometry()
  // Walls, gables, pitched roof and the moving shadow.
  // Reconstruct flat normals from the sides in the fragment shader.
  geometry.setAttribute('position',new T.Float32BufferAttribute([
    -.5,-.5,0, .5,-.5,0, .5,.5,0, -.5,.5,0,
    -.5,-.5,1, .5,-.5,1, .5,.5,1, -.5,.5,1, -.5,0,2, .5,0,2,
    -.5,-.5,-1, .5,-.5,-1, .5,.5,-1, -.5,.5,-1],3))
  geometry.setIndex([0,1,5,0,5,4, 1,2,6,1,6,5, 2,3,7,2,7,6, 3,0,4,3,4,7,
    4,8,7,5,6,9, 4,5,9,4,9,8, 8,9,6,8,6,7, 10,11,12,10,12,13])
  geometry.setAttribute('parcel',parcels)
  geometry.setAttribute('footing',footing)
  geometry.instanceCount=0
  const material=new T.ShaderMaterial({uniforms,vertexShader:'#define ROOFS\n'+common+buildings,
    fragmentShader:common+buildings,...landBlend})
  const town=new T.Mesh(geometry,material)
  town.name='Chamonix valley'
  town.visible=town.frustumCulled=false
  town.renderOrder=10003
  function dispose(){
    scene.remove(town)
    geometry.dispose()
    material.dispose()
    map.dispose()
  }
  try{
    const scratch=new T.Scene()
    scratch.children=[town]
    await link(scratch)
    signal.throwIfAborted()
    scene.add(town)
    uniforms.villages.value=1
    uniforms.villageMap.value=map
  }catch(error){dispose();throw error}

  const bounds=new T.Box3()
  function update(view,eye,chart){
    town.visible=false
    if(!view)return
    const c=Math.cos(eye.w),s=Math.sin(eye.w)
    let changed=false
    for(const tile of tiles.values()){
      const {x,y,low,high}=tile
      let a=x*c+y*s
      const b=y*c-x*s
      a-=56*Math.round((a-eye.x)/56)
      bounds.min.set(a-.6,b-.6,low)
      bounds.max.set(a+.6,b+.6,high)
      const visible=(a-eye.x)**2+b*b<17**2&&view.intersectsBox(bounds)
      if(visible&&tile.chart!==chart){
        chart.fit(height,tile.lots,tile.floors)
        tile.chart=chart
        changed=true
      }
      if(tile.shown!==visible){tile.shown=visible;changed=true}
    }
    if(changed){
      let n=0
      for(const {shown,lots,floors} of tiles.values())if(shown){
        parcels.array.set(lots,n)
        footing.array.set(floors,3*n/4)
        n+=lots.length
      }
      geometry.instanceCount=n/4
      if(n){
        parcels.clearUpdateRanges()
        parcels.addUpdateRange(0,n)
        parcels.needsUpdate=true
        footing.clearUpdateRanges()
        footing.addUpdateRange(0,3*n/4)
        footing.needsUpdate=true
      }
    }
    town.visible=geometry.instanceCount>0
  }
  return {dispose,update}
}
