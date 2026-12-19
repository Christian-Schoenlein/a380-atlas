import * as T from 'three'
import {unzlibSync} from 'fflate'
import main from './air.glsl'
import gustShader from './gust.glsl'
import {upperCover} from './upper-cover.js'
import fasteners from './upper-cover.glsl'
import {reflections} from './field.js'
import field from './field.glsl'
import glassLight from './panes.glsl'
import charts from './plating.glsl'
import precisionMarks from './airframe-marks.glsl'
import windshields from './airframe-glazing.glsl'
import lamps from './airframe-lamps.glsl'
import scattering from './scattering.glsl'
import polar from './aurora-paint.glsl'
import seat from './window-paint.glsl'
import scenes from './weather-paint.glsl'
import {panesPerSide,paneCount} from './views.js'
const fragment=main.replace('// LIGHT FIELD',field+glassLight)
  .replace('// FINE MARKS',precisionMarks+windshields+lamps+fasteners)
  .replace('// CLOUD FIELD',scattering)
  .replace('// SKY LIGHT',polar+seat+scenes)

const V=T.Vector3, M=T.Matrix4
const Z=new V(0,0,1)
const vertex=`
  uniform highp sampler2D finishData;
  uniform vec3 pulse;
  attribute vec2 oct;
  attribute float finish;
  attribute vec4 energy;
  centroid varying vec3 worldPos,ourNormal,assembled;
  centroid varying vec4 light;
  centroid varying vec3 printUV;
  centroid varying vec4 frame;
  varying vec4 color,coating;
  varying vec3 emissive;
  ${charts}
  ${gustShader}
  uniform float mountSpan;
  void main(){
    int code=int(finish+.5);
    float level=0.;
    printUV=vec3(0.);
    vec2 axis=oct/8191.;
    vec3 n=vec3(axis,1.-abs(axis.x)-abs(axis.y));
    if(n.z<0.)n.xy=(1.-abs(n.yx))*mix(vec2(-1.),vec2(1.),step(vec2(0.),n.xy));
    n=normalize(n);
    frame=panelChart(position,code,n);
    if(code>=32768){
      printUV=vec3(float(code-32768),dot(energy.xy,vec2(255.,65280.)),32767.)/32767.;
      code=16;
    }else if(code>=1024){
      vec4 site=texelFetch(finishData,ivec2(0,code),0);
      frame=texelFetch(finishData,ivec2(1,code),0);
      level=texelFetch(finishData,ivec2(2,code),0).x;
      printUV=vec3(.5+(position.xz-site.xy)*site.zw,-float(code-1023));
      code=12;
    }
    color=texelFetch(finishData,ivec2(0,code),0);
    coating=texelFetch(finishData,ivec2(1,code),0);
    coating.w=level;
    emissive=texelFetch(finishData,ivec2(2,code),0).rgb;
    light=energy;
    ourNormal=mat3(modelMatrix)*n;
    assembled=position;
    worldPos=(modelMatrix*vec4(position,1.)).xyz;
    if(gust.z!=0.)bendWing(worldPos,ourNormal,mountSpan);
    if(pulse.z>.001&&(code==121||code==30||code==49||code==27)){
      // The glass stays visible between flashes. Modulate just the
      // emitter and soften the light at the edge of each curved lens.
      float hot=-1.;
      if(code==121)hot=.012+1.37*pulse.x;
      else if(code!=27)hot=.82;
      else if(abs(position.y)>39.)hot=.021+1.37*pulse.y;
      else if(position.x>70.)hot=.58+.29*pulse.y;
      if(hot>.0){
        float facing=dot(ourNormal,normalize(cameraPosition-worldPos));
        emissive*=mix(1.,hot*(.19+.81*facing*facing),pulse.z);
      }
    }
    gl_Position=projectionMatrix*viewMatrix*vec4(worldPos,1.);
  }`

export function packet(base,file,signal) {
  return new Promise((resolve,reject)=>{
    signal.throwIfAborted()
    const worker=new Worker(base+'air-worker.js?flight=2')
    const done=()=>{
      signal.removeEventListener('abort',cancel)
      worker.terminate()
    }
    const fail=e=>{done();reject(e)}
    const cancel=()=>fail(signal.reason)
    signal.addEventListener('abort',cancel)
    worker.onmessage=({data})=>{
      if(data.error)return fail(new Error(data.error))
      done()
      resolve(data)
    }
    worker.onerror=event=>fail(new Error(event.message||'Aircraft decoder unavailable'))
    const decode=async()=>{
      if(file==='cruise'&&window.flightStart){
        const opening=window.flightStart
        delete window.flightStart
        const data=await opening
        if(data)return data
      }
      const response=await fetch(base+file+'.jet?flight=2',{signal})
      if(!response.ok)throw Error('Missing aircraft data ('+response.status+')')
      return response.arrayBuffer()
    }
    decode().then(data=>{
      if(!signal.aborted)worker.postMessage(data,[data])
    }).catch(fail)
  })
}

export async function picture(url,signal,sky=false){
  const res=await fetch(url,{signal})
  if(!res.ok)throw new Error('Sky unavailable ('+res.status+')')
  return textureFrom(await res.blob(),signal,sky)
}
async function textureFrom(blob,signal,sky){
  let image
  if(sky&&typeof createImageBitmap==='function'){
    image=await createImageBitmap(blob,{colorSpaceConversion:'none',premultiplyAlpha:'none'})
    if(signal.aborted){image.close();signal.throwIfAborted()}
  }else{
    image=new Image()
    const href=URL.createObjectURL(blob)
    try {
      image.src=href
      await image.decode()
    } finally { URL.revokeObjectURL(href) }
    signal.throwIfAborted()
  }
  const texture=new T.Texture(image)
  if(image.close)texture.addEventListener('dispose',()=>image.close())
  texture.flipY=false
  texture.needsUpdate=true
  return texture
}

async function glass(base,signal){
  const res=await fetch(base+'panes.bin',{signal})
  if(!res.ok)throw Error('Missing cabin light')
  const buf=await res.arrayBuffer(),n=new DataView(buf).getUint32(0,true)
  const rows=new Float32Array(unzlibSync(new Uint8Array(buf,4,n)).buffer)
  if(rows.length!==8*paneCount)throw Error('Incomplete cabin light')
  const texture=await textureFrom(new Blob([new Uint8Array(buf,4+n)],{type:'image/webp'}),signal,true)
  texture.generateMipmaps=false
  texture.minFilter=T.LinearFilter
  return {texture,rows}
}

// Outboard reading lights left on in the overnight model. These are
// the actual lens stations in the catalogue, grouped by deck and side.
const readingLights=[
  [8.341,12.083,24.057,29.043,39.749,48.270],[15.023,22.397,26.593,30.420,38.110,42.254,52.017],
  [14.04,15.747,25.241,34.778,47.942,51.755],[31.479,43.031,50.117]
]

function cabinLevel(x,z,index){
  const lamps=readingLights[(z>7.5?2:0)+(index>=panesPerSide?1:0)]
  const variation=(Math.imul(index*index+index*5+471,0x9e3779b9)>>>0)/4294967296
  let reading=0
  for(const light of lamps)reading+=1/(1+((x-light)/.475)**2)
  return .172+.576*variation+.79*reading
}

function tagPanes(finish,position,rows,panes){
  let i=0
  for(let k=0;k<finish.length;k++){
    if(finish[k]!==12)continue
    const x=position[3*k],right=position[3*k+1]>0,z=position[3*k+2]
    for(let n=0;n<paneCount;n++){
      if((i>=panesPerSide)===right&&Math.abs(rows[8*i]-x)<.17&&Math.abs(rows[8*i+1]-z)<.20){
        finish[k]=1024+i
        const centers=panes.positions,offset=i*3
        // Project each sample back to the middle of the pane. On the
        // sloping upper deck the lowest edge lies 85 mm farther out.
        const y=position[3*k+1]-(x-rows[8*i])*rows[8*i+4]-(z-rows[8*i+1])*rows[8*i+5]
        if(Math.abs(y)>Math.abs(centers[offset+1])){
          centers[offset]=rows[8*i]
          centers[offset+1]=y
          centers[offset+2]=rows[8*i+1]
        }
        break
      }
      i=(i+1)%paneCount
    }
  }
}

async function energyMap(base,signal){
  const res=await fetch(base+'wash.bin',{signal})
  if(!res.ok)throw Error('Missing light field')
  const buf=await res.arrayBuffer()
  const profile=new Uint16Array(buf,0,144*3)
  const texture=await textureFrom(new Blob([new Uint8Array(buf,profile.byteLength)],{type:'image/webp'}),signal,true)
  texture.generateMipmaps=false
  texture.minFilter=T.LinearFilter
  return {texture,profile}
}

async function panels(base,signal){
  const res=await fetch(base+'panels.bin',{signal})
  if(!res.ok)throw Error('Missing panel coverage')
  const buf=await res.arrayBuffer()
  const sparse=typeof DecompressionStream==='function'
    ? new Uint8Array(await new Response(new Blob([new Uint8Array(buf,256)]).stream().pipeThrough(new DecompressionStream('deflate'))).arrayBuffer())
    : unzlibSync(new Uint8Array(buf,256))
  if(sparse.length<5120||(sparse.length-5120)%3)throw Error('Incomplete panel coverage')
  const rails=new Uint16Array(sparse.buffer,sparse.byteOffset,512*5)
  const count=(sparse.length-5120)/3,steps=new Uint16Array(sparse.buffer,sparse.byteOffset+5120,count)
  const data=new Uint8Array(4096*3072)
  let pos=-1
  for(let i=0;i<count;i++){
    pos+=steps[i]
    data[pos]=sparse[5120+2*count+i]
  }
  if(pos>=data.length||pos<data.length-65535)throw Error('Invalid panel span')
  const texture=new T.DataTexture(data,4096,3072,T.RedFormat)
  texture.magFilter=T.LinearFilter
  texture.minFilter=T.LinearMipmapLinearFilter
  texture.anisotropy=4
  texture.generateMipmaps=true
  texture.needsUpdate=true
  return {texture,axes:new Float32Array(buf,0,64),rails}
}

async function transform(base,signal){
  const request = await fetch(base+'film.bin?flight=2',{signal})
  if(!request.ok)throw Error('Missing film response')
  const rgb=unzlibSync(new Uint8Array(await request.arrayBuffer()))
  const n=32**3,values=new Uint8Array(n*4)
  if(rgb.length===n*3+2&&rgb[0]===70&&rgb[1]===50){
    for(let k=0;k<3;k++){
      const channel=rgb.subarray(2+k*n,2+(k+1)*n)
      for(let i=32;i<n;i++)if(i&992)channel[i]+=channel[i-32]
      for(let i=1024;i<n;i++)channel[i]+=channel[i-1024]
      for(let i=0;i<n;i++)values[4*i+k]=channel[i]
    }
  }else if(rgb.length===n*3){
    for(let i=0,j=0;i<rgb.length;i+=3,j+=4) {
      values[j]=rgb[i];values[j+1]=rgb[i+1];values[j+2]=rgb[i+2]
    }
  }else throw Error('Colour transform incomplete')
  for(let i=3;i<values.length;i+=4)values[i]=255
  const texture=new T.Data3DTexture(values,32,32,32)
  texture.minFilter=texture.magFilter=T.LinearFilter
  texture.needsUpdate=true
  return texture
}

export function skinMaterial(glass,uniforms={}){
  const mat=new T.ShaderMaterial({uniforms,
    vertexShader:vertex,fragmentShader:fragment,transparent:glass,depthWrite:!glass,
    side:T.DoubleSide,toneMapped:false})
  mat.forceSinglePass=true
  return mat
}

export function shadowMaterial(){
  return new T.ShaderMaterial({
    colorWrite:false,
    vertexShader:'void main(){gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader:'void main(){gl_FragColor=vec4(0.);}',side:T.DoubleSide})
}

// The white paint on each spinner is a strip 1.6 mm above the original
// cone. Simplification alone can move the two skins by 3.2 mm each. Keep
// the cone, and recover the start of its helix from the forwardmost paint
// vertex. This preserves the different angular phase of each engine.
function spinner({position,index,finish,oct,light},fan){
  const origin=new V().fromArray(fan),axis=new V().fromArray(fan,3).normalize()
  const point=new V(),start=new V()
  let end=0,first=Infinity
  for(let i=0;i<index.length;i+=3){
    if(finish[index[i]]===68){
      for(let j=i;j<i+3;j++){
        point.fromArray(position,3*index[j]).sub(origin)
        const x=point.dot(axis)
        if(x<first){first=x;start.copy(point)}
      }
    }else{
      index[end++]=index[i]
      index[end++]=index[i+1]
      index[end++]=index[i+2]
    }
  }
  if(!Number.isFinite(first))return
  const radial=start.addScaledVector(axis,-first).normalize()
  const tangent=new V().crossVectors(axis,radial)
  const basis=new M().makeBasis(axis,radial,tangent).setPosition(origin)
  // The actual compressor arrives with the separated core. Until then,
  // sightlines between rotating fan roots would show bright sky all the
  // way through the engine. Reuse the paint's vacated slots for the dark
  // first IP face at its original station, without an extra draw or packet.
  const blades=end,segments=28,free=[]
  for(let i=0;i<finish.length&&free.length<=segments;i++)if(finish[i]===68)free.push(i)
  if(free.length>segments&&index.length-end>=3*segments){
    for(let i=0;i<=segments;i++){
      const k=free[i],angle=i*2*Math.PI/segments,radius=i ? .652 : 0
      point.set(2.30,radius*Math.cos(angle),radius*Math.sin(angle)).applyMatrix4(basis).toArray(position,k*3)
      oct.set([-8191,0],k*2)
      light.set([43,47,51,80],k*4)
      finish[k]=63
      if(i)index.set([free[0],free[i],free[1+i%segments]],end+3*(i-1))
    }
    end+=3*segments
  }
  return {index:index.subarray(0,end),basis:basis.invert(),blades}
}

export async function airframe(base,signal){
  const [aircraft,film,hdr,probes,ink,glazing,plating,wash]=await Promise.all([
    packet(base,'cruise',signal),transform(base,signal),picture(base+'specular.webp',signal),reflections(base,signal),picture(base+'ink.webp',signal),
    glass(base,signal).catch(err=>{if(signal.aborted)throw err;return null}),
    panels(base,signal).catch(err=>{if(signal.aborted)throw err;return null}),
    energyMap(base,signal).catch(err=>{if(signal.aborted)throw err;return null})])
  ink.colorSpace=T.SRGBColorSpace
  ink.anisotropy=4
  hdr.generateMipmaps=false
  hdr.minFilter=T.LinearFilter
  const {meta}=aircraft
  const table=new Float32Array((1024+paneCount+512+144)*12)
  if(wash)for(let i=0;i<144;i++){
    for(let k=0;k<3;k++)table[(1738+i)*12+k]=wash.profile[i*3+k]/4096
  }
  table.set(meta.finishes.flat())
  const level=new Float32Array(paneCount)
  if(glazing)for(let i=0;i<paneCount;i++){
    const row=(1024+i)*12
    table.set(glazing.rows.subarray(i*8,(i+1)*8),row)
    level[i]=table[row+8]=cabinLevel(table[row],table[row+1],i)
  }
  if(plating)upperCover(table,plating.rails)
  const coat=new T.DataTexture(table,3,1226+512+144,T.RGBAFormat,T.FloatType)
  coat.needsUpdate=true
  const sunlight=new V().fromArray(meta.sun.rgb).multiplyScalar(meta.sun.power)
  const sun=new V().fromArray(meta.sun.z).normalize()
  const surface={
    skies:{value:new V()},ages:{value:new V()},bowSun:{value:new V()},eclipseSun:{value:new V()},
    gust:{value:new V()},phenomena:{value:new T.Vector4()},byWindow:{value:0},moisture:{value:null},
    bank:{value:new T.Vector4(1,0,0,0)},shadeColor:{value:new V()},fillColor:{value:new V()},beamColor:{value:new V()},
    washMap:{value:wash?.texture||hdr},washStrength:{value:wash?1:0},
    ...probes, seams:{value:plating?.texture||hdr}, paneLight:{value:glazing?.texture||hdr}, labels:{value:ink},finishData:{value:coat}, hdr:{value:hdr}, film:{value:film},
    sunDirection:{value:sun}, sunlight:{value:sunlight},pulse:{value:new V()},
    climate:{value:new T.Vector4(0,0,0,0)},strike:{value:new V(1,0,0)},
    skyGain:{value:new V(1,1,1)},groundGain:{value:new V(1,1,1)},
    sh:{value:new Float32Array(meta.sh.flat())},
    sunView:{value:new M()},shade:{value:null},
    shadows:{value:0},edge:{value:75},opened:{value:0},
    side:{value:1},dispersion:{value:0},rotorExposure:{value:0},diagram:{value:0},
    detail:{value:1},windscreen:{value:0},observer:{value:0},atmosphere:{value:hdr}
  }
  const groups={},rotating=[],materials=new Map(),root=new T.Group()
  const panes={positions:new Float32Array(paneCount*3),level,version:0}
  const meshList=[]
  function material(group,glass=false,basis) {
    const half=/^(skin|keel)[RL]$/.test(group)?group.endsWith('R')?1:-1:0
    const number=(basis||group.startsWith('cowl'))?+group.slice(-1):0
    const chart=basis?9:!plating||glass?0:/^cap[RL]$/.test(group)?8:/^wing[RL]$/.test(group)?1:
      /^tail[RL]$/.test(group)?2:number?3:group==='skinR'?4:group==='skinL'?7:
      /^keel[RL]$/.test(group)?5:group==='fin'?6:0
    const part=glass?half*3:group==='engine2'||group==='cowl2'?2:half
    const engine=/^(engine|cowl|pylon)([1-4])$/.exec(group)
    const station=engine?Math.abs(meta.fans[engine[2]][1]):0
    const key=[part,chart,number,station].join('/')
    if(!materials.has(key)){
      const pod=basis||new M()
      if(!basis&&plating&&number)pod.fromArray(plating.axes,16*(number-1))
      const mat=skinMaterial(glass,{...surface,mountSpan:{value:station},chart:{value:chart},pod:{value:pod},pylon:{value:number-1},
        part:{value:half>0?1:0},hull:{value:Math.abs(half)},replaceEngine:{value:0}})
      // Passenger windows and windscreen share one transparent draw.
      // The closed shell is opaque and must write depth or the far
      // passenger windows can be drawn over the flight deck glazing.
      if(glass)mat.onBeforeRender=()=>{
        mat.depthWrite=!(surface.dispersion.value||surface.windscreen.value||surface.observer.value)
      }
      mat.userData.section=part
      materials.set(key,mat)
    }
    return materials.get(key)
  }
  function include(data){
    const mounted=[]
    for(const {group,spin,clear,index,position,oct,finish,light,bounds} of data.geometry){
      if(glazing&&(group==='skinR'||group==='skinL')){
        tagPanes(finish,position,glazing.rows,panes)
        panes.version++
      }
      const cone=spin?spinner({position,index,finish,oct,light},meta.fans[spin]):null
      const shape=new T.BufferGeometry()
      shape.setIndex(new T.BufferAttribute(cone?.index||index,1))
      shape.setAttribute('position',new T.BufferAttribute(position,3))
      shape.setAttribute('oct',new T.BufferAttribute(oct,2))
      shape.setAttribute('finish',new T.BufferAttribute(finish,1))
      shape.setAttribute('energy',new T.BufferAttribute(light,4,true))
      const origin=new V().fromArray(bounds)
      shape.boundingBox=new T.Box3(origin,origin.clone().add(new V().fromArray(bounds,3)))
      if(cone)shape.computeBoundingBox()
      shape.boundingSphere=shape.boundingBox.getBoundingSphere(new T.Sphere())
      let paint=material(group,false,cone?.basis)
      if(clear){
        shape.addGroup(0,index.length-clear,0)
        shape.addGroup(index.length-clear,clear,1)
        paint=[paint,material(group,true)]
      }
      const piece=new T.Mesh(shape,paint)
      piece.name=group
      if(!groups[group]){
        groups[group]=new T.Group()
        groups[group].name=group
        root.add(groups[group])
      }
      groups[group].add(piece)
      meshList.push(piece)
      mounted.push(piece)
      if(spin){
        const q=meta.fans[spin]
        rotating.push({mesh:piece,point:new V().fromArray(q),axis:new V().fromArray(q,3).normalize(),blades:cone?.blades})
      }
    }
    return mounted
  }
  include(aircraft)
  let buffer=null
  const shadowSun=new V(),cam=new T.OrthographicCamera(-43,43,20,-20,1,242)
  const focus=new V(36,0,10),depth=shadowMaterial(),casters=new T.Scene()
  casters.overrideMaterial=depth
  let lastCast=0
  function relight(renderer,dim,settled){
    if(!buffer)return
    const now=performance.now(),delta=sun.distanceToSquared(shadowSun)
    if(delta<1e-10)return
    if(!settled&&(delta<.00023||now-lastCast<66))return
    shadows(renderer,dim)
  }
  function shadows(renderer,dim=3072){
    const w=Math.min(dim,renderer.capabilities.maxTextureSize)
    const target=buffer||new T.WebGLRenderTarget(w,w,{
      // The pass writes only depth. Keep the WebGL color attachment
      // complete without allocating an unused four-channel 3K map.
      format:T.RedFormat,type:T.UnsignedByteType,
      depthTexture:new T.DepthTexture(w,w,T.UnsignedIntType),
      minFilter:T.NearestFilter,magFilter:T.NearestFilter})
    // At midday the foreshortened planform fills the vertical axis of
    // the depth map. At low sun keep the original close framing.
    cam.top=Math.max(20,15+33*Math.abs(sun.z))
    cam.bottom=-cam.top
    cam.updateProjectionMatrix()
    cam.position.copy(focus).addScaledVector(sun,114)
    cam.up.copy(Z)
    cam.lookAt(focus)
    cam.updateMatrixWorld()
    surface.sunView.value.multiplyMatrices(cam.projectionMatrix,cam.matrixWorldInverse)
    const original=renderer.getRenderTarget()
    const parent=root.parent
    casters.add(root)
    // Shadow lookup uses assembled vertex coordinates. A time change or
    // a streaming update during an exploded view must use that same pose.
    for(const obj of root.children){
      obj.matrixAutoUpdate=false
      obj.matrix.identity()
      obj.matrixWorldNeedsUpdate=true
      obj.userData.drawn=obj.visible
      obj.visible=true
    }
    renderer.setRenderTarget(target)
    try{renderer.render(casters,cam)}
    finally{
      renderer.setRenderTarget(original)
      casters.remove(root)
      parent?.add(root)
      for(const obj of root.children){
        obj.matrixAutoUpdate=true
        obj.visible=obj.userData.drawn
      }
    }
    lastCast=performance.now()
    shadowSun.copy(sun)
    surface.shade.value=target.depthTexture
    surface.shadows.value=1
    buffer=target
  }
  const update=({spread=0,cut=76,openness=0,side=1,time=0,diagram=0,switchover=0,rotorAngle=time*22})=>{
    surface.edge.value=cut
    surface.opened.value=openness
    surface.side.value=side
    surface.dispersion.value=T.MathUtils.smoothstep(spread,0,.68)
    surface.diagram.value=diagram
    surface.shadows.value=buffer?1-T.MathUtils.smoothstep(spread,0,.27):0
    for(const mat of materials.values()){
      const half=mat.userData.section
      mat.uniforms.part.value=half===side||half===side*3?1:0
      if(half===2)mat.uniforms.replaceEngine.value=switchover
    }
    for(const {mesh,point,axis,blades} of rotating){
      if(blades)mesh.geometry.setDrawRange(0,spread>.025?blades:Infinity)
      mesh.quaternion.setFromAxisAngle(axis,rotorAngle)
      mesh.position.copy(point).applyQuaternion(mesh.quaternion).negate().add(point)
    }
  }
  function dispose(){
    for(const material of materials.values())material.dispose()
    for(const mesh of meshList)mesh.geometry.dispose()
    root.removeFromParent()
    film.dispose();coat.dispose();hdr.dispose();ink.dispose();glazing?.texture.dispose();plating?.texture.dispose();wash?.texture.dispose()
    for(const entry of Object.values(probes))entry.value?.dispose?.()
    buffer?.dispose()
    depth.dispose()
  }
  return {meta,root,groups,include,shadows,relight,update,dispose,surface,panes}
}
