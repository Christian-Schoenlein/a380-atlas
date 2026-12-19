import * as T from 'three'
import {A} from './library.js'

const V=T.Vector3, up=new V(0,0,1)
// The manifest carries pigment and physical values but no swatch names.
// Resolve the two source swatches by their exact linear colour and finish.
function silver(rgb,roughness,metalness){
  return A.finishes.findIndex(f=>rgb.every((v,i)=>Math.abs(f[i]-v)<1e-6)&&
    Math.abs(f[4]-roughness)<1e-6&&Math.abs(f[5]-metalness)<1e-6)
}
const lav=silver([.90466118,.92158186,.93011087],.034,1)
const crew=silver([.84687322,.85499263,.85499263],.044,.99)
// First Class has the broad vanity, the round glass and the dressing
// mirror. Other rooms use at most two reflecting planes.
const slots=3
const roomOf=item=>item.props?.lavatory||
  (/^(Pilot lavatory|Pilot rooms • passage)/.test(item.name)?'pilot':
   item.path.at(-1)?.startsWith('CCRC')?'crew':null)

// These are the silvered faces of the actual vanity, wall and dressing room
// panels, not all the highly polished fittings sharing those draw calls.
function panels(item,object){
  const part=item.props?.component
  const side=part==='Side panels'||!part
  const direction=side?new V(1,0,0):new V(0,part==='Dressing room'?1:-1,0)
  const n=direction.transformDirection(item.xf)
  const x=new V().crossVectors(n,up).normalize()
  const {position,finish}=object.geometry.attributes
  const indices=object.geometry.index
  // One plane per physical depth. A joint between two flush doors does
  // not restart the reflection. Following the bevel normal across the
  // entire pane used to duplicate objects on either side of the join.
  const point=new V(),flat=new T.Box3(),round=new T.Box3()
  for(let i=0,end=indices?.count??position.count;i<end;i++){
    const vertex=indices?indices.getX(i):i
    const material=finish.getX(vertex)
    if(material!==lav&&material!==crew)continue
    point.fromBufferAttribute(position,vertex)
    const box=part==='Rose vanity'&&point.y<-.18?round:flat
    box.expandByPoint(point.applyMatrix4(item.xf))
  }
  return [flat,round].filter(box=>!box.isEmpty()).map(box=>{
    const span=box.getSize(new V()),center=box.getCenter(new V())
    center.addScaledVector(n,.5*Math.abs(span.dot(n)))
    const width=Math.abs(span.dot(x))+.002,height=span.z+.002
    return {box,center,n,x,width,height,object}
  })
}

// Project from a virtual eye behind the surface through the mirror's own
// rectangle. The asymmetric frustum has its near clip just beyond the glass,
// so no material behind the mirror can leak through the reflected image.
function position(camera,eye,p){
  const {center,n,x,width,height,distance}=p
  camera.position.copy(eye).addScaledVector(n,-2*distance)
  camera.quaternion.setFromRotationMatrix(new T.Matrix4().makeBasis(x,up,n.clone().negate()))
  camera.updateMatrixWorld(true)
  const delta=new V().subVectors(center,camera.position)
  const near=distance+.0006,scale=near/distance
  const cx=x.dot(delta),cy=delta.z
  camera.near=near
  camera.far=near+10
  camera.projectionMatrix.makePerspective((cx-width*.5)*scale,(cx+width*.5)*scale,
    (cy+height*.5)*scale,(cy-height*.5)*scale,near,camera.far)
  camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert()
}

// Clip the actual mirror rectangle against the visitor's frustum, then
// keep a little margin for the filter and the subpixel camera jitter.
// A grazing view often needs only a sliver of an otherwise large leaf.
function footprint(p,frustum){
  let poly=[[-.5,-.5],[.5,-.5],[.5,.5],[-.5,.5]]
  for(const plane of frustum.planes){
    const c=plane.distanceToPoint(p.center)+.006
    const a=plane.normal.dot(p.x)*p.width,b=plane.normal.z*p.height
    const half=.5*(Math.abs(a)+Math.abs(b))
    if(c>=half)continue
    if(c< -half)return null
    const next=[]
    let [x,y]=poly.at(-1),d=c+a*x+b*y
    for(const [u,v] of poly){
      const k=c+a*u+b*v
      if((d<0)!==(k<0)){
        const t=d/(d-k)
        next.push([x+(u-x)*t,y+(v-y)*t])
      }
      if(k>=0)next.push([u,v])
      x=u;y=v;d=k
    }
    if(!next.length)return null
    poly=next
  }
  let x=1,y=1,u=0,v=0
  for(const [a,b] of poly){
    x=Math.min(x,a+.5);u=Math.max(u,a+.5)
    y=Math.min(y,b+.5);v=Math.max(v,b+.5)
  }
  return {x,y,u,v}
}

// Match a close-up to the visible patch of glass. Anchor the sample grid
// to the mirror frame. Rounding the edges out to whole texels keeps the
// reflection still while the eye moves, even at a glancing angle.
function crop(p,wide,tall){
  const r=p.patch,pitch=Math.min(wide/p.width,tall/p.height)
  let zoom=1
  while(zoom<4&&2*zoom*pitch*p.width*(r.u-r.x)<wide-12&&
      2*zoom*pitch*p.height*(r.v-r.y)<tall-12)zoom*=2
  const w=Math.round(pitch*p.width*zoom),h=Math.round(pitch*p.height*zoom)
  const x=Math.max(0,Math.floor(w*r.x)-4),y=Math.max(0,Math.floor(h*r.y)-4)
  const pixelsX=Math.min(w,Math.ceil(w*r.u)+4)-x
  const pixelsY=Math.min(h,Math.ceil(h*r.v)+4)-y
  const center=p.center.clone()
  center.addScaledVector(p.x,((x+.5*pixelsX)/w-.5)*p.width)
  center.z+=((y+.5*pixelsY)/h-.5)*p.height
  return {center,x:p.x,n:p.n,distance:p.distance,pixelsX,pixelsY,
    width:p.width*pixelsX/w,height:p.height*pixelsY/h}
}

function install(shader,uniforms){
  Object.assign(shader.uniforms,uniforms)
  shader.vertexShader='varying float vSilver;\n'+shader.vertexShader.replace('#include <begin_vertex>',`
    #include <begin_vertex>
    vSilver=(finish==${lav}.0||finish==${crew}.0)?1.:0.;
  `)
  shader.fragmentShader=`
    varying float vSilver;
    uniform highp sampler2D mirrorField,mirrorZ;
    uniform vec4 silverPlane[${slots}],silverX[${slots}],silverY[${slots}],silverTile[${slots}];
  `+shader.fragmentShader.replace('#include <transmission_fragment>',`
    #include <transmission_fragment>
    if(vSilver>.5){
      vec4 site=vec4(vSurface,1.);
      for(int k=0;k<${slots};k++){
        if(abs(dot(site,silverPlane[k]))>.0008)continue;
        vec2 st=vec2(dot(site,silverX[k]),dot(site,silverY[k]));
        if(any(greaterThan(abs(st-.5),vec2(.5))))continue;
        vec4 tile=silverTile[k];
        // The source is silvered glass, with a narrow but nonzero lobe.
        // Four bilinear taps soften the highlight without smearing the frame.
        vec2 halfStep=.5/vec2(textureSize(mirrorField,0));
        vec2 uv=tile.xy+st*tile.zw;
        vec2 low=tile.xy+halfStep,high=tile.xy+tile.zw-halfStep;
        uv=clamp(uv,low,high);
        float z=textureLod(mirrorZ,uv,0.).x;
        // Subpixel gaps beyond the room use the local reflection field.
        if(z>.999999)continue;
        vec2 lo=max(low,uv-halfStep),hi=min(high,uv+halfStep);
        vec3 image=.25*(textureLod(mirrorField,lo,0.).rgb+textureLod(mirrorField,hi,0.).rgb+
          textureLod(mirrorField,vec2(lo.x,hi.y),0.).rgb+textureLod(mirrorField,vec2(hi.x,lo.y),0.).rgb);

        // The visible diffusers are in the reflection, with their actual
        // emission. The indirect-light bake also has hidden area sources
        // for bounced light. Drawing their outlines would add floating
        // bright shapes in front of the bench and above the taps.
        float nv=clamp(dot(geometryNormal,geometryViewDir),0.,1.);
        totalSpecular=image*F_Schlick(material.specularColor,material.specularF90,nv);
        break;
      }
    }
  `)
}

export class Mirrors{
  constructor(stage,small){
    this.stage=stage
    this.size=small?512:1024
    this.camera=new T.PerspectiveCamera()
    this.materials=new WeakMap()
    this.rooms=new Map()
    this.active=[]
    this.frustum=new T.Frustum()
    const rows=()=>({value:Array.from({length:slots},()=>new T.Vector4())})
    this.u={mirrorField:{value:null},mirrorZ:{value:null},silverPlane:rows(),silverX:rows(),silverY:rows(),silverTile:rows()}
    for(const item of A.items){
      const key=roomOf(item)
      if(!key||this.rooms.has(key))continue
      const floor=item.props?.component==='Floor pan'
      if(!floor&&key!=='pilot'&&!item.name.startsWith('CCRC • washroom'))continue
      const box=item.box.clone()
      if(floor)box.max.z=box.min.z+2.22
      if(key==='pilot')box.set(new V(4.49,-2.04,5.91),new V(5.39,-.48,7.77))
      this.rooms.set(key,box)
    }
  }
  material(base){
    if(!this.materials.has(base)){
      const mat=base.clone()
      mat.customProgramCacheKey=()=>base.customProgramCacheKey()+'-silver'
      mat.onBeforeCompile=(shader,r)=>{
        base.onBeforeCompile(shader,r)
        install(shader,this.u)
      }
      this.materials.set(base,mat)
    }
    return this.materials.get(base)
  }
  clear(){
    this.model=this.local=this.surfaces=null
  }
  find(model,room){
    this.clear()
    this.model=model
    this.room=room
    this.surfaces=[]
    this.local=[]
    for(const obj of model.children){
      const id=obj.userData.ids?.find(i=>roomOf(A.items[i])===room)
      if(id===undefined)continue
      this.local.push(obj)
      const item=A.items[id]
      if(/Vanity|vanity|Side panels|Dressing room|mirror/.test(item.name))
        this.surfaces.push(...panels(item,obj))
    }
  }
  draw(cam,settled=false){
    this.draft=false
    for(const {object,base} of this.active)object.material=base
    this.active.length=0
    const stage=this.stage,r=stage.renderer,eye=cam.position
    // Never retain an evicted aircraft group via a previous room.
    if(this.model&&this.model!==stage.model){
      this.clear()
    }
    if(!cam.isPerspectiveCamera||!stage.radiance.cabin.current||stage.clip||stage.assembly){
      if(this.target){
        this.target.dispose()
        this.target=this.u.mirrorZ.value=this.u.mirrorField.value=null
      }
      return
    }
    let room
    for(const [key,box] of this.rooms)if(box.containsPoint(eye)){room=key;break}
    if(!room){if(this.model)this.clear();return}
    if(this.model!==stage.model||room!==this.room)this.find(stage.model,room)
    this.frustum.setFromProjectionMatrix(new T.Matrix4().multiplyMatrices(cam.projectionMatrix,cam.matrixWorldInverse))
    const visible=[]
    for(const p of this.surfaces){
      p.distance=p.n.dot(eye)-p.n.dot(p.center)
      if(p.distance<.002||!p.object.visible||!this.frustum.intersectsBox(p.box))continue
      p.patch=footprint(p,this.frustum)
      if(!p.patch)continue
      p.area=p.width*p.height/p.center.distanceToSquared(eye)
      visible.push(p)
    }
    if(!visible.length)return
    visible.sort((a,b)=>b.area-a.area)
    // Only trade resolution for movement after several frames miss the
    // display interval. Finish.settle redraws the glass at native resolution.
    this.draft=!settled&&stage.finish?.tracking?.active===true
    const scale=this.draft?.48:1
    const size=this.size
    if(!this.target){
      this.target=new T.WebGLRenderTarget(size*2,size,{type:T.HalfFloatType})
      this.target.depthTexture=new T.DepthTexture(size*2,size,T.UnsignedIntType)
      this.u.mirrorZ.value=this.target.depthTexture
      this.target.scissorTest=true
      this.u.mirrorField.value=this.target.texture
    }
    const before=r.getRenderTarget(),children=stage.model.children
    const shadows=r.shadowMap,auto=shadows.autoUpdate,update=shadows.needsUpdate
    const passes=this.local.map(o=>[o,o.frustumCulled,o.layers.mask])
    try{
      for(const [obj] of passes){
        obj.frustumCulled=false
        obj.layers.enable(0)
      }
      // Reflection draws see the ordinary material only, never the atlas
      // being written. The real room, lights and occupancy fields stay live.
      shadows.autoUpdate=shadows.needsUpdate=false
      stage.model.children=this.local
      for(let k=0;k<slots;k++){
        const pane=visible[k],u=this.u
        if(!pane){u.silverPlane.value[k].set(0,0,0,1);continue}
        // The primary mirror can use three quarters of the atlas width.
        // Leave the last quarter for two smaller mirrors, stacked vertically.
        const p=crop(pane,Math.floor(size*scale*(k?.5:1.5)),Math.floor(size*scale*(k?.5:1)))
        const {pixelsX:w,pixelsY:h}=p
        const tx=k?size*1.5:0,ty=k===2?size/2:0
        position(this.camera,eye,p)
        this.target.viewport.set(tx,ty,w,h)
        this.target.scissor.set(tx,ty,w,h)
        r.setRenderTarget(this.target)
        stage.radiance.onDraw(this.camera)
        r.render(stage.scene,this.camera)
        u.silverPlane.value[k].set(...p.n,-p.n.dot(p.center))
        u.silverX.value[k].set(p.x.x/p.width,p.x.y/p.width,0,.5-p.x.dot(p.center)/p.width)
        u.silverY.value[k].set(0,0,1/p.height,.5-p.center.z/p.height)
        u.silverTile.value[k].set(tx/this.target.width,ty/size,w/this.target.width,h/size)
      }
    }finally{
      r.setRenderTarget(before)
      shadows.autoUpdate=auto;shadows.needsUpdate=update
      for(const [obj,cull,mask] of passes){
        obj.frustumCulled=cull;obj.layers.mask=mask
      }
      stage.model.children=children
      stage.radiance.onDraw(cam)
    }
    for(const {object} of visible.slice(0,slots)){
      if(this.active.some(q=>q.object===object))continue
      const base=object.material
      this.active.push({object,base})
      object.material=this.material(base)
    }
  }
}
