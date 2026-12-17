import {firstFrame} from './first-frame.js'
import {unpackAsync} from './transfer.js'
import * as T from 'three'
import {windowSites} from './windows.js'
import { Rotor } from './rotor.js'
import { Assembly } from './assembly.js'
import { Travel } from './travel.js'
import { Departure } from './departure.js'
import { Workshop } from './workshop.js'
import { enclosure } from './meter.js'
import { clipSight } from './sight.js'
import { Placards, pickedPart } from './placards.js'
import { throughFloor } from './deck-cull.js'
import { Finish } from './finish.js'
import { lightingGroup, illuminate, paint } from './night.js'
import { Radiance } from './radiance.js'
import {boardingSurface} from './boarding.js'
import { cabinSurface } from './cabin-light.js'
import { access, locate } from './visibility.js'
import {installFoil} from './foils.js'
import { setupCoatings, coat, harnessUV } from './coatings.js'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { A, block, shots } from './library.js'
import { ready, unpack, unbase64 } from './decode.js'

const V=T.Vector3, M=T.Matrix4
const Z=new V(0,0,1)
const fullScenes=new Set(['01','02','19','21','22','24','25','26','27','42','43','46','47','50'])
const visibleAirframe=new Set([0,1,2,3,4,5,6,7,8,24,31,32,34])
const from=(a)=>new V().fromArray(a)
const clamp=(x,l,h)=>Math.max(l,Math.min(x,h))
const frame=()=>new Promise(resolve=>requestAnimationFrame(resolve))
const maxSide=(x)=>Math.max(x.x,x.y,x.z)

// The service poses include the lifted radome, the engine covers, the
// extended flaps and the unloaded bogies. Even while they move, cameras
// outside this volume can safely push the near plane away from the eye.
const stillHull=new T.Box3(new V(-.1,-40,-.2),new V(73,40,24.3))
const flyingHull=new T.Box3(new V(-.2,-40.5,-1.7),new V(73.5,40.5,25))
const serviceHull=new T.Box3(new V(-7,-41,-2.),new V(77,41,26))
const mobile=matchMedia('(pointer:coarse)').matches


// Actual object transforms, including lifted and exploded collection instances.
for(const [id,obj] of A.items.entries()){
  obj.id=id
  obj.xf=obj.matrix?new M().fromArray(obj.matrix):new M()
  const mesh=A.meshes[obj.mesh], box=mesh.b
  obj.box=new T.Box3(from(box),from(box.slice(3))).applyMatrix4(obj.xf)
  obj.size=obj.box.getSize(new V())
  obj.diameter=obj.size.length()
  obj.mid=obj.box.getCenter(new V())
  const flying=A.flight&&id>=A.flight.start
  obj.group=flying?A.groups.indexOf(obj.path[0]):mesh.g
  obj.folded=!!flying&&/^(NU •|[BW]U–)/.test(obj.name)
  obj.inside=!visibleAirframe.has(obj.group) || /Wing structure|Core • three shafts|Flight control mechanisms/.test(obj.path.at(-1))
  if(obj.folded)obj.inside=!obj.name.includes('Door')
  if(obj.props?.installation)obj.inside=!(obj.props.layer==='Fan'||obj.name.includes('Bypass •')||obj.name.includes('Inspection •')||obj.name.includes('Flow splitter')||obj.name.includes('Doubler rings and containment wraps'))
  if(A.travel&&id>=A.travel.start&&(!A.beds||id<A.beds.start))obj.inside=false
  if(obj.props?.service||obj.props?.departure)obj.inside=false
  obj.small=!!obj.props?.['Painted fasteners']
  obj.plate=obj.name.startsWith('Locator •')
  // Only from a seated camera or while walking in a closed aircraft. Do
  // not cull the outer half of the glazing, exits or far wing surfaces.
  const g=obj.group,l=obj.path.at(-1),n=obj.name
  obj.cabinLevel=g===9||g===11||g===16?-1:g===10||g===12||g===17?1:
    g===18?(l.startsWith('Main')?-1:1):
    g===15?(l.startsWith('WC M')?-1:1):g===14?(l.startsWith('GM')?-1:1):
    (g===1||g===0)&&/^[UM](\d| • )/.test(n)?(n[0]==='M'?-1:1):0
  obj.concealed=g===6||g===8||g>=19&&g!==27&&obj.path[0]!=='Reading lights'||g===27&&!l.startsWith('FCRC • passage')||
    g===0&&(l.endsWith('Flush fasteners')||l.endsWith('Outer shell')&&!/Cut skin|Polished rims|Pressure panes/.test(n))||
    g===2&&/structure|mechanisms|tank fittings/.test(l)||g===5&&(/Core • three shafts/.test(l)||obj.props?.installation&&obj.inside)||
    g===15&&/Vacuum unit|Vanity/.test(n)
}


locate(A.meshes)

class Library {
  constructor(stage) {
    this.stage=stage
    this.parts=new Map()
    this.data=new Map()
    this.finishes=new Map()
    this.textures=new Map()
    this.clock=0
    this.bytes=0
    this.table=new T.DataTexture(new Float32Array(A.finishes.flat()),3,A.finishes.length,T.RGBAFormat,T.FloatType)
    this.table.needsUpdate=true
    this.ready=stage.radiance.ready.then(meta=>setupCoatings(this,meta.coatings,meta.standards,meta.harness))
  }
  load(key) {
    if(!this.data.has(key)){
      const loading=this.stage.radiance.ready.then(async()=>{
        const bytes=async file=>unpackAsync(unbase64(await block(file)))
        return Promise.all([bytes(key),this.stage.radiance.access.has(key)&&bytes('ao-'+key)])
      })
      this.data.set(key,loading)
      if(this.data.size>27)this.data.delete(this.data.keys().next().value)
    }
    return this.data.get(key)
  }
  texture(id,large) {
    const info=A.textures[id], small=info.small&&!large
    const name='art-'+id+(small?'-s':'')
    if(this.textures.has(name))return this.textures.get(name)
    const img=new Image()
    const texture=new T.Texture(img)
    this.textures.set(name,texture)
    texture.colorSpace=T.SRGBColorSpace
    texture.flipY=false
    texture.anisotropy=large?4:2
    if(info.repeat)texture.wrapS=texture.wrapT=T.RepeatWrapping
    img.onload=()=>{texture.needsUpdate=true;this.stage.request()}
    img.onerror=()=>this.stage.failure('Unable to decode '+info.name)
    block(name).then(b=>{img.src='data:image/webp;base64,'+b}).catch(this.stage.failure)
    return texture
  }
  material(d,high,style=null,cabin=false,block=-1,spinning=false,rail=null,hatch=false,foil=null) {
    // Keep shader costs tied to the lights that can reach this material.
    // The feature string is part of both the material and GL program keys.
    // A cached material may be revisited after loading another entire rig.
    const light=this.stage.radiance
    cabin=!!((cabin||d.alpha===2&&window.LIGHT_TUNE?.insideGlass!==false)&&light.cabin.current)
    const partition=cabin&&d.alpha!==2&&!light.service.key&&!light.exhibit.key&&window.LIGHT_TUNE?.split!==false
    const pane=d.pane&&!cabin&&light.windows.key
    const features=(pane?'p':'')+(cabin?'c':'')+(partition?'i':'')+(light.bounce.key?'b':'')+
      (light.outer.key&&!cabin?'h':'')+(light.exhibit.key?'e':'')+(light.exhibit.detail&&!spinning?(light.exhibit.detail.casing?'qv':'q'):'')+(light.service.key?'s':'')+(light.service.work.detail&&!cabin?(light.service.work.key==='02'&&!spinning?(light.service.work.detail.casing?(light.service.work.detail.scatter?'oaz':'oa'):'o'):hatch?(light.service.work.detail.casing?'ua':'u'):light.service.key?'j':''):'')+(d.braid?'w':'')+(rail!==null?'t':'')+(foil?'f':'')
    const tex=style?.screen!==undefined&&A.night.summit.includes(d.tex)?style.screen:d.tex
    const large=tex>=0 && (!A.textures[tex].small||high)
    const k=tex+'-'+d.alpha+'-'+Number(large)+'@'+features+'#'+block+(rail!==null?'t'+rail:'')+(foil||'')+(style?'night'+Number(style.interior)+style.slot:'')
    if(this.finishes.has(k))return this.finishes.get(k)
    const mat=new T.MeshPhysicalMaterial({
      clearcoat:1,clearcoatRoughness:.17,sheen:1,
      color:0xffffff,roughness:.55,metalness:0.,side:T.DoubleSide,
      map:tex<0?null:this.texture(tex,large),transparent:d.alpha===2,
      depthWrite:d.alpha!==2,alphaTest:d.alpha===1?.33:0
    })
    mat.forceSinglePass=true
    // A material table in vertex space lets coloured wires, fan blades and
    // hundreds of fasteners draw together, with separate physical finishes.
    mat.customProgramCacheKey=()=>(style?style.interior?'lamps':'moon':'day')+d.alpha+features
    mat.onBeforeCompile=shader=>{
      shader.uniforms.coatings={value:paint(this,style)}
      const io='varying vec4 vPigment; varying vec4 vFinish; varying vec4 vLamp;\n'
      shader.vertexShader='uniform highp sampler2D coatings; attribute float finish;\n'+io+shader.vertexShader
      shader.vertexShader=shader.vertexShader.replace('#include <begin_vertex>',[
        '#include <begin_vertex>','int p=int(finish+0.5);',
        'vPigment=texelFetch(coatings,ivec2(0,p),0);',
        'vFinish=texelFetch(coatings,ivec2(1,p),0);',
        'vLamp=texelFetch(coatings,ivec2(2,p),0);'
      ].join('\n'))
      shader.fragmentShader=io+shader.fragmentShader
      shader.fragmentShader=shader.fragmentShader
        .replace('#include <color_fragment>','#include <color_fragment>\n vec3 atlasRGB=diffuseColor.rgb; diffuseColor *= vPigment;')
        .replace('#include <roughnessmap_fragment>','float roughnessFactor = max(.055,vFinish.r);')
        .replace('#include <metalnessmap_fragment>','float metalnessFactor = vFinish.g;')
        .replace('#include <emissivemap_fragment>',[
          'totalEmissiveRadiance = vLamp.rgb*mix(vec3(1.),atlasRGB,vLamp.a);'
        ].join('\n'))
      illuminate(shader,style)
      access(shader,light,features,block)
      if(rail!==null)light.landing.install(shader,rail)
      if(foil)installFoil(shader,light.exhibit,foil)
      coat(shader,this,d.alpha,d.braid)
      if(pane)light.windows.install(shader)
      if(cabin)light.cabin.install(shader,true,d.alpha===2,partition)
      else shader.fragmentShader='const float cabinPart=0.;\n'+shader.fragmentShader
    }
    const passes=d.alpha===2&&this.laminate?[this.laminate,mat]:mat
    this.finishes.set(k,passes)
    return passes
  }
  unpackOne(key,level,id,[buffer,visible]) {
    if(this.parts.has(key))return this.parts.get(key)
    const mesh=A.meshes[id]
    const raw=unpack(buffer,mesh[level+'f'][1],mesh[level])
    let pos=mesh[level+'vis']
    const parts=raw.map((d,i)=>{
      const g=new T.BufferGeometry()
      g.setAttribute('position',new T.BufferAttribute(d.position,3))
      g.setAttribute('normal',new T.BufferAttribute(d.normal,3,true))
      g.setAttribute('finish',new T.BufferAttribute(d.finish,1))
      const n=2*d.finish.length
      const ao=visible?visible.slice(pos,pos+n):new Uint8Array(n).fill(255)
      if(ao.length!==n)throw new Error('Visibility stream incomplete')
      g.setAttribute('access',new T.BufferAttribute(ao,2,true))
      pos+=n
      if(d.uv)g.setAttribute('uv',new T.BufferAttribute(d.uv,2))
      const pane=windowSites(this,g,d)
      const braid=i===0&&harnessUV(this,g,id,level,d.finish.length)
      g.setIndex(new T.BufferAttribute(d.index,1))
      if(d.alpha===2){
        g.addGroup(0,d.index.length,0)
        g.addGroup(0,d.index.length,1)
      }
      if(d.targets.length){
        g.morphTargetsRelative=true
        g.morphAttributes.position=d.targets.map(t=>new T.BufferAttribute(t.delta,3))
        g.morphAttributes.normal=d.targets.map(t=>new T.BufferAttribute(t.normal,3))
      }
      const weight=d.index.byteLength+d.targets.reduce((n,t)=>n+t.delta.byteLength+t.normal.byteLength,0)+Object.values(g.attributes).reduce((s,a)=>s+a.array.byteLength,0)
      g.computeBoundingSphere()
      this.bytes+=weight
      return {g,d:{tex:d.tex,alpha:d.alpha,braid,pane},weight}
    })
    const record={parts,used:this.clock}
    this.parts.set(key,record)
    return record
  }
  trim(protect){
    const limit=mobile?110e6:280e6
    if(this.bytes<limit)return
    for(const [key,value] of [...this.parts.entries()].sort((a,b)=>a[1].used-b[1].used)){
      if(protect.has(key))continue
      this.parts.delete(key)
      for(const p of value.parts){p.g.dispose();this.bytes-=p.weight}
      if(this.bytes<limit*.84)break
    }
  }
}

export class Aircraft {
  constructor(canvas,notify,failure) {
    this.canvas=canvas
    this.notify=notify
    this.failure=failure
    this.scene=new T.Scene()
    this.canvas.style.touchAction='none'
    this.renderer=new T.WebGLRenderer({canvas,antialias:true,alpha:true,powerPreference:'high-performance',preserveDrawingBuffer:true})
    const r=this.renderer
    r.setClearColor(0,0);r.toneMapping=T.AgXToneMapping
    r.shadowMap.enabled=true;r.shadowMap.type=T.PCFSoftShadowMap
    r.shadowMap.autoUpdate=false
    this.model=new T.Group();this.scene.add(this.model)
    this.finish=r.extensions.has('EXT_color_buffer_float')?new Finish(r,mobile):null
    this.radiance=new Radiance(this,mobile)
    this.perspective=new T.PerspectiveCamera(45,1,.014,1200)
    this.ortho=new T.OrthographicCamera(-1,1,1,-1,.014,1200)
    for(const c of [this.perspective,this.ortho])c.up.copy(Z)
    this.live=this.perspective
    this.source=new Library(this)
    this.seated=false;this.pin=document.getElementById('pin')
    this.canvas.addEventListener('wheel',e=>{
      if(!this.seated||!this.enabled)return
      e.preventDefault()
      this.magnify(Math.exp(-clamp(e.deltaY,-140,140)*.0027))
    },{passive:false})
    const fingers=new Map()
    const separation=()=>{const [a,b]=[...fingers.values()];return b?Math.hypot(a.x-b.x,a.y-b.y):0}
    this.canvas.addEventListener('pointerdown',e=>fingers.set(e.pointerId,{x:e.clientX,y:e.clientY}))
    this.canvas.addEventListener('pointermove',e=>{
      if(!this.seated||!fingers.has(e.pointerId))return
      const d=separation()
      fingers.set(e.pointerId,{x:e.clientX,y:e.clientY})
      if(d>0&&fingers.size===2)this.magnify(separation()/d)
    })
    for(const ev of ['pointerup','pointercancel','lostpointercapture'])this.canvas.addEventListener(ev,e=>fingers.delete(e.pointerId))
    this.ticket=0;this.signature=''
    this.step=0;this.enabled=false;this.orbit=null
    this.clip=null;this.activeShot=null;this.pickInfo=null
    this.queue=false;this.hold=0;this.revision=0;this.needsUpdate=false
    this.plane=new T.Plane(Z.clone(),0)
    this.handles=[]
    this.firstFrame=firstFrame(r.getContext()).then(()=>{
      r.setClearColor(0,0)
      this.canvas.addEventListener('webglcontextlost',e=>{
        this.finish?.cancel()
        e.preventDefault();this.failure('3D paused by the browser. The full gallery is available.')
      })
    })
  }
  resize() {
    this.width=this.canvas.clientWidth||innerWidth
    this.height=this.canvas.clientHeight||innerHeight
    const ratio=Math.min(devicePixelRatio,mobile?2:1.75,Math.sqrt(4.5e6/(this.width*this.height)))
    this.renderer.setPixelRatio(ratio)
    this.renderer.setSize(this.width,this.height,false)
    if(this.enabled&&this.activeShot){this.project();this.request();this.afterMove(110)}
  }
  environment(scene) {
    this.clouds=A.flight?.skies[scene]
    this.dusk=this.clouds==='twilight'
    this.night=this.clouds==='night'
    this.canvas.dataset.illumination=this.clouds||'airfield'
  }
  changeFlight(id){
    if(!this.seated)return
    this.activeShot=this.walk?{...this.activeShot,scene:A.flight.skies[id.slice(0,2)]?id.slice(0,2):'01'}:shots[id]
    this.environment(this.activeShot.scene)
    this.epoch++
    this.ticket++
    clearTimeout(this.hold)
    this.refresh().catch(this.failure)
  }
  setShot(id,selection=null,alternate=null) {
    this.finish?.cancel()
    this.canvas.hidden=false
    this.enabled=true;this.activeShot=alternate||shots[id];this.pickInfo=selection
    this.ticket++
    this.epoch=(this.epoch||0)+1
    this.orbit?.dispose()
    const shot=this.activeShot
    this.environment(shot.scene)
    this.rotor=A.rotor?.spinning.includes(shot.scene)&&!selection&&!this.walk&&!this.motion?new Rotor(this):null
    this.travel=A.travel?.scenes.includes(shot.scene)&&!selection&&!this.walk&&!this.motion?new Travel(this,shot.native):null
    this.departure=shot.scene==='50'&&A.departure&&!selection&&!this.walk&&!this.motion?new Departure(this,shot):null
    this.workshop=shot.scene==='48'&&A.workshop&&!selection&&!this.walk&&!this.motion?new Workshop(this):null
    this.assembly=shot.scene==='45'&&A.assembly&&!selection&&!this.walk&&!this.motion?new Assembly(this,shot):null
    delete this.canvas.dataset.separation
    delete this.canvas.dataset.blocks
    delete this.canvas.dataset.service
    delete this.canvas.dataset.gear
    delete this.canvas.dataset.departure
    delete this.canvas.dataset.shafts
    this.seated=!!selection?.seated||!!this.walk
    this.pin.hidden=true
    this.width=this.canvas.clientWidth||innerWidth
    this.height=this.canvas.clientHeight||innerHeight
    const isOrtho=shot.ortho>0&&!selection
    this.live=isOrtho?this.ortho:this.perspective
    const cam=this.live
    cam.clearViewOffset();cam.zoom=1
    this.currentMatrix=new M().fromArray(shot.world)
    cam.position.setFromMatrixPosition(this.currentMatrix)
    let target=from(shot.focus)
    let distance=target.distanceTo(cam.position)
    this.frameWidth=shot.ortho||distance*36/shot.lens
    const obj=selection?A.items[selection.id]:null
    if(this.walk){
      const [x,y,z,az,pitch]=this.walk.pose
      cam.position.set(x,y,z)
      target=cam.position.clone().addScaledVector(this.gaze(az,pitch),.001)
      distance=.001;this.frameWidth=.001*36/16.7
    }else if(this.seated){
      const pose=(selection.lying?A.beds.eyes:A.eyes)[obj.props.seat_id]
      cam.position.copy(from(pose.eye))
      target=cam.position.clone().addScaledVector(from(pose.direction),.001)
      distance=.001
      this.frameWidth=.001*36/pose.lens
    }else if(selection) {
      const isSeat=obj.props?.seat_id
      const zoom=Math.max(.083,obj.diameter*(isSeat?1.38:1.37))
      this.frameWidth=zoom
      target=obj.mid.clone()
      if(obj.props?.shaft&&obj.props.half!=='Single'){
        // Mounted pairs sit on four different swept axes. Fit the actual
        // halves in this view, including the single exposed half of a cut.
        const pair=new T.Box3()
        for(const i of this.halves(obj))pair.union(A.items[i].box)
        target=pair.getCenter(new V())
        this.frameWidth=Math.max(.083,pair.getSize(new V()).length*1.35)
      }
      const aim=isSeat?new V(-1,(obj.props.travel_class==='First'?1.28:.51)*(obj.mid.y>0?-1:1),selection.context?2.16:(obj.props.travel_class==='First'?.97:.42)):new V(-.57,-1,.52)
      if(isSeat) {
        target.z=obj.box.min.z+obj.size.z*.57
        this.frameWidth=Math.max(1.71,obj.size.z*(selection.context?2.69:1.93),obj.size.x*(selection.context?1.98:1.58))
      }
      distance=this.frameWidth*(isSeat&&selection.context?.98:1.28)
      cam.position.copy(target).addScaledVector(aim.normalize(),distance)
    }
    cam.up.copy(Z)
    if(!selection&&!alternate){
      const gaze=new V().setFromMatrixColumn(this.currentMatrix,2).negate()
      const actual=new V().setFromMatrixColumn(this.currentMatrix,1)
      if(Math.abs(gaze.z)>.999999){
        // Near a vertical sightline, world up has no stable screen direction.
        // Keep the saved camera basis and tilt the orbit pole just off the view.
        gaze.normalize()
        target.copy(cam.position).addScaledVector(gaze,distance)
        cam.up.copy(actual).multiplyScalar(.02).addScaledVector(gaze,Math.sign(gaze.z)).normalize()
      }else if(['24','25','26','27','43','44','50'].includes(shot.scene)){
        const normal=new V().copy(Z).projectOnPlane(gaze).normalize()
        const roll=Math.atan2(gaze.dot(normal.clone().cross(actual)),normal.dot(actual))
        cam.up.applyAxisAngle(gaze,roll)
      }
    }
    this.initialDistance=distance
    this.baseTarget=target.clone()
    this.pivot=target
    this.orbit=new OrbitControls(cam,this.canvas)
    this.orbit.target.copy(target)
    this.orbit.enableDamping=false;this.orbit.zoomToCursor=true
    this.orbit.zoomSpeed=1.19
    this.orbit.rotateSpeed=.75
    this.orbit.minDistance=.014;this.orbit.maxDistance=650
    this.orbit.minZoom=.19;this.orbit.maxZoom=680
    this.orbit.maxPolarAngle=Math.PI-.001
    if(this.seated){
      this.orbit.minDistance=.001;this.orbit.maxDistance=.001
      this.orbit.enableZoom=false;this.orbit.enablePan=false;this.orbit.rotateSpeed=-.44
    }
    if(this.walk){
      this.orbit.enabled=false
      this.lastWalk=cam.position.clone()
    }
    this.orbit.screenSpacePanning=true
    this.orbit.update()
    this.resize()
    this.orbit.addEventListener('change',()=>{
      if(!this.enabled)return
      this.request()
      this.afterMove(135)
    })
    this.orbit.addEventListener('end',()=>this.afterMove(55))
    this.setSlice(null,false)
    this.initial=true
    this.refresh().catch(this.failure)
  }
  project() {
    const cam=this.live,s=this.activeShot,focus=this.pickInfo
    const a=this.width/this.height
    const study=(A.rotor?.scenes.includes(s.scene)||!!this.travel||!!this.departure)&&!this.seated
    const interior=this.seated||!focus && !s.ortho && this.frameWidth<15.2&&!(study&&this.frameWidth>4.5)
    const spare=clamp(1-((this.width<690?188:227)/this.height),.47,.84)
    const expansive=this.frameWidth>38&&this.activeShot.scene!=='04'&&!this.assembly
    const content=expansive?.445:.575
    const fit=interior?(a<1?Math.max(.69,.875*a):1.):Math.max(1,a*content/spare)
    let worldWidth=this.frameWidth*fit
    let halfUI=this.walk?.033:interior?.014:(this.width<690?.041:.056)
    if(!focus&&s.scene==='21'&&cam.isOrthographicCamera&&Math.abs(s.world[10])>.999999){
      // Frame both wingtips between the header and the filmstrip. In portrait,
      // use the available width instead of shrinking the plan to a wide print.
      const top=document.getElementById('modes').getBoundingClientRect().bottom
      const bottom=document.getElementById('navigation').getBoundingClientRect().top
      if(bottom>top){
        const scale=Math.min(this.width*.88/A.dimensions.Length.metres,(bottom-top)*.90/A.dimensions.Span.metres)
        worldWidth=this.width/scale
        halfUI=.5-(top+bottom)/(2*this.height)
      }
    }
    if(focus&&!this.seated)worldWidth*=1.08
    if(this.motion)worldWidth*=this.width>=780?Math.min(1.54,1+313/this.width):([6,14,15,16,17,18].includes(this.motion.index)?1.30:1.17)
    if(cam.isPerspectiveCamera) {
      cam.aspect=a
      cam.fov=2*Math.atan(worldWidth/(2*a*this.initialDistance))*180/Math.PI
      cam.fov=Math.min(cam.fov,105)
    }else{
      cam.left=-worldWidth/2;cam.right=worldWidth/2;cam.top=worldWidth/a/2;cam.bottom=-cam.top
    }
    const side=this.motion&&this.width>=780
    const dx=(focus?0:s.sx/fit)-(side?Math.min(167/this.width,.219):0)
    const dy=(focus?0:s.sy/fit)-halfUI/a+(this.motion&&!side?Math.min(115/this.width,.27):0)
    const w=1000,h=w/a
    cam.setViewOffset(w,h,dx*w,-dy*w,w,h)
    cam.updateProjectionMatrix();cam.updateMatrixWorld(true)
  }
  stop() {
    this.finish?.cancel()
    this.enabled=false
    this.ticket++
    clearTimeout(this.hold)
    this.orbit?.dispose();this.orbit=null
    this.canvas.hidden=true
  }
  gaze(a,p){
    return new V(Math.cos(a)*Math.cos(p),Math.sin(a)*Math.cos(p),Math.sin(p))
  }
  walkTo([x,y,z,a,p],jump=false) {
    if(!this.enabled||!this.walk)return
    const cam=this.live
    cam.position.set(x,y,z)
    this.orbit.target.copy(cam.position).addScaledVector(this.gaze(a,p),.001)
    cam.lookAt(this.orbit.target)
    this.request()
    if(jump||this.lastWalk.distanceTo(cam.position)>.71){
      this.lastWalk.copy(cam.position)
      clearTimeout(this.hold)
      this.refresh().catch(this.failure)
    }
  }
  afterMove(delay) {
    clearTimeout(this.hold)
    this.hold=setTimeout(()=>{if(this.enabled)this.refresh().catch(this.failure)},delay)
  }
  setSlice(slice,refresh=true) {
    this.clip=slice
    if(slice){
      const o=slice.reverse?1:-1
      this.plane.normal.set(0,0,0).setComponent(slice.axis,o)
      this.plane.constant=-slice.value*o
      this.renderer.clippingPlanes=[this.plane]
    }else this.renderer.clippingPlanes=[]
    if(refresh){this.request();this.afterMove(90)}
  }
  sectionBox() {
    if(this.assembly)return this.assembly.envelope()
    const b=new T.Box3()
    for(const id of this.itemList())b.union(A.items[id].box)
    return b
  }
  halves(obj){
    const same=A.scenes[this.activeShot.scene].items.filter(i=>A.items[i].mesh===obj.mesh&&A.items[i].props?.installation===obj.props.installation)
    return same.length?same:[obj.id]
  }
  itemList(){
    const pick=this.pickInfo
    if(this.assembly)return this.assembly.ids
    if(this.motion)return A.motion.active
    if(this.seated){
      if(pick?.lying&&!this.walk)return this.night?A.scenes['47'].items:this.clouds?A.beds.flight:A.scenes['46'].items
      return A.scenes[this.night?'27':this.clouds?this.activeShot.scene:'01'].items
    }
    if(!pick)return A.scenes[this.activeShot.scene].items
    if(!pick.context){
      const obj=A.items[pick.id]
      if(obj.props?.shaft)return this.halves(obj)
      if(!obj.props?.seat_id)return [pick.id]
      const tag='Locator • '+obj.props.seat_id
      const plate=A.scenes['01'].items.find(i=>A.items[i].name===tag)
      return plate==null?[pick.id]:[pick.id,plate]
    }
    const items=A.scenes[this.activeShot.scene].items
    return items.includes(pick.id)?items:[...items,pick.id]
  }
  range(cam){
    const dist=cam.position.distanceTo(this.orbit.target)
    if(cam.isPerspectiveCamera){
      // Keep submillimetre graphics separate from the shell even at the
      // 130 m opening position. A millimetre near plane loses depth precision.
      const scene=this.activeShot.scene
      const moving=this.travel||this.departure
      const service=this.workshop||this.motion
      let hull=moving?flyingHull:service?serviceHull:stillHull
      if(this.assembly)hull=this.assembly.bounds()
      if(this.pickInfo&&!this.pickInfo.context)hull=A.items[this.pickInfo.id].box
      else if(['37','38','39','40','04','20','23'].includes(scene))hull=null
      // Convert radial clearance to a conservative perpendicular distance
      // using the most oblique corner of the current, possibly shifted lens.
      const m=cam.projectionMatrix.elements
      const fraction=.89/Math.hypot(1,(1+Math.abs(m[8]))/m[0],(1+Math.abs(m[9]))/m[5])
      const nearest=hull?hull.distanceToPoint(cam.position)*fraction:0
      cam.near=Math.max(clamp(dist*.0028,.006,.42),nearest)
      cam.far=Math.max(210,dist*3.2)
      const set=this.radiance.meta.stages[scene]
      if(set?.kind==='backdrop'&&cam.position.z>set.floor&&window.LIGHT_TUNE?.studioRange!==false){
        // A low camera can see the foreground sweep many metres before
        // it reaches the aircraft. Keep the existing near precision on
        // every ray, down to the actual edge of the shifted sensor.
        const m2=cam.matrixWorld.elements
        const reach=m2[10]+Math.abs(m2[2]/m[0])*(1+Math.abs(m[8]))+Math.abs(m2[6]/m[5])*(1+Math.abs(m[9]))
        if(reach>0)cam.near=Math.min(cam.near,Math.max(.006,.98*(cam.position.z-set.floor)/reach))
        cam.far=Math.max(cam.far,157+Math.hypot(cam.position.x-35,cam.position.y,cam.position.z-set.floor))
      }
      if(set?.kind==='airfield'&&cam.position.z>0){
        cam.near=Math.min(cam.near,Math.max(.006,.4*cam.position.z))
        cam.far=Math.max(4480,cam.far)
      }
      cam.updateProjectionMatrix()
    }
  }
  selection() {
    const cam=this.live,scope=this.pickInfo
    cam.updateMatrixWorld(true)
    // Camera objects are reused. Compute the near clip for the new eye
    // before streaming, so a preceding distant view cannot cull the cabin.
    this.range(cam)
    const frustum=new T.Frustum().setFromProjectionMatrix(new M().multiplyMatrices(cam.projectionMatrix,cam.matrixWorldInverse))
    const focus=this.orbit.target
    const width=this.seated?2.42:cam.isPerspectiveCamera?2*Math.tan(cam.fov*Math.PI/360)*cam.aspect*cam.position.distanceTo(focus):(cam.right-cam.left)/cam.zoom
    const opened=!!this.clip||!!scope&&!this.seated
    const full=this.seated||fullScenes.has(this.activeShot.scene)
    const eye=cam.position
    const outside=eye.x<-.2||eye.x>70.6||Math.abs(eye.y)>4.47||eye.z>11.89||eye.z<1.53
    const far=full&&!opened&&outside&&width>10.9&&this.activeShot.scene!=='19'
    const selections=new Map()
    const bounds=new T.Box3()
    const shortView=(width<15||cam.isOrthographicCamera&&cam.zoom>2)
    const diag=cam.isPerspectiveCamera?cam.position.distanceTo(focus):width
    const twoLevels=this.seated&&(eye.x<14.2||eye.x>50.1)
    const deck=eye.z<8.05?-1:1
    for(const id of this.itemList()){
      const p=this.assembly?.item(id)||A.items[id]
      if(this.activeShot.id==='39-04'&&!scope&&p.props?.half==='Near'&&p.name.startsWith('Inspection •'))continue
      if(this.seated){
        if(p.concealed)continue
        const dx=Math.abs(eye.x-p.mid.x)
        // Keep both levels around either staircase without bringing in
        // every seat, bin and trolley on the opposite side of the floor.
        if(p.cabinLevel&&p.cabinLevel!==deck&&(!twoLevels||dx>10.9&&p.size.x<14))continue
        if(p.plate&&dx>7.8)continue
        if((p.group===9||p.group===10)&&dx>24.5)continue
        if(p.group===7&&eye.x>12)continue
      }
      const flying=this.departure&&(p.props?.departure||p.props?.travel!=null||A.departure.drives[id])
      const travelling=flying||this.travel&&p.props?.travel!=null||(this.workshop||this.motion?.airframe)&&p.props?.swing
      const driven=this.motion&&id>=A.motion.start
      const engines=(this.motion||this.departure)&&(p.group===5||p.group===25)&&p.box.distanceToPoint(eye)<15
      const external=(flying&&(p.props?.departure||p.props?.travel!=null))||(this.activeShot.scene==='26'&&p.folded)||(driven&&!/Tailplane structure|Flight deck|Cabin mechanisms/.test(p.path[0]))
      if(far&&p.inside&&!external&&!engines)continue
      // Look-around mode always keeps the visible immediate surroundings, even
      // on a rapid turn. The window and the entire wing remain available.
      if(this.seated&&p.group!==0&&p.group!==1&&p.group!==2&&p.group!==5&&p.group!==4){
        if(p.box.distanceToPoint(eye)>14.8&&p.group!==9&&p.group!==10)continue
      }
      if(p.small&&width>6.8 && scope?.id!==id)continue
      if(p.plate&&width>18)continue
      const depth=p.box.distanceToPoint(eye)
      // Open cargo doors reveal the opposite wall and freight beyond the
      // usual exterior streaming radius. Retain the full compartment.
      const throughDoor=(this.activeShot.scene==='19'||this.motion)&&p.group===19
      if(!opened&&full&&outside&&p.inside&&depth>10.45&&!external&&!engines&&!throughDoor)continue
      const visible=frustum.intersectsBox(p.box)
      const ortho=cam.isOrthographicCamera
      if(shortView&&!visible&&!this.assembly&&!travelling&&!this.seated&&scope?.id!==id&&!(driven&&depth<13)){
        if(ortho&&p.box.distanceToPoint(focus)>width*.91)continue
        if(!ortho&&depth>clamp(diag*1.65,2.4,14))continue
      }
      if(p.diameter<.40 && ((ortho?width:depth)*.00072>p.diameter))continue
      const m=A.meshes[p.mesh]
      let high=this.seated?depth<2.8:scope?.id===id||visible&&(ortho?width<(mobile?8.2:15.5):depth<(mobile?3.5:6.25))
      if(this.seated&&p.group===0&&p.name.includes('Cut skin'))high=false
      // Broad curved fairing highlights expose facets and narrow seams at
      // oblique angles. Keep those surfaces intact from the wheel stations.
      if(p.name.includes('Flap track fairing')&&depth<32||p.group===6&&depth<10)high=true
      if(!opened&&!travelling&&p.small&&depth>6.1)continue
      if(!opened&&!travelling&&p.inside&&!visible&&full&&depth>4.5&&!this.seated&&!external&&!engines)continue
      if(driven&&depth<6.9&&(visible||depth<4))high=true
      if(p.name.includes('Door • Contoured faces'))high=true
      if(p.props?.shaft&&(!p.props.installation||p.props.layer==='Fan'||depth<3.6))high=true
      if((this.workshop||this.motion?.airframe)&&p.props?.service&&(depth<11||m.tiny))high=true
      if((this.travel||this.departure)&&p.props?.system&&(depth<11||!full||m.tiny))high=true
      if(!high&&m.tiny)continue
      if(p.small&&!visible&&!travelling)continue
      // The exterior skin is viewed edge on over most of its length. Preserve
      // highlights at grazing angles even in the wide shot.
      if((!this.seated&&((p.group===5&&!p.inside)||p.name.includes('Cut skin')||p.name.endsWith('stabiliser')))||
         (!full && this.activeShot.scene!=='03' && A.scenes[this.activeShot.scene].items.length<160))high=true
      const level=high&&!m.same?'h':'l'
      const key=p.mesh+level
      const sign=p.xf.determinant()<0?'-':'+'
      const style=this.night?(p.lighting??=lightingGroup(p)):null
      const batchKey=key+sign+(style?.key||'')+((this.rotor||this.motion?.airframe)&&p.props?.installation?'e'+p.props.installation:'')+(travelling?'t'+id:'')+(this.assembly?'a'+p.block:'')
      if(!selections.has(batchKey))selections.set(batchKey,{key,id:p.mesh,high,level,sign,style,items:[]})
      const b=selections.get(batchKey)
      b.items.push(id)
      bounds.union(p.box)
    }
    return {selections,bounds,far,width,shortView,full,outside,focus,opened}
  }
  async refresh(){
    if(!this.enabled)return
    await Promise.all([ready,this.source.ready,this.firstFrame])
    if(!this.enabled)return
    const stamp=++this.ticket,lib=this.source
    const state=this.selection()
    const {selections,far,full,width,shortView,bounds,outside}=state
    const protect=new Set(),pending=new Map()
    const signature=[!!this.motion,this.activeShot.scene,this.seated,!!this.pickInfo?.context,this.activeShot.id,this.pickInfo?.id||'',!!this.clip,this.clip?.axis,far,outside,this.radiance.cabin.key(state,this.activeShot.scene,this.radiance.meta.volumes)]
    if(this.workshop){
      const work=this.radiance.service.work
      signature.push(work.nearest(this.live.position))
    }
    for(const b of selections.values()){
      const m=A.meshes[b.id],key=b.key
      protect.add(key)
      signature.push(key+b.sign+b.items.join(','))
      if(lib.parts.has(key))continue
      const ref=m[b.level+'f']
      if(!ref)continue
      if(!pending.has(ref[0]))pending.set(ref[0],new Map())
      pending.get(ref[0]).set(key,b)
    }
    const version=signature.join('|')
    if(this.signature===version && !this.initial){
      const cabin=this.radiance.cabin
      await cabin.set(cabin.current,this.radiance.meta.volumes)
      if(stamp!==this.ticket||!this.enabled)return
      this.radiance.aim(state)
      this.notify('ready',this.revision)
      this.request()
      return
    }
    lib.clock++
    const busy=this.initial||pending.size>4
    if(busy)this.notify('loading',0)
    const need=[...pending.entries()]
    let loaded=0,then=performance.now()
    const make=async()=>{
      while(need.length && stamp===this.ticket) {
        const [file,list]=need.shift()
        const data=await lib.load(file)
        if(stamp!==this.ticket)return
        for(const [key,b] of list) {
          lib.unpackOne(key,b.level,b.id,data)
          if(performance.now()-then>23) {
            await frame()
            then=performance.now()
            if(stamp!==this.ticket)return
          }
        }
        loaded++
        if(busy)this.notify('loading',loaded/pending.size)
      }
    }
    const [light]=await Promise.all([this.radiance.prepare(state),
      ...Array.from({length:Math.min(3,need.length)},make)])
    if(stamp!==this.ticket||!this.enabled)return
    const next=new T.Group()
    const plates=new Placards(this)
    let triangles=0
    const reflected=new M().makeScale(-1,1,1)
    for(const b of selections.values()){
      const part=lib.parts.get(b.key)
      if(!part)continue
      part.used=lib.clock
      for(const {g,d} of part.parts){
        const item=A.items[b.items[0]],shaft=item.props?.shaft
        // Rotors have their own chord-wise moving reflections. Do not
        // attach a stationary casing shadow to a blade as it turns.
        const spins=!!(this.rotor&&shaft&&shaft!=='Fixed')
        const rail=this.radiance.landing.active&&item.path[0]==='Gear retraction'?(item.props?.travel??-1)+1:null
        const mat=lib.material(d,b.high,b.style,cabinSurface(item),this.assembly?.item(b.items[0]).block,spins,rail,
            boardingSurface(item),this.radiance.exhibit.foil?.rows[item.name]?item.name:null)
        const n=b.items.length
        if(plates.static&&item.plate&&!d.alpha){
          for(const id of b.items)plates.collect(A.items[id],id,g,mat)
          triangles+=g.index.count*n/3
          continue
        }
        let obj
        if(n===1){
          obj=new T.Mesh(g,mat)
          obj.matrix.copy(A.items[b.items[0]].xf)
        }else{
          obj=new T.InstancedMesh(g,mat,n)
          if(b.sign==='-')obj.matrix.copy(reflected)
          for(let j=0;j<n;j++){
            const t=A.items[b.items[j]].xf
            obj.setMatrixAt(j,b.sign==='-'?new M().multiplyMatrices(reflected,t):t)
          }
          obj.computeBoundingSphere()
        }
        obj.matrixAutoUpdate=false;obj.matrixWorldNeedsUpdate=true
        obj.userData.ids=b.items
        obj.castShadow=d.alpha===0&&!A.items[b.items[0]].small
        obj.receiveShadow=d.alpha===0
        next.add(obj)
        triangles+=g.index.count*n/3
      }
    }
    plates.append(next)
    for(const obj of this.model.children){
      if(obj.isInstancedMesh)obj.dispose()
      if(obj.userData.placards)obj.geometry.dispose()
    }
    this.scene.remove(this.model)
    this.model=next;this.scene.add(next)
    this.motion?.bind(next.children)
    this.rotor?.bind(next.children)
    this.travel?.bind(next.children)
    this.departure?.bind(next.children)
    this.workshop?.bind(next.children)
    this.assembly?.bind(next.children)
    this.signature=version
    lib.trim(protect)
    this.radiance.assign(light,state)
    this.scene.updateMatrixWorld(true)
    // Queue all program variants at once. The parallel compilation extension
    // can keep the UI responsive instead of stalling on each first draw.
    if(this.initial&&window.LIGHT_TUNE?.parallel!==false&&this.renderer.extensions.has('KHR_parallel_shader_compile')){
      const r=this.renderer,previous=r.getRenderTarget()
      let warm
      try{
        if(this.finish)r.setRenderTarget(this.finish.target)
        warm=r.compileAsync(this.model,this.live,this.scene)
      }finally{r.setRenderTarget(previous)}
      await warm
      if(stamp!==this.ticket||!this.enabled)return
    }
    this.initial=false
    this.triangles=triangles
    this.revision++
    this.draw()
    this.notify('ready',this.revision)
  }
  request() {
    if(this.queue||!this.enabled)return
    this.finish?.cancel()
    this.queue=true
    requestAnimationFrame(()=>{
      this.queue=false
      if(!this.enabled||this.initial)return
      this.draw()
    })
  }
  draw() {
    this.rotor?.update()
    this.travel?.update()
    this.departure?.update()
    this.workshop?.update()
    this.assembly?.update()
    const cam=this.live
    this.range(cam)
    this.radiance.onDraw(cam)
    // Never use eye-specific visibility when building mirrors or shadow maps.
    if(this.hidden){
      for(const obj of this.hidden)obj.layers.enable(0)
      this.hidden.length=0
    }
    this.radiance.mirrors.draw(cam)
    if(window.LIGHT_TUNE?.decks!==false&&this.radiance.cabin.current&&cam.isPerspectiveCamera&&
        !this.clip&&!this.pickInfo&&!this.motion&&!this.departure&&!this.renderer.shadowMap.needsUpdate&&Math.abs(cam.position.y)<3.56){
      const eye=cam.position
      const enclosed=eye.z>5.25&&eye.z<10.36&&eye.x>2.55&&eye.x<56.7&&
        enclosure(this.radiance.meta.shell,eye)>.998&&window.LIGHT_TUNE?.structure!==false
      this.hidden??=[]
      for(const obj of this.model.children){
        if(!obj.layers.isEnabled(0))continue
        if(!obj.frustumCulled)continue
        if(obj.userData.ids.every(id=>{
          const p=A.items[id],g=p.group
          if(enclosed&&(g===22&&!p.name.includes('Machined window rings')||g===26||g===23||g===25||g===2&&p.inside||
              g===21||g===5&&p.inside||g===28&&!p.path.at(-1).includes('Slot diffusers')))return true
          return throughFloor(eye,p.box)
        })){
          this.hidden.push(obj)
          obj.layers.disable(0)
        }
      }
    }
    if(window.LIGHT_TUNE?.sight!==false&&!this.renderer.shadowMap.needsUpdate)
      clipSight(this,cam,this.hidden??=[])
    const calls=this.finish?this.finish.draw(this,cam,this.isRoom,this.sceneWidth):(this.renderer.render(this.scene,cam),this.renderer.info.render.calls)
    const focused=this.pickInfo&&A.items[this.pickInfo.id]
    const tag=focused?.props?.seat_id
    this.pin.hidden=true
    if(tag&&!this.seated&&this.pickInfo.context&&!this.clip){
      const anchor=from(A.eyes[tag].eye)
      anchor.x+=.22;anchor.z+=.17
      anchor.project(this.live)
      if(Math.abs(anchor.x)<.985&&Math.abs(anchor.y)<.96&&Math.abs(anchor.z)<1){
        this.pin.style.left=(anchor.x*.5+.5)*100+'%'
        this.pin.style.top=(.5-anchor.y*.5)*100+'%'
        this.pin.textContent=tag
        this.pin.hidden=false
      }
    }
    this.drawMeasures?.(cam)
    this.canvas.dataset.view=this.activeShot.id
    this.canvas.dataset.triangles=String(this.triangles)
    this.canvas.dataset.revision=String(this.revision)
    this.canvas.dataset.draws=String(calls)
  }
  pick(clientX,clientY,surface=false) {
    const rect=this.canvas.getBoundingClientRect()
    const ray=new T.Raycaster()
    ray.setFromCamera(new T.Vector2((clientX-rect.x)*2/rect.width-1,1-(clientY-rect.y)*2/rect.height),this.live)
    const hit=ray.intersectObjects(this.model.children,false).find(e=>!this.clip||this.plane.distanceToPoint(e.point)>=0)
    if(!hit)return null
    const id=pickedPart(hit)
    if(!surface)return {id,point:hit.point}
    // Resolve the same instance and ray against its full geometry. A
    // simplified shell can deviate around a window or a moving hinge.
    const xf=(hit.object.userData.placards?A.items[id].xf:hit.object.matrixWorld).clone()
    if(hit.instanceId!==undefined){
      const offset=new M()
      hit.object.getMatrixAt(hit.instanceId,offset)
      xf.multiply(offset)
    }
    return this.refine(id,xf,ray)
  }
  async refine(id,xf,ray){
    const index=A.items[id].mesh,m=A.meshes[index]
    const level=m.same?'l':'h',key=index+level
    const db=this.source,ref=m[level+'f']
    let data=db.parts.get(key)
    if(!data&&ref)data=db.unpackOne(key,level,index,await db.load(ref[0]))
    if(!data)return null
    data.used=db.clock
    const hits=[]
    this.probeMaterial??=new T.MeshBasicMaterial({side:T.DoubleSide})
    for(const {g} of data.parts){
      const obj=new T.Mesh(g,this.probeMaterial)
      obj.matrixWorld.copy(xf)
      obj.raycast(ray,hits)
    }
    const match=hits.filter(e=>!this.clip||this.plane.distanceToPoint(e.point)>=0)
        .sort((a,b)=>a.distance-b.distance)[0]
    return match?{id,point:match.point}:null
  }
  focus(p){
    const c=this.live, o=this.orbit
    const d=o.target.distanceTo(c.position)
    const direction=c.position.clone().sub(o.target).normalize()
    o.target.copy(p)
    if(c.isOrthographicCamera)c.zoom=clamp(c.zoom*2,.15,680)
    c.position.copy(p).addScaledVector(direction,d*(c.isPerspectiveCamera?.54:1))
    c.updateProjectionMatrix();o.update();this.afterMove(0)
  }
  magnify(factor){
    if(!this.orbit)return
    const c=this.live, t=this.orbit.target
    if(this.seated)c.zoom=clamp(c.zoom*factor,.67,4.2)
    else if(c.isOrthographicCamera)c.zoom=clamp(c.zoom*factor,.19,680)
    else c.position.sub(t).multiplyScalar(1/factor).add(t)
    c.updateProjectionMatrix();this.orbit.update()
    this.afterMove(85)
  }
}
