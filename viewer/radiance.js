import {unpackAsync} from './transfer.js'
// Lighting rigs are read back from Blender after evaluating the dependency
// graph of each scene. Geometry, HDR radiance, direct lighting and the
// display transform stay separate throughout an interactive camera move.
import * as T from 'three'
import {WindowLight} from './windows.js'
import {cameraMeter} from './meter.js'
import {RectAreaLightUniformsLib} from 'three/addons/lights/RectAreaLightUniformsLib.js'
import {block,A} from './library.js'
import {unbase64} from './decode.js'
import {apron} from './apron.js'
import {plinth} from './plinth.js'
import {ExteriorBounce} from './exterior-bounce.js'
import {CabinLight} from './cabin-light.js'
import {Mirrors} from './mirrors.js'
import {ExhibitLight} from './exhibit-light.js'
import {ServiceLight} from './service-light.js'
import {TravelLight} from './travel-light.js'
import {Underbody} from './underbody.js'
import {OuterLight} from './hull-gloss.js'

const V=T.Vector3, vec=v=>new V().fromArray(v), clamp=T.MathUtils.clamp
const read=async key=>unpackAsync(unbase64(await block(key)))
const size=64
const settings=window.LIGHT_TUNE||{}
const lookup=async key=>{
  const rgb=await read('response-'+key)
  if(rgb.length!==size**3*3)throw new Error('Film response length')
  const rgba=new Uint8Array(size**3*4)
  for(let i=0,j=0;i<rgb.length;){
    rgba[j++]=rgb[i++];rgba[j++]=rgb[i++];rgba[j++]=rgb[i++];rgba[j++]=255
  }
  const tex=new T.Data3DTexture(rgba,size,size,size)
  tex.magFilter=tex.minFilter=T.LinearFilter
  tex.needsUpdate=true
  return tex
}

// Use real sky intensities even above display white. A separate, compact
// distant light probe is filtered once into the GGX reflection pyramid.
async function probe(generator,source,under){
  const n=1024*512,raw=await read('sky-'+source+'-hdr')
  if(raw.length!==6*n)throw new Error('Sky illumination length')
  const image=new Uint16Array(n*4)
  const ground=under?.map(v=>T.DataUtils.toHalfFloat(v))
  for(let i=0,j=0;i<n;i++,j+=4){
    if(ground&&i>=n/2){
      image[j]=ground[0];image[j+1]=ground[1];image[j+2]=ground[2]
    }else{
      image[j]=raw[i]|(raw[n+i]<<8)
      image[j+1]=raw[n*2+i]|(raw[n*3+i]<<8)
      image[j+2]=raw[n*4+i]|(raw[n*5+i]<<8)
    }
    image[j+3]=0x3c00
  }
  const env=new T.DataTexture(image,1024,512,T.RGBAFormat,T.HalfFloatType)
  env.flipY=true
  env.colorSpace=T.LinearSRGBColorSpace
  env.magFilter=env.minFilter=T.LinearFilter
  env.needsUpdate=true
  const bundle=generator.fromEquirectangular(env)
  env.dispose()
  return bundle
}

async function panorama(key,small){
  const img=new Image()
  img.src='data:image/jpeg;base64,'+await block('sky-'+key+(small?'-small':'-sky'))
  await img.decode()
  const t=new T.Texture(img)
  t.flipY=false
  t.wrapS=T.RepeatWrapping
  t.minFilter=T.LinearMipmapLinearFilter
  t.magFilter=T.LinearFilter
  t.colorSpace=T.NoColorSpace
  t.needsUpdate=true
  return t
}

function infinity(){
  const m=new T.ShaderMaterial({
    uniforms:{
      source:{value:null},encode:{value:new T.Vector2()},amount:{value:0},
      back:{value:new T.Color()},angle:{value:0},inverseProjection:{value:new T.Matrix4()},
      frame:{value:new T.Matrix3()},parallel:{value:false}
    },
    depthWrite:false,depthTest:false,
    vertexShader:`
      varying vec2 corner;
      void main(){
        gl_Position=vec4(position.xy,1.,1.);
        corner=position.xy;
      }`,
    fragmentShader:`
      uniform sampler2D source;
      uniform mat4 inverseProjection;
      uniform mat3 frame;
      uniform float angle,amount;
      uniform vec2 encode;
      uniform vec3 back;
      uniform bool parallel;
      varying vec2 corner;
      void main(){
        vec3 radiance=back;
        if(amount>0.){
          vec3 ray=(inverseProjection*vec4(corner,0.,1.)).xyz;
          vec3 d=normalize(frame*(parallel?vec3(0.,0.,-1.):ray));
          vec2 uv=vec2(.5-(atan(d.y,d.x)+angle)*.15915494309,
                       acos(clamp(d.z,-1.,1.))*.31830988618);
          // Keep the 0/360-degree boundary sharp across the longitude seam.
          vec2 dx=dFdx(uv),dy=dFdy(uv);
          dx.x-=floor(dx.x+.5);dy.x-=floor(dy.x+.5);
          vec3 encoded=textureGrad(source,uv,dx,dy).rgb;
          radiance=(exp2(encode.y*encoded)-1.)*(amount/encode.x);
        }
        gl_FragColor=vec4(radiance,1.);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`
  })
  const mesh=new T.Mesh(new T.PlaneGeometry(2,2),m)
  mesh.frustumCulled=false
  mesh.renderOrder=-80
  mesh.visible=false
  return mesh
}

function areaSet(profile,state){
  const group=new T.Group()
  const extras=profile.work.map(a=>[a,vec(a.p).distanceToSquared(state.focus)])
                  .sort((a,b)=>a[1]-b[1]).slice(0,4).map(p=>p[0])
  for(const a of [...profile.areas,...extras]){
    const rect=new T.RectAreaLight(new T.Color().fromArray(a.rgb),1,a.w,a.h)
    rect.power=a.power*(settings.area??1)
    rect.quaternion.setFromRotationMatrix(new T.Matrix4().makeBasis(vec(a.x),vec(a.y),vec(a.z)))
    rect.position.fromArray(a.p)
    group.add(rect)
  }
  for(const l of profile.flood){
    const spot=new T.SpotLight(new T.Color().fromArray(l.rgb),l.power/(4*Math.PI),0,l.cone*.5,
       1-Math.sqrt(1-l.edge))
    spot.position.fromArray(l.p)
    spot.target.position.copy(spot.position).sub(vec(l.z))
    group.add(spot,spot.target)
  }
  return group
}

const levels={afternoon:1.74,cruise:1.68,twilight:1.97,night:2.77}
const exterior={afternoon:.15,cruise:-.055,twilight:.37,night:1.52}
const deckColour={airfield:[.351,.35,.343],carbon:[.15,.20,.27],mist:[.66,.745,.83]}
const galleryColour=[.043,.075,.122]
const center=new V(34,0,6)

function exposure(stage,p){
  if(stage.seated){
    if(stage.pickInfo?.lying){
      const id=A.items[stage.pickInfo.id].props.seat_id
      const rig=stage.radiance.meta.stages[stage.night?'47':'46']
      const ev=rig.pillows?.[id]??(stage.night?2.84:1.65)
      // Use the exposure of the actual day or night pillow camera.
      // Cruise and twilight inherit the matching seated sky adjustment.
      return stage.night?ev:ev+levels[p.sky]-levels.afternoon
    }
    return levels[p.sky]
  }
  if(stage.pickInfo&&!stage.pickInfo.context||stage.clip)return .15
  return stage.activeShot.ev??stage.activeShot.exposure??exterior[p.sky]
}

export class Radiance {
  constructor(stage,small) {
    this.stage=stage;this.small=small
    this.worlds=new Map();this.skies=new Map();this.film=new Map()
    this.bounce=new ExteriorBounce()
    this.outer=new OuterLight()
    this.cabin=new CabinLight(stage,small)
    this.windows=new WindowLight(stage)
    this.mirrors=new Mirrors(stage,small)
    this.exhibit=new ExhibitLight(stage)
    this.service=new ServiceLight(stage)
    this.underbody=new Underbody(stage)
    this.landing=new TravelLight(stage)
    this.engine=new T.PMREMGenerator(stage.renderer)
    this.sky=infinity()
    RectAreaLightUniformsLib.init()
    const sun=stage.sun=new T.DirectionalLight(0xffffff,1)
    const shadow=sun.shadow
    shadow.bias=-.00005;shadow.normalBias=.018
    shadow.mapSize.setScalar(Math.min(stage.renderer.capabilities.maxTextureSize,small?2048:4096))
    this.floor=stage.floor=apron(stage)
    this.plinth=plinth(stage)
    this.plinth.visible=this.floor.visible=false
    stage.scene.add(this.sky,sun,sun.target,this.floor,this.plinth)
    this.u={transferLamp:{value:false},closed:{value:1},occlusion:{value:settings.ao??1}}
    this.ready=read('radiance').then(raw=>{
      const meta=this.meta=JSON.parse(new TextDecoder().decode(raw))
      this.access=new Set(meta.ambient)
      return meta
    })
  }
  async prepare(state){
    const stage=this.stage,{scene}=stage.activeShot,focus=stage.pickInfo
    const id=stage.motion?stage.motion.airframe?'49':'28':focus&&!stage.seated&&!focus.context?'04':stage.clip?'41':scene
    const profile=this.meta.stages[id]
    const {sky,kind,background}=profile
    const floor=kind==='airfield'?'airfield':kind==='backdrop'?id==='02'?'carbon':'mist':''
    const backdrop=sky+':'+floor
    if(!this.worlds.has(backdrop)){
      this.worlds.set(backdrop,probe(this.engine,sky,deckColour[floor]))
    }
    const showSky=!background&&stage.renderer.capabilities.maxTextureSize>=2048
    if(showSky&&!this.skies.has(sky)){
      const downsize=this.small||stage.renderer.capabilities.maxTextureSize<this.meta.sky[sky].size[0]
      this.skies.set(sky,panorama(sky,downsize))
    }
    const film=profile.high?'high':'agx'
    if(!this.film.has(film))this.film.set(film,lookup(film))
    const transfer=(state.outside||id==='19'||id==='48'||id==='22'||id==='42')&&!stage.seated&&!stage.pickInfo&&!stage.clip&&settings.bounce!==false
    const [light,image,curve,ground]=await Promise.all([
      this.worlds.get(backdrop),showSky&&this.skies.get(sky),this.film.get(film),
      floor==='airfield'&&this.floor.userData.load(id,this.meta.aprons,this.meta.pavement),
      kind==='backdrop'&&this.plinth.userData.onView(stage,id),
      this.bounce.set(transfer?({'28':'01','49':'01','42':'01','43':'24','50':'24','46':'01','47':'27','48':'01'}[id]||id):null),
      this.outer.set(settings.returns===false||stage.motion||!this.meta.gloss?.[this.bounce.key]?null:this.bounce.key,this.meta.panels),
      this.exhibit.set(stage.clip||stage.pickInfo||stage.motion?null:id,this.meta.studies),
      this.service.set(stage.clip||stage.pickInfo?null:stage.motion?.airframe?'48':id),
      this.service.work.set(stage.pickInfo||stage.clip?null:id),
      this.windows.set(state,scene),
      this.landing.set(stage.clip||stage.pickInfo||stage.motion?null:id,this.meta),
      this.underbody.set(stage.clip||stage.pickInfo||stage.motion?null:id),
      this.cabin.set(this.cabin.key(state,id,this.meta.volumes),this.meta.volumes)
    ])
    return {light,image,curve,profile,id,backdrop,ground}
  }
  assign(data,state){
    const {profile:p,light,image,curve,id,backdrop}=data
    const stage=this.stage,{scene,sun,live:cam,renderer}=stage
    this.current=data
    this.u.transferLamp.value=id==='19'||id==='49'
    const air=p.kind==='airfield'
    if(air)data.ground(p.sun.angle)
    this.floor.visible=air&&cam.position.z>.002
    this.plinth.visible=p.kind==='backdrop'&&cam.position.z>-.003
    const u=this.sky.material.uniforms
    this.sky.visible=true
    u.source.value=image||null
    u.encode.value.fromArray(this.meta.sky[p.sky].code)
    u.angle.value=p.rotation
    u.amount.value=image?p.energy:0
    u.back.value.fromArray(p.background||galleryColour)
    scene.environment=light.texture
    scene.environmentRotation.set(Math.PI/2,0,-p.rotation,'XYZ')
    scene.environmentIntensity=p.energy*(settings.env??1)
    if(this.lights)scene.remove(this.lights)
    this.lights=areaSet(p,state)
    scene.add(this.lights)
    sun.color.fromArray(p.sun?.rgb||[1,1,1])
    sun.intensity=(p.sun?.power||0)*(settings.sun??1)
    const ev=exposure(stage,p)+(settings.ev??0)
    this.meter=p.kind==='sky'||p.kind==='airfield'?cameraMeter(stage,state,this.meta.shell,ev,
      levels[p.sky]+(settings.ev??0),exterior[p.sky]+(settings.ev??0)):null
    this.ev=ev
    renderer.toneMappingExposure=2**ev
    if(stage.finish)stage.finish.display(curve,ev)
    this.state=state
    this.aim(state,true)
    stage.canvas.dataset.lighting=p.kind+'-'+id+(this.cabin.current?'-c'+this.cabin.current:'')
    // Release old full-resolution cloud maps. The light probes are tiny
    // compared with the visible sky and several rigs use the same one.
    for(const [key,asset] of this.skies)if(key!==p.sky&&this.skies.size>1){
      this.skies.delete(key)
      asset.then(t=>t.dispose())
    }
    for(const [key,asset] of this.worlds)if(key!==backdrop&&this.worlds.size>(this.small?2:4)){
      this.worlds.delete(key)
      asset.then(t=>t.dispose())
    }
  }
  aim(state,reset=false){
    const {profile:p,id}=this.current
    const stage=this.stage,{sun,renderer}=stage
    const {full,outside,width,focus,opened}=state
    const room=full&&!outside||!!stage.pickInfo||!outside&&width<8
    stage.isRoom=room;stage.sceneWidth=width
    const wide=full&&outside&&width>23&&!opened
    const target=wide?center:focus
    const extent=wide?48:clamp(width*.86,.8,stage.assembly?120:58)
    const has=!!p.sun&&!stage.seated
    const cast=has&&(!full||outside||opened||width>11)
    const shadow=sun.shadow,previous=shadow.camera.top
    const changed=reset||cast!==sun.castShadow||Math.abs(extent-previous)>.2*extent||
          sun.target.position.distanceTo(target)>.15*extent
    if(changed){
      sun.castShadow=cast
      sun.target.position.copy(target)
      sun.position.copy(target).addScaledVector(vec(p.sun?.z||[0,0,1]),160)
      Object.assign(shadow.camera,{top:extent,right:extent,bottom:-extent,left:-extent,near:1,far:325})
      shadow.camera.updateProjectionMatrix()
      shadow.normalBias=clamp(extent*2.15/shadow.mapSize.x,.0008,.029)
      shadow.bias=-Math.max(.000001,extent*.00000072)
      renderer.shadowMap.needsUpdate=cast
      // In an articulated scene only the area inside the shadow camera
      // follows the live joints. Keep the rest of the 96 m parked silhouette.
      const moving=stage.workshop||stage.motion
      const live=cast&&moving&&settings.liveGround!==false
      this.floor.userData.shadowBlend(1,live?extent*.965:0)
    }
    this.closed=id==='41'||opened?.36:full||id==='03'||id==='48'?1:.64
    this.state=state
  }
  onDraw(cam){
    if(!this.current)return
    this.landing.update()
    this.service.work.focus(cam.position)
    this.floor.visible=this.current.profile.kind==='airfield'&&cam.position.z>.002
    this.plinth.visible=this.current.profile.kind==='backdrop'&&cam.position.z>-.003
    const u=this.sky.material.uniforms
    cam.updateMatrixWorld(true)
    u.frame.value.setFromMatrix4(cam.matrixWorld)
    u.inverseProjection.value.copy(cam.projectionMatrixInverse)
    u.parallel.value=cam.isOrthographicCamera
    const s=this.stage
    if(this.meter){
      const ev=this.meter(cam.position)
      if(Math.abs(this.ev-ev)>1.e-6){
        this.ev=ev
        s.renderer.toneMappingExposure=2**ev
        if(s.finish)s.finish.u.exposure.value=2**ev
      }
    }
    this.cabin.surface.focus(cam.position)
    this.cabin.move(s.motion)
    this.u.closed.value=s.assembly?1.-.94*s.assembly.p:s.pickInfo&&!s.seated&&!s.pickInfo.context?0:
         s.workshop||s.motion?.airframe?.72:this.closed
  }
}
