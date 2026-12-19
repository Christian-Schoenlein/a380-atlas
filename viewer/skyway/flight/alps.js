import * as T from 'three'
import common from './alps.glsl'
import paint from './alps-paint.glsl'

const size=1664
const frame=()=>new Promise(resolve=>requestAnimationFrame(resolve))

// Reverse the mixed differences, then bake shadows and ambient occlusion
// once. Four bytes per point on the GPU, only heights on the wire.
async function relief(base,signal){
  const limit=AbortSignal.any?AbortSignal.any([signal,AbortSignal.timeout(24000)]):signal
  const response=await fetch(base+'mont-blanc.dem',{signal:limit})
  if(!response.ok)throw Error('Missing Mont Blanc relief')
  const stream=response.body.pipeThrough(new DecompressionStream('gzip'))
  const data=new Uint8Array(await new Response(stream).arrayBuffer())
  const n=size*size
  if(data.length!==2*n)throw Error('Incomplete Mont Blanc relief')
  const heights=new Int16Array(n),rgba=new Uint8ClampedArray(4*n)
  // Stay responsive on slower phones while decoding the optional chart.
  let start=performance.now()
  const resume=async()=>{
    await frame()
    signal.throwIfAborted()
    start=performance.now()
  }
  signal.throwIfAborted()
  for(let y=0;y<size;y++){
    if(y%32===0&&performance.now()-start>4)await resume()
    let sum=0,horizon=0,midday=0
    for(let x=0,i=y*size;x<size;x++,i++){
      sum+=(data[i]|data[i+n]<<8)<<16>>16
      const h=heights[i]=sum+(y?heights[i-size]:0)
      // Trace both suns west along a row. A midday shadow always
      // falls inside the dusk shadow, so one channel can store both.
      const step=x>272&&x<=1392?25:150
      horizon=Math.max(h,horizon-.022*step)
      midday=Math.max(h,midday-.57*step)
      // Reduce interpolation noise at high-byte crossings on mobile.
      rgba[i*4]=h>>5
      rgba[i*4+1]=(h&31)<<3
      rgba[i*4+2]=Math.min(127,3*(horizon-h))+Math.min(128,4*(midday-h))
    }
  }
  await resume()
  for(let y=0;y<size;y++){
    if(y%32===0&&performance.now()-start>4)await resume()
    for(let x=0,i=y*size;x<size;x++,i++){
      const radius=Math.min(x,y,size-1-x,size-1-y)
      const a=Math.min(radius,4),b=Math.min(radius,22)
      const local=heights[i-a]+heights[i+a]+heights[i-size*a]+heights[i+size*a]
      const wide=heights[i-b]+heights[i+b]+heights[i-size*b]+heights[i+size*b]
      rgba[i*4+3]=255*(.45+.0028*(heights[i]-.25*local)+.001*(heights[i]-.25*wide))
    }
  }
  const map=new T.DataTexture(new Uint8Array(rgba.buffer),size,size)
  map.magFilter=map.minFilter=T.LinearFilter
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
  const map=new T.DataTexture(new Uint8Array(pixels.buffer),n,n)
  map.wrapS=map.wrapT=T.RepeatWrapping
  map.generateMipmaps=true
  map.minFilter=T.LinearMipmapLinearFilter
  map.anisotropy=4
  map.magFilter=T.LinearFilter
  map.needsUpdate=true
  return map
}

// A stationary grid keeps the skyline stable while orbiting. Concentrate
// triangles over the central massif and let the peripheral ridges recede.
function grid(touch){
  const count=touch?24:36
  const patch=new T.PlaneGeometry(1,1,count,count)
  const geometry=new T.InstancedBufferGeometry()
  geometry.setIndex(patch.index)
  geometry.setAttribute('position',patch.attributes.position)
  const origins=new T.InstancedBufferAttribute(new Float32Array(16*16*2),2)
  geometry.setAttribute('origin',origins)
  const patches=[]
  const km=u=>14*u+40.8*u**7
  for(let y=-8;y<8;y++)for(let x=-8;x<8;x++){
    const box=new T.Box3(
      new T.Vector3(km(x/8)-7,km(y/8)+10,0),
      new T.Vector3(km((x+1)/8)-7,km((y+1)/8)+10,5))
    patches.push({x,y,box})
  }

  // Test in chart coordinates against the same infinite projection as the shader.
  const view=new T.Frustum(),matrix=new T.Matrix4(),local=new T.Matrix4()
  function cull(camera,eye){
    const c=Math.cos(eye.w),s=Math.sin(eye.w)
    local.set(c,s,0,-c*eye.x-s*eye.y, -s,c,0,s*eye.x-c*eye.y, 0,0,1,-eye.z, 0,0,0,.001)
    matrix.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse).multiply(local)
    view.setFromProjectionMatrix(matrix)
    view.planes[4].constant=Infinity
    let n=0
    for(const {box,x,y} of patches)if(view.intersectsBox(box))origins.setXY(n++,x,y)
    geometry.instanceCount=n
    origins.needsUpdate=true
  }
  return {geometry,cull}
}

export async function loadAlps({base,signal,renderer,link,touch,scene,camera,vapor,coverMap,detailMap}){
  const terrain=await relief(base,signal),rockMap=crags()
  const eye=new T.Vector4()
  const uniforms={coverMap,detailMap,mapped:{value:0},fine:{value:0},rockMap:{value:rockMap},
    terrain:{value:terrain},eyeGeo:{value:eye},vapor:{value:vapor},
    day:{value:0},night:{value:0},sweep:{value:0},amount:{value:0},nearPlane:{value:0},snowTime:{value:0}}
  const {geometry,cull}=grid(touch)
  const vertexShader=common+`
    // The colour pass tests for exact equality with the depth pass.
    // Keep clip positions identical across the two linked programs.
    invariant gl_Position;
    attribute vec2 origin;
    void main(){
      vec2 u=(origin+(position.xy+.5))*.125;
      vec2 q=u*u;
      vec2 xy=vec2(-7.,10.)+14.*u+40.8*u*q*q*q;
      vec4 dem=samplePeak(xy);
      float z=altitude(dem);
      geo=vec3(xy,z+.129*(dem.a-.45));
      vec2 offset=geo.xy-eyeGeo.xy;
      float c=cos(eyeGeo.w),s=sin(eyeGeo.w);
      ray=vec3(mat2(c,-s,s,c)*offset,geo.z-eyeGeo.z)-cameraPosition*.001;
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
    blending:T.CustomBlending,blendSrc:T.SrcAlphaFactor,blendDst:T.OneMinusSrcAlphaFactor}))
  depth.frustumCulled=ridge.frustumCulled=false
  depth.renderOrder=10000
  ridge.renderOrder=10001
  depth.visible=ridge.visible=false
  function dispose(){
    scene.remove(depth,ridge)
    geometry.dispose()
    depth.material.dispose()
    ridge.material.dispose()
    rockMap.dispose()
    terrain.dispose()
  }
  try{
    signal.throwIfAborted()
    renderer.initTexture(terrain)
    renderer.initTexture(rockMap)
    const scratch=new T.Scene()
    scratch.children=[depth,ridge]
    await link(scratch)
    signal.throwIfAborted()
    scene.add(depth,ridge)
  }catch(error){dispose();throw error}
  function update({amount,phase,day=0,night=0,seconds,heading=2.41,windowSide,station=26},mapped=0,fine=0){
    depth.visible=ridge.visible=amount>0
    if(!ridge.visible)return
    uniforms.mapped.value=mapped
    uniforms.fine.value=fine
    uniforms.snowTime.value=seconds
    uniforms.day.value=day
    uniforms.night.value=night
    uniforms.sweep.value=phase
    uniforms.amount.value=amount
    uniforms.nearPlane.value=camera.near
    const t=seconds*.087
    // Keep the summit beside the wing on the narrower portrait sensor.
    // These are base bearings only. Turning the camera never moves the chart.
    const portrait=1-T.MathUtils.smoothstep(camera.aspect,.47,1.3)
    const port=.451+.084*portrait,starboard=-2.36-.042*portrait
    const aft=T.MathUtils.smoothstep(station,30,46)
    const offset=-.125+(.198+.121*portrait)*aft
    const angle=windowSide?(windowSide<0?port:starboard)+windowSide*offset:2.05-heading
    eye.set(-7-1.6*Math.sin(t),10+.64*Math.sin(t)+.58*(1-Math.cos(t)),5.25,angle)
    cull(camera,eye)
  }
  return {update,dispose}
}
