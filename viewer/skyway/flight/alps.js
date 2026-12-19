import * as T from 'three'
import {landBlend} from './land-blend.js'
import common from './alps.glsl'
import paint from './alps-paint.glsl'
import {arve} from './arve.js'
import {chalets} from './alps-chalets.js'
import spindrift from './spindrift.glsl'
import {gridLayout} from './alpine-grid.js'
import {survey} from './alpine-survey.js'

const size=1664
const frame=()=>new Promise(resolve=>requestAnimationFrame(resolve))

function trace(data,signal){
  return new Promise(resolve=>{
    const worker=new Worker(new URL('./air/alps-worker.js',location.href))
    const cancel=()=>finish(null)
    function finish(output){
      signal.removeEventListener('abort',cancel)
      worker.terminate()
      resolve(output)
    }
    signal.addEventListener('abort',cancel,{once:true})
    worker.onmessage=event=>finish(event.data)
    worker.onerror=cancel
    worker.onmessageerror=cancel
    try{worker.postMessage(data)}
    catch{cancel()}
  })
}

async function relief(base,signal){
  const limit=AbortSignal.any?AbortSignal.any([signal,AbortSignal.timeout(24000)]):signal
  const response=await fetch(base+'mont-blanc.dem',{signal:limit})
  if(!response.ok)throw Error('Missing Mont Blanc relief')
  const stream=response.body.pipeThrough(new DecompressionStream('gzip'))
  const data=new Uint8Array(await new Response(stream).arrayBuffer())
  if(data.length!==2*size*size)throw Error('Incomplete Mont Blanc relief')
  limit.throwIfAborted()
  let maps=await trace(data,limit).catch(()=>null)
  signal.throwIfAborted()
  if(!maps){
    // A disabled or missing worker must not block a flight. Reuse
    // the same scans in short slices between animation frames.
    const job=survey(data)
    let start=performance.now()
    for(;;){
      const step=job.next()
      if(step.done){maps=step.value;break}
      if(performance.now()-start>4){
        await frame()
        signal.throwIfAborted()
        start=performance.now()
      }
    }
  }
  const terrain=new T.DataTexture(maps.relief,size,size)
  const horizon=new T.DataTexture(maps.skyline,size,size,T.RGFormat)
  for(const map of [terrain,horizon]){
    map.magFilter=map.minFilter=T.LinearFilter
    map.needsUpdate=true
  }
  return {terrain,horizon}
}

function repeatMap(pixels,n){
  const map=new T.DataTexture(new Uint8Array(pixels.buffer),n,n)
  map.wrapS=map.wrapT=T.RepeatWrapping
  map.generateMipmaps=true
  map.minFilter=T.LinearMipmapLinearFilter
  map.anisotropy=4
  map.magFilter=T.LinearFilter
  map.needsUpdate=true
  return map
}

// A periodic, folded heightfield for ledges below the DEM resolution.
// Store gradients and curvature with the height so hardware mip filtering
// smooths the exposed rock and the snow line together in the distance.
function crags(){
  const n=512,field=new Float32Array(n*n),pixels=new Uint8ClampedArray(n*n*4)
  const at=(x,y)=>field[(x&511)+n*(y&511)]
  let seed=341509
  function jitter(){
    seed^=seed<<13;seed^=seed>>>17;seed^=seed<<5
    return seed/2147483648
  }
  for(let y=0;y<n;y+=32)for(let x=0;x<n;x+=32)field[y*n+x]=jitter()
  let amplitude=.6
  for(let d=16;d>=1;d/=2){
    for(let y=d;y<n;y+=2*d)for(let x=d;x<n;x+=2*d){
      field[y*n+x]=.25*(at(x-d,y-d)+at(x+d,y-d)+at(x-d,y+d)+at(x+d,y+d))+amplitude*jitter()
    }
    for(let y=0;y<n;y+=d)for(let x=(y+d)%(2*d);x<n;x+=2*d){
      field[y*n+x]=.25*(at(x-d,y)+at(x+d,y)+at(x,y-d)+at(x,y+d))+amplitude*.72*jitter()
    }
    amplitude*=.57
  }
  for(let i=0;i<field.length;i++)field[i]=-Math.abs(field[i])
  for(let y=0;y<n;y++)for(let x=0;x<n;x++){
    const i=4*(y*n+x),l=at(x-1,y),r=at(x+1,y),t=at(x,y-1),b=at(x,y+1)
    pixels[i]=128+690*(l-r)
    pixels[i+1]=128+690*(t-b)
    pixels[i+2]=240+210*at(x,y)
    pixels[i+3]=128+520*(4*at(x,y)-l-r-t-b)
  }
  return repeatMap(pixels,n)
}

// An optically filtered fir canopy. Rasterise cone heights and the
// afternoon shadow of every crown once. Separate direct light from
// overcast colour, so the forest can follow the same sky as the snow.
function pines(){
  const n=512,pixels=new Uint8ClampedArray(n*n*4)
  const index=(x,y)=>4*((x&511)+n*(y&511))
  let seed=718237
  function noise(){
    seed^=seed<<13;seed^=seed>>>17;seed^=seed<<5
    return (seed>>>0)/4294967296
  }
  for(let i=0;i<9600;i++){
    const u=n*noise(),v=n*noise(),r=1.8+3.1*noise(),h=97+28*r+25*noise(),species=noise()
    for(let y=Math.ceil(v-r);y<v+r;y++)for(let x=Math.ceil(u-r);x<u+r;x++){
      const d=Math.sqrt((x-u)**2+(y-v)**2)/r
      const k=index(x,y),z=h*(1.025-.63*d+.104*noise())
      if(d>1||z<pixels[k+1])continue
      pixels[k]=124-117*(x-u)/r+42*noise()
      pixels[k+1]=z
      pixels[k+2]=species*255
    }
  }
  for(let y=0;y<n;y++){
    let horizon=0
    for(let x=-48;x<n;x++){
      const k=index(x,y),z=pixels[k+1]
      horizon=Math.max(z,horizon-6.15)
      pixels[k+3]=255-3.05*(horizon-z)
    }
  }
  return repeatMap(pixels,n)
}

// Align the mesh with the flight path. A common set of X and Y edges
// places extra vertices over the massif without T-junctions or changes
// in tessellation as the camera moves. Three copies cover the horizon.
function grid(touch){
  const count=touch?11:17
  const patch=new T.PlaneGeometry(1,1,count,count)
  const geometry=new T.InstancedBufferGeometry()
  geometry.setIndex(patch.index)
  geometry.setAttribute('position',patch.attributes.position)
  const span=new T.InstancedBufferAttribute(new Float32Array(3*36*44*4),4).setUsage(T.DynamicDrawUsage)
  geometry.setAttribute('span',span)
  let chart
  const patches=[]
  let angle
  function layout(bearing){
    angle=bearing
    patches.length=0
    chart=gridLayout(bearing,count)
    const {xs,ys}=chart
    for(let strip=-1;strip<=1;strip++)for(let j=1;j<ys.length;j++)for(let i=1;i<xs.length;i++){
      patches.push(new T.Box3(
        new T.Vector3(xs[i-1]+56*strip,ys[j-1],0),
        new T.Vector3(xs[i]+56*strip,ys[j],5)))
    }
  }

  // Test in track coordinates against the same infinite projection as the shader.
  const view=new T.Frustum(),matrix=new T.Matrix4(),local=new T.Matrix4()
  function cull(camera,eye){
    if(eye.w!==angle)layout(eye.w)
    local.set(1,0,0,-eye.x, 0,1,0,0, 0,0,1,-eye.z, 0,0,0,.001)
    matrix.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse).multiply(local)
    view.setFromProjectionMatrix(matrix)
    view.planes[4].constant=Infinity
    let n=0
    for(const box of patches){
      if(box.max.x<eye.x-52||box.min.x>eye.x+52)continue
      if(box.distanceToPoint(eye)<52&&view.intersectsBox(box))span.setXYZW(n++,box.min.x,box.min.y,box.max.x,box.max.y)
    }
    geometry.instanceCount=n
    span.clearUpdateRanges()
    if(n){span.addUpdateRange(0,n*4);span.needsUpdate=true}
    return view
  }
  return {geometry,cull,get chart(){return chart}}
}

function powder(uniforms){
  const vertices=[],slices=15
  for(let i=0;i<slices;i++){
    const z=1-(2*i+1)/slices,r=Math.sqrt(1-z*z)
    vertices.push(-r,-r,z, r,-r,z, r,r,z, -r,-r,z, r,r,z, -r,r,z)
  }
  const geometry=new T.BufferGeometry()
  geometry.setAttribute('position',new T.Float32BufferAttribute(vertices,3))
  const material=new T.ShaderMaterial({uniforms,vertexShader:'#define SLICE\n'+common+spindrift,
    fragmentShader:common+spindrift,depthWrite:false,side:T.DoubleSide,
    ...landBlend})
  const drift=new T.Mesh(geometry,material)
  drift.name='Mont Blanc · spindrift'
  drift.frustumCulled=drift.visible=false
  drift.renderOrder=10002
  return drift
}

export async function loadAlps({base,signal,renderer,link,redraw,touch,scene,camera,vapor,coverMap,detailMap,surveyMap}){
  const {terrain,horizon}=await relief(base,signal),rockMap=crags()
  await frame()
  if(signal.aborted){terrain.dispose();horizon.dispose();rockMap.dispose();signal.throwIfAborted()}
  const eye=new T.Vector4(),crownMap=pines()
  const uniforms={coverMap,detailMap,surveyMap,illuminated:{value:0},surveyed:{value:0},crownMap:{value:crownMap},mapped:{value:0},fine:{value:0},rockMap:{value:rockMap},
    villages:{value:0},villageMap:{value:terrain},flightKm:{value:0},
    horizon:{value:horizon},incidence:{value:new T.Vector3()},terrain:{value:terrain},eyeGeo:{value:eye},vapor:{value:vapor},
    day:{value:0},night:{value:0},sweep:{value:0},amount:{value:0},nearPlane:{value:0},snowTime:{value:0}}
  const mesh=grid(touch),{geometry,cull}=mesh
  const vertexShader=common+`
    // The colour pass tests for exact equality with the depth pass.
    // Keep clip positions identical across the two linked programs.
    invariant gl_Position;
    attribute vec4 span;
    void main(){
      vec2 track=mix(span.xy,span.zw,position.xy+.5);
      vec2 local=vec2(mod(track.x+28.,56.)-28.,track.y);
      // Keep the positive edge in its own chart for interpolation.
      if(local.x==-28.&&position.x>0.)local.x=28.;
      mat2 course=orientation();
      vec2 xy=valley+course*local;
      vec4 dem=samplePeak(local.x==28.?valley+course*vec2(-28.,local.y):xy);
      geo=vec3(xy,surfaceLevel(dem));
      ray=vec3(track.x-eyeGeo.x,track.y,geo.z-eyeGeo.z)-cameraPosition*.001;
      gl_Position=projectionMatrix*vec4(mat3(viewMatrix)*ray,1.);
      // Infinite far plane for kilometre-scale relief, same near plane as the aircraft.
      gl_Position.z=gl_Position.w-.002*nearPlane;
    }`
  // Draw only the nearest slope into the already-rendered sky. Keeping
  // both passes in the opaque queue puts them behind the window glass.
  const depth=new T.Mesh(geometry,new T.ShaderMaterial({uniforms,vertexShader,
    colorWrite:false,fragmentShader:'void main(){gl_FragColor=vec4(0.);}'}))
  const ridge=new T.Mesh(geometry,new T.ShaderMaterial({uniforms,vertexShader,
    fragmentShader:common+paint,depthFunc:T.EqualDepth,depthWrite:false,
    ...landBlend}))
  depth.frustumCulled=ridge.frustumCulled=false
  depth.renderOrder=10000
  ridge.renderOrder=10001
  depth.visible=ridge.visible=false
  const drift=powder(uniforms)
  let town,roads,exterior,disposed=false
  async function streets(){
    if(roads||disposed)return
    const lights=await arve({base,signal,uniforms,link,scene,renderer})
    if(disposed||signal.aborted){lights.dispose();return}
    roads=lights
  }
  function dispose(){
    disposed=true
    town?.dispose()
    roads?.dispose()
    scene.remove(depth,ridge,drift)
    drift.geometry.dispose()
    drift.material.dispose()
    geometry.dispose()
    depth.material.dispose()
    ridge.material.dispose()
    rockMap.dispose()
    crownMap.dispose()
    terrain.dispose()
    horizon.dispose()
  }
  try{
    signal.throwIfAborted()
    renderer.initTexture(terrain)
    renderer.initTexture(horizon)
    renderer.initTexture(rockMap)
    renderer.initTexture(crownMap)
    const scratch=new T.Scene()
    scratch.children=[depth,ridge,drift]
    await link(scratch)
    signal.throwIfAborted()
    scene.add(depth,ridge,drift)
  }catch(error){dispose();throw error}
  // The roof layer is optional. Its transfer never delays the first view.
  chalets({base,signal,uniforms,link,scene}).then(layer=>{
    if(disposed||signal.aborted){layer.dispose();return}
    town=layer
    redraw?.()
  }).catch(error=>{
    if(!disposed&&!signal.aborted)console.warn('Chamonix:',error)
  })
  function update({amount,phase,minute=1093,day=0,night=0,seconds,heading=2.41,windowSide,station=26},mapped=0,fine=0,surveyed=0,illuminated=0){
    drift.visible=depth.visible=ridge.visible=amount>0
    if(!ridge.visible){
      exterior=undefined
      town?.update()
      roads?.update()
      return
    }
    uniforms.mapped.value=mapped
    uniforms.fine.value=fine
    uniforms.surveyed.value=surveyed
    uniforms.illuminated.value=illuminated
    uniforms.snowTime.value=seconds
    uniforms.day.value=day
    uniforms.night.value=night
    // East at dawn, south at noon and west in the evening. Extend
    // the last sliver of light while the terminator crosses the peaks.
    const hour=T.MathUtils.clamp((minute-720)*Math.PI/720,-Math.PI/2,Math.PI/2)
    const noon=Math.cos(hour)
    uniforms.incidence.value.set(-Math.sin(hour),-.481*noon,.031+.864*noon).normalize()
    uniforms.sweep.value=phase
    uniforms.amount.value=amount
    uniforms.nearPlane.value=camera.near
    // Compose the first view for each side, then lock the chart to the
    // airframe. Yaw, orbit damping and the camera's cinematic sweep must
    // never turn the ground. The model's nose points down local minus X.
    const portrait=1-T.MathUtils.smoothstep(camera.aspect,.47,1.3)
    const port=.451+.084*portrait,starboard=-2.36-.042*portrait
    const aft=T.MathUtils.smoothstep(station,30,46)
    const offset=-.125+(.198+.121*portrait)*aft
    // The flyout camera and the direct Flight link start on opposite
    // sides. Choose just once, even when crossing the tail into Cutaway.
    if(!windowSide)exterior??=2.05-(Math.sin(heading)>0?2.382:2*Math.PI-2.382)
    const angle=windowSide?(windowSide<0?port:starboard)+windowSide*offset:exterior
    const travel=seconds*.142
    uniforms.flightKm.value=travel
    eye.set(28-(28+travel)%56,0,5.25,angle)
    const view=cull(camera,eye)
    town?.update(view,eye,mesh.chart)
    roads?.update(mesh.chart)
  }
  return {update,dispose,streets,get lit(){return !!roads}}
}
