import {firstFrame} from './first-frame.js'
// A progressively enhanced, single-file copy of the illustrated aircraft.
import * as T from 'three'
import {OrbitControls} from 'three/addons/controls/OrbitControls.js'
import {lighting} from './pocket-light.js'
import {ready,unpack,inflate,unbase64} from './decode.js'

const el=id=>document.getElementById(id)
const V=T.Vector3
const frame=el('frame'),open=el('open3d'),view=el('orbitFrame'),canvas=el('pocketModel')
const range=el('position3d'),play=el('assemblyPlay'),feedback=el('feedback')
const select=el('groupSelect')
const single=!!document.querySelector('header')
const partFromPhoto={
 '01-48':'flight','01-21':'upper','01-43':'main','41-08':'engine2','41-05':'rad','01-59':'crew','01-30':'upper',
 '47-01':'upper','44-01':'btL','41-06':'flight','41-09':'engine1','41-10':'power','41-11':'power','08-01':'bodyR',
 '37-01':'engine1','40-01':'engine1','01-35':'spiral','46-08':'upper','27-20':'main','27-08':'flight',
 '19-07':'hold','01-61':'hold','43-01':'wtL','25-23':'wingL'
}
const directions={
 skinL:[-.53,-.82,.23],skinR:[-.53,.82,.23],bodyL:[-.53,-.82,.23],bodyR:[-.53,.82,.23],
 main:[-.12,-.57,.96],upper:[-.12,-.57,.96],crew:[-.64,-.58,.72],flight:[.94,.055,.46],
 engine:[-.51,-.82,.26],wingL:[-.66,-.48,.65],wingR:[.66,-.48,.65],hold:[-.11,-.67,.67],
 capL:[-.66,-.48,.75],capR:[.66,-.48,.75],tailL:[-.66,-.48,.55],tailR:[.66,-.48,.55],
 spiral:[-.83,-.47,.36],nose:[-.56,-.74,.092],gear:[-.6,-.74,.15]
}
let lastWhole=null,refine=()=>{}
const observerPlanes=[new T.Plane(new V(-1,0,0),3.49),new T.Plane(new V(0,0,-1),7.42)]
const narrowView=new V()
const choices=[]
const modes=Array.from(document.querySelectorAll('#assemblyModes button'))
const factor=(g,p)=>{const a=T.MathUtils.clamp((p-g.start)/(g.end-g.start),0,1);return a*a*(3-2*a)}
const peeled=new Set(['skinL','trimL','bodyL','keelL','capL','cowl1','cowl2','Mduct','Uduct','LDpanels','CCroof'])
const exposed={engine1:25.54,engine2:14.69}
const direction={full:[-.79298,-.51496,.32557],cut:[-.38346,-.8584,.34073],parts:[-.84474,-.44460,.29788]}
let initialized,showing=false,originalTitle,originalNote,active='full',spread=0,isolated=null
let camera,scene,renderer,controls,lights,raf=0,playing=false,previous=0,sign=1,fly=0
let shift={value:0},groups=[],pieces=[],loadSerial=0,settings
let scheduled=false
function refresh(){
  if(!scheduled&&showing&&renderer&&camera){
    scheduled=true
    requestAnimationFrame(()=>{scheduled=false;if(showing&&pieces.length)paint()})
  }
}
function paint(){
  const d=narrowView.copy(camera.position).sub(controls.target).normalize()
  // Cut back the rear door and overhead console only for the observer's view.
  renderer.clippingPlanes=isolated?.name==='flight'&&d.x>.35&&d.z>-.18?observerPlanes:[]
  lights.render(camera,d,active,isolated)
  canvas.dataset.draws=String(renderer.info.render.calls)
  canvas.dataset.triangles=String(renderer.info.render.triangles)
  canvas.dataset.revision=String(1+Number(canvas.dataset.revision||0))
}
function dimensions(){
  const w=view.clientWidth,h=view.clientHeight
  if(!w||!h||!renderer)return
  const d=Math.min(single?Math.min(2,Math.max(1.35,window.devicePixelRatio)):2.2,Math.sqrt(4.5e6/(w*h)))
  renderer.setPixelRatio(d)
  renderer.setSize(w,h,false)
  if(groups.length)fit()
}
function fit(){
  camera.updateMatrixWorld()
  const z=new V(0,0,1).applyQuaternion(camera.quaternion)
  const r=new V(1,0,0).applyQuaternion(camera.quaternion)
  const u=new V(0,1,0).applyQuaternion(camera.quaternion)
  const w=view.clientWidth,h=view.clientHeight,aspect=w/h
  let l=Infinity,b=Infinity,x=-Infinity,y=-Infinity,n=Infinity,f=-Infinity
  for(const g of groups){
    if(!g.visible)continue
    const a=g.userData.support,{x:p,y:q,z:t}=g.position
    for(let i=0;i<a.length;i+=3){
      const vx=a[i]+p,vy=a[i+1]+q,vz=a[i+2]+t
      const rx=vx*r.x+vy*r.y+vz*r.z
      const uy=vx*u.x+vy*u.y+vz*u.z
      const dz=vx*z.x+vy*z.y+vz*z.z
      l=Math.min(l,rx);x=Math.max(x,rx)
      b=Math.min(b,uy);y=Math.max(y,uy)
      n=Math.min(n,dz);f=Math.max(f,dz)
    }
  }
  if(!(x>l&&y>b))return
  const fillHeight=T.MathUtils.clamp(1-(w<=520?77:100)/h,.57,.84)
  const span=Math.max((x-l)/.926,(y-b)*aspect/fillHeight)
  controls.target.copy(r).multiplyScalar((l+x)*.5)
      .addScaledVector(u,(b+y)*.5).addScaledVector(z,(n+f)*.5)
  camera.position.copy(controls.target).addScaledVector(z,350)
  camera.left=-span*.5;camera.right=span*.5
  camera.top=.5*span/aspect;camera.bottom=-camera.top
  camera.updateProjectionMatrix();controls.update();refresh()
}
function reset(){
  const portrait=single&&view.clientWidth<view.clientHeight
  const xyz=!isolated?(portrait&&active==='full'?[-.77,-.32,.561]:direction[active]):
    (directions[isolated.name]||directions[isolated.name.replace(/\d+$/,'')]||
      (isolated.userData.family===7?directions.gear:null)||[-.44,-.83,.34])
  controls.target.set(35,0,8)
  const dir=new V(...xyz).normalize()
  camera.position.copy(controls.target).addScaledVector(dir,350)
  camera.lookAt(controls.target)
  camera.zoom=1
  fit()
}
async function initialize(){
  view.classList.add('loading')
  const json=el('modelData')
  const data=JSON.parse(json.textContent)
  // The embedded renderer can use software WebGL. Supersample there to
  // avoid coverage errors along the opposing faces of the thin shell.
  const webgl=canvas.getContext('webgl2',{alpha:true,antialias:single,powerPreference:'high-performance'})
  if(!webgl)throw new Error('WebGL 2 unavailable')
  await firstFrame(webgl)
  renderer=new T.WebGLRenderer({canvas,context:webgl,antialias:single,alpha:true})
  renderer.outputColorSpace=T.SRGBColorSpace
  renderer.localClippingEnabled=true
  renderer.setClearColor(0,0)
  scene=new T.Scene()
  camera=new T.OrthographicCamera(-50,50,30,-30,45,710)
  camera.up.set(0,0,1)
  camera.position.set(-46,-146,40)
  controls=new OrbitControls(camera,canvas)
  controls.enableDamping=false
  controls.zoomToCursor=true
  controls.minZoom=.42
  controls.maxZoom=80
  controls.rotateSpeed=.64
  controls.zoomSpeed=1.1
  controls.addEventListener('change',refresh)
  controls.addEventListener('start',halt)
  lights=await lighting(renderer,scene,shift)
  const attributes=new Map()
  const loader=new T.TextureLoader()
  await Promise.all([ready,...Object.entries(data.maps).map(async([name,q])=>{
    const texture=await loader.loadAsync('data:image/webp;base64,'+q)
    texture.colorSpace=name==='Finish'?T.NoColorSpace:T.SRGBColorSpace
    texture.anisotropy=Math.min(8,renderer.capabilities.getMaxAnisotropy())
    texture.wrapS=texture.wrapT=T.ClampToEdgeWrapping
    attributes.set(name,texture)
  })])
  const materials=new Map()
  function material(label,section){
    const id=label+'_'+(section||0)
    if(materials.has(id))return materials.get(id)
    if(label==='Screens'||label.startsWith('Text-')){
      const lcd=label==='Screens'
      const mat=new T.MeshBasicMaterial({name:label,map:attributes.get(lcd?'Screens':'Legends'),
        color:({'Text-ink':0xffefd4,'Text-fcu':0xc6d8ff,'Text-darkink':0x182535})[label]||0xffffff,
        side:T.DoubleSide,toneMapped:false,alphaTest:lcd?0:.28,polygonOffset:true,
        polygonOffsetFactor:-.45,polygonOffsetUnits:-1})
      materials.set(id,mat);return mat
    }
    const details=label==='Details'||label==='Studio'
    const mat=new T.MeshPhysicalMaterial({name:label,clearcoat:label.startsWith('Inner')?0:.34,
      map:attributes.get(label==='Details'?'Lacquer':label),
      roughness:details?1:.245,metalness:details?1:.048,
      side:details?T.DoubleSide:T.FrontSide})
    if(details){
      mat.roughnessMap=mat.metalnessMap=attributes.get(label==='Studio'?'StudioFinish':'Finish')
    }
    lights.finish(mat)
    if(section){
      mat.clippingPlanes=[new T.Plane(new V(0,1,0),section)]
      mat.clipShadows=true
    }
    materials.set(id,mat);return mat
  }
  const hull=inflate(unbase64(data.support))
  const bounds=new Int16Array(hull.buffer,hull.byteOffset,hull.length/2)
  const nodes=Object.create(null)
  let begin=0
  for(const [key,row]of Object.entries(data.groups)){
    const o=new T.Group();o.name=key
    const cloud=new Float32Array(row.bounds*3)
    for(let v=0;v<cloud.length;v+=3){
      cloud[v]=bounds[begin++]*.002+36
      cloud[v+1]=bounds[begin++]*.002
      cloud[v+2]=bounds[begin++]*.002+8
    }
    o.userData={...row,support:cloud,offset:new V(...row.delta)}
    scene.add(o);groups.push(o);nodes[key]=o
  }
  const raw=inflate(unbase64(data.geometry))
  const buffers=unpack(raw,0,data.meshes.map(m=>m.stream))
  function add(code,geo,label,matrix){
    if(code==='tailL'||code==='tailR'){
      geo.setAttribute('visibilityPair',lights.tailVisibility(geo.attributes.visibilityPair.array,geo.attributes.uv.array))
    }
    const mat=material(label)
    const part=new T.Mesh(geo,mat)
    part.castShadow=part.receiveShadow=true
    part.userData={normal:mat,section:exposed[code]?material(label,exposed[code]):null}
    if(matrix){
      part.matrix.fromArray(matrix);part.matrixAutoUpdate=false
    }
    nodes[code].add(part);pieces.push(part)
  }
  function geometry(b){
    const geo=new T.BufferGeometry()
    geo.setIndex(new T.BufferAttribute(b.index,1))
    geo.setAttribute('position',new T.BufferAttribute(b.position,3))
    geo.setAttribute('normal',new T.BufferAttribute(b.normal,3,true))
    geo.setAttribute('uv',new T.BufferAttribute(b.uv,2))
    geo.setAttribute('visibilityPair',new T.BufferAttribute(new Uint8Array(b.finish.buffer),2,true))
    geo.computeBoundingSphere()
    return geo
  }
  for(const [i,row]of data.meshes.entries()){
    const geo=geometry(buffers[i])
    add(row.group,geo,row.material)
    if(row.group==='engine1')for(const [id,matrix]of Object.entries(data.instances))add(id,geo,row.material,matrix)
  }
  if(groups.length!==60||begin!==bounds.length||pieces.some(o=>o.parent===null))throw Error('Missing component')
  if(pieces.reduce((t,o)=>t+o.geometry.index.count/3,0)!==data.triangles)throw Error('Triangle mismatch')
  const detailElement=el('detailData')
  const fine=JSON.parse(detailElement.textContent)
  detailElement.remove()
  canvas.dataset.refined=Object.keys(fine.groups).length
  canvas.dataset.detailTriangles=fine.triangles
  canvas.dataset.seats=String(fine.seats.length)
  function palette(name){
    if(attributes.has(name))return
    const t=loader.load('data:image/webp;base64,'+fine.maps[name],refresh)
    t.colorSpace=name==='StudioFinish'?T.NoColorSpace:T.SRGBColorSpace
    t.anisotropy=Math.min(8,renderer.capabilities.getMaxAnisotropy())
    attributes.set(name,t)
    delete fine.maps[name]
  }
  refine=g=>{
    const f=fine.groups[g.name]
    if(!f||!f.data)return
    palette('Studio');palette('StudioFinish')
    if(g.name==='flight'){palette('Screens');palette('Legends')}
    const arr=unpack(inflate(unbase64(f.data)),0,f.records.map(r=>r.stream))
    let count=0
    for(const [i,row]of f.records.entries()){
      const geo=geometry(arr[i]),mat=material(row.material)
      const n=row.placements.length+1
      count+=n*geo.index.count/3
      const part=n===1?new T.Mesh(geo,mat):new T.InstancedMesh(geo,mat,n)
      part.castShadow=part.receiveShadow=true
      if(n>1){
        const t=new T.Matrix4()
        part.setMatrixAt(0,t)
        row.placements.forEach((m,index)=>part.setMatrixAt(index+1,t.fromArray(m)))
        part.instanceMatrix.needsUpdate=true
        part.computeBoundingSphere()
      }
      part.userData={normal:mat,refined:true}
      g.add(part)
    }
    if(count!==f.faces)throw new Error('Part count mismatch at '+g.name)
    g.userData.closeView=true
    delete f.data;delete f.records
  }
  settings=data.systems
  for(const [family,label]of settings.entries()){
    const category=document.createElement('optgroup')
    category.label=label
    for(const g of groups.filter(o=>o.userData.family===family)){
      category.appendChild(new Option(g.userData.title,g.name))
      choices.push(g)
    }
    select.appendChild(category)
  }
  if(choices.length!==60)throw Error('Missing selector entry')
  canvas.dataset.assemblies=String(groups.length)
  canvas.dataset.meshes=String(pieces.length)
  json.remove()
  dimensions()
  new ResizeObserver(dimensions).observe(view)
  feedback.textContent=''
  view.classList.remove('loading')
}
function position(t){
  spread=Math.min(1,Math.max(0,t))
  range.value=String(Math.round(spread*1000))
  el('percent').value=Math.round(spread*100)+'%'
  shift.value=isolated?1:active==='cut'?.84:Math.min(1,spread*4)
  for(const g of groups)g.position.copy(g.userData.offset).multiplyScalar(isolated?0:factor(g.userData,spread))
  canvas.dataset.spread=range.value
}
function halt(){
  playing=false
  if(raf)cancelAnimationFrame(raf)
  if(fly)cancelAnimationFrame(fly)
  raf=fly=previous=0
  play.setAttribute('aria-label','Play assembly')
  play.title='Play assembly'
  el('playIcon').setAttribute('d','M6 4l10 6-10 6z')
}
function run(t){
  if(!playing)return
  if(previous){
    const dt=Math.min(.09,(t-previous)/1000)
    position(spread+sign*dt/6.625)
    fit()
    if(spread===0||spread===1)sign*=-1
  }
  previous=t;raf=requestAnimationFrame(run)
}
function change(mode,part=null,move=false){
  halt()
  const before=spread
  if(part&&!isolated){
    lastWhole={spread,pos:camera.position.clone(),focus:controls.target.clone(),zoom:camera.zoom,mode:active}
  }
  if(!part)lastWhole=null
  active=mode;isolated=part
  if(isolated)refine(isolated)
  view.dataset.mode=active
  view.dataset.selected=isolated?.name||''
  for(const g of groups){
    g.visible=isolated?g===isolated:mode!=='cut'||!peeled.has(g.name)
    const improved=!!(g===isolated&&g.userData.closeView)
    for(const o of g.children){
      o.visible=!!o.userData.refined===improved
      o.material=!isolated&&mode==='cut'&&o.userData.section||o.userData.normal
    }
  }
  modes.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.form===active)))
  select.value=isolated?.name||''
  el('partPrev').hidden=el('partNext').hidden=!isolated
  el('partCount').textContent=isolated?String(choices.indexOf(isolated)+1).padStart(2,'0')+' / 60':'Browse parts'
  el('backToAll').hidden=!isolated
  el('separation').hidden=!!isolated||mode!=='parts'
  el('title').textContent=isolated?isolated.userData.title:{full:'Airbus A380-841',cut:'Inside the aircraft',parts:'60 assemblies'}[active]
  el('note').textContent=isolated?settings[isolated.userData.family]:'Drag to rotate · Tap a part to isolate'
  let target=mode==='parts'?1:0
  if(move&&!isolated&&mode==='parts'&&before<.96&&!matchMedia('(prefers-reduced-motion: reduce)').matches){
    position(before);reset()
    const start=performance.now()
    const go=t=>{
      const x=Math.min(1,Math.max(0,(t-start)/1750))
      position(before+(1-before)*x*x*(3-2*x))
      fit()
      if(x<1)fly=requestAnimationFrame(go)
      else fly=0
    }
    fly=requestAnimationFrame(go)
  }else{
    position(target);reset()
    if(isolated?.name==='flight'){
      const focus=new V(2.84,0,6.65)
      camera.position.add(focus.clone().sub(controls.target))
      controls.target.copy(focus)
      camera.zoom=1.37
      camera.updateProjectionMatrix();controls.update()
    }
  }
  refresh()
}
function all(){
  const old=lastWhole
  change(active)
  if(old&&old.mode===active){
    position(old.spread)
    camera.position.copy(old.pos);camera.lookAt(old.focus)
    camera.zoom=old.zoom
    fit()
    camera.position.copy(old.pos);controls.target.copy(old.focus)
    camera.updateProjectionMatrix();controls.update();refresh()
  }
}
function cycle(dir){
  if(isolated)change(active,choices[(choices.indexOf(isolated)+choices.length+dir)%choices.length])
}
function scale(zoom){
  halt()
  camera.zoom=T.MathUtils.clamp(camera.zoom*zoom,controls.minZoom,controls.maxZoom)
  camera.updateProjectionMatrix();controls.update();refresh()
}
function detail(e){
  if(!showing||!groups.length||isolated)return
  const r=canvas.getBoundingClientRect()
  const ray=new T.Raycaster()
  ray.setFromCamera(new T.Vector2((e.clientX-r.left)*2/r.width-1,1-(e.clientY-r.top)*2/r.height),camera)
  const hit=ray.intersectObjects(groups.filter(g=>g.visible),true).find(h=>
      !h.object.material.clippingPlanes||h.object.material.clippingPlanes.every(p=>p.distanceToPoint(h.point)>=0))
  if(hit)change(active,hit.object.parent)
}
function close(){
 if(!showing)return
 ++loadSerial;halt();showing=false
 el('title').textContent=originalTitle;el('note').textContent=originalNote
 frame.hidden=false;view.hidden=true;open.hidden=false
}
async function enter(){
  if(showing)return
  const serial=++loadSerial
  showing=true
  originalTitle=el('title').textContent;originalNote=el('note').textContent
  frame.hidden=true;view.hidden=false;open.hidden=true
  await new Promise(done=>requestAnimationFrame(done))
  try{
    initialized??=initialize()
    await initialized
    if(!showing||serial!==loadSerial)return
    dimensions()
    const viewKey=el('reel').querySelector('[aria-pressed=true]')?.dataset.shot
    const mode=viewKey==='45-01'?'parts':viewKey!=='41-01'&&viewKey?.startsWith('41-')?'cut':'full'
    change(mode)
    const matching=choices.find(o=>o.name===partFromPhoto[viewKey])
    if(matching)change(mode,matching)
    canvas.focus({preventScroll:true})
  }catch(error){
    console.error(error)
    feedback.textContent='3D unavailable · Use Photos'
    view.classList.remove('loading');view.classList.add('failed')
  }
}
for(const button of modes)button.onclick=()=>{
  if(controls&&settings)change(button.dataset.form,null,true)
}
el('reverse3d').onclick=close
el('backToAll').onclick=all
el('partPrev').onclick=()=>cycle(-1)
el('partNext').onclick=()=>cycle(1)
select.onchange=()=>{
 const next=choices.find(o=>o.name===select.value)
 next?change(active,next):all()
}
el('startOver').onclick=()=>{if(settings)change(active,isolated)}
el('zoomIn3d').onclick=()=>scale(1.33)
el('zoomOut3d').onclick=()=>scale(1/1.33)
range.addEventListener('input',()=>{halt();position(+range.value/1000);fit()})
play.onclick=()=>{
  if(playing)return halt()
  halt();playing=true
  if(spread===0||spread===1)sign=spread===1?-1:1
  play.title='Pause assembly';play.setAttribute('aria-label','Pause assembly')
  el('playIcon').setAttribute('d','M6.5 4v12M13.5 4v12')
  raf=requestAnimationFrame(run)
}
let pressed=null
canvas.addEventListener('pointerdown',e=>{pressed=e.isPrimary&&e.button===0?[e.clientX,e.clientY]:null})
canvas.addEventListener('pointermove',e=>{if(pressed&&Math.hypot(e.clientX-pressed[0],e.clientY-pressed[1])>5)pressed=null})
canvas.addEventListener('pointercancel',()=>{pressed=null})
canvas.addEventListener('pointerup',e=>{if(pressed)detail(e);pressed=null})
document.addEventListener('keydown',e=>{
  if(!showing||e.ctrlKey||e.altKey||e.metaKey||!settings)return
  if((e.target===range||e.target===select)&&['ArrowLeft','ArrowRight','ArrowDown','ArrowUp','Home','End'].includes(e.key))return e.stopImmediatePropagation()
  const f={Escape:()=>isolated?all():close(),r:()=>change(active,isolated),'[':()=>cycle(-1),']':()=>cycle(1),'+':()=>scale(1.35),'=':()=>scale(1.35),'-':()=>scale(1/1.35)}
  if(e.key===' '&&active==='parts'&&!isolated&&e.target===canvas)f[' ']=()=>play.click()
  if(f[e.key]){e.preventDefault();e.stopImmediatePropagation();f[e.key]()}
},true)
document.addEventListener('atlasclose',close)
open.onclick=enter
open.hidden=false
