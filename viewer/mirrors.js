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
const slots=5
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
  const point=new V(),round=new T.Box3()
  // Keep the leaves of a split vanity independent. Their shared finish
  // has no object boundary, but their silvered triangles stop at each gap.
  const pieces=[]
  const vertex=j=>indices?indices.getX(j):j
  for(let i=0,end=indices?.count??position.count;i<end;i+=3){
    const material=finish.getX(vertex(i))
    if(material!==lav&&material!==crew)continue
    let a=Infinity,b=-Infinity
    const box=new T.Box3()
    for(let j=i;j<i+3;j++){
      point.fromBufferAttribute(position,vertex(j))
      if(part==='Rose vanity'&&point.y<-.18){
        round.expandByPoint(point.applyMatrix4(item.xf))
        continue
      }
      point.applyMatrix4(item.xf)
      const t=point.dot(x)
      a=Math.min(a,t);b=Math.max(b,t)
      box.expandByPoint(point)
    }
    if(!box.isEmpty())pieces.push({a,b,box})
  }
  const leaves=[]
  for(const piece of pieces.sort((a,b)=>a.a-b.a)){
    const last=leaves.at(-1)
    if(!last||piece.a>last.b+.0008)leaves.push(piece)
    else{
      last.b=Math.max(last.b,piece.b)
      last.box.union(piece.box)
    }
  }
  if(!round.isEmpty())leaves.push({box:round})
  return leaves.map(({box})=>{
    const span=box.getSize(new V()),center=box.getCenter(new V())
    center.addScaledVector(n,.5*Math.abs(span.dot(n)))
    const width=Math.abs(span.dot(x))+.002,height=span.z+.002
    return {box,center,n,x,width,height,object,flat:box===round}
  })
}

// Project from a virtual eye behind the surface through the mirror's own
// rectangle. The asymmetric frustum has its near clip just beyond the glass,
// so no material behind the mirror can leak through the reflected image.
function position(camera,eye,p){
  const {center,n,x,width,height,distance}=p
  // The bevel-weighted normals turn about 0.19 radians from the bottom
  // edge to the top. A weak convex mirror has a closer virtual eye. The
  // magnifier's flat face has no interpolated curvature.
  const offset=new V().subVectors(eye,center)
  const dx=offset.dot(x)/distance,dz=offset.z/distance
  const power=.38*(width*(1+dx*dx)+height*(1+dz*dz))/(width*width+height*height)
  const scaleEye=p.flat?1:1/(1+power*distance)
  const virtual=distance*scaleEye
  camera.position.copy(eye).addScaledVector(n,-2*distance).lerp(center,1-scaleEye)
  camera.quaternion.setFromRotationMatrix(new T.Matrix4().makeBasis(x,up,n.clone().negate()))
  camera.updateMatrixWorld(true)
  const delta=new V().subVectors(center,camera.position)
  const near=virtual+.0006,scale=near/virtual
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

// Subdivide long edges for the non-linear projection only. Recursing
// on the longest edge gives adjacent triangles identical edge samples.
// Preserve the original topology, UVs and bounds in the ordinary view.
function tessellate(source,maxEdge){
  if(source.morphAttributes.position||!source.index)return source
  const indices=source.index.array,outputs=[],middle=new Map(),edges=[]
  const count=source.attributes.position.count
  const pos=Array.from(source.attributes.position.array)
  const length=(a,b)=>{
    a*=3;b*=3
    return (pos[a]-pos[b])**2+(pos[a+1]-pos[b+1])**2+(pos[a+2]-pos[b+2])**2
  }
  function split(a,b,c,ab,bc,ca){
    if(Math.max(ab,bc,ca)<maxEdge*maxEdge){outputs.push(a,b,c);return}
    if(bc>ab&&bc>=ca)return split(b,c,a,bc,ca,ab)
    if(ca>ab)return split(c,a,b,ca,ab,bc)
    const key=Math.min(a,b)*4294967296+Math.max(a,b)
    let id=middle.get(key)
    if(id===undefined){
      id=pos.length/3
      middle.set(key,id)
      for(let j=0;j<3;j++)pos.push((pos[3*a+j]+pos[3*b+j])*.5)
      edges.push(a,b)
    }
    const cut=length(id,c)
    split(a,id,c,ab*.25,cut,ca)
    split(id,b,c,ab*.25,bc,cut)
  }
  for(let i=0;i<indices.length;i+=3){
    const a=indices[i],b=indices[i+1],c=indices[i+2]
    split(a,b,c,length(a,b),length(b,c),length(c,a))
  }
  if(!edges.length)return source
  const g=new T.BufferGeometry()
  g.setAttribute('position',new T.Float32BufferAttribute(pos,3))
  for(const [name,attribute] of Object.entries(source.attributes)){
    if(name==='position')continue
    const {itemSize:n,array,normalized}=attribute
    const data=new array.constructor(n*(count+edges.length/2))
    data.set(array)
    const byte=normalized?Math.round:x=>x
    for(let i=0,j=n*count;i<edges.length;i+=2){
      const a=n*edges[i],b=n*edges[i+1]
      for(let k=0;k<n;k++)data[j++]=byte(.5*(data[a+k]+data[b+k]))
    }
    g.setAttribute(name,new T.BufferAttribute(data,n,normalized))
  }
  g.setIndex(outputs)
  for(const group of source.groups)g.addGroup(0,outputs.length,group.materialIndex)
  g.boundingSphere=source.boundingSphere
  return g
}

// For a reflected vertex X, solve for the point on the curved silver
// where the half vector to the eye E and X is parallel to the normal.
// Each large quad has linearly interpolated normals. Fixing the fraction
// t = distance(E,S) / (distance(E,S) + distance(X,S)) gives S explicitly.
// Bisection keeps the projection stable at grazing angles and at the rim.
const projection=`
  uniform vec3 realEye,virtualOrigin;
  uniform vec4 leafOptics;
  vec2 silverPoint(vec3 viewPoint){
    vec3 E=realEye;
    vec3 X=vec3(viewPoint.xy,-viewPoint.z)+virtualOrigin;
    X.z=max(.00001,X.z);
    vec2 k=leafOptics.zw;
    vec2 a=1.+k*E.z,b=1.+k*X.z;
    float along=0.,back=1.;
    if(leafOptics.z<.00001){
      return mix(E.xy,X.xy,E.z/(E.z+X.z))*leafOptics.xy;
    }
    for(int j=0;j<7;j++){
      float t=.5*(along+back);
      vec2 s=mix(E.xy,X.xy,t)/mix(a,b,t);
      vec3 de=E-vec3(s,0.),dx=X-vec3(s,0.);
      if(dot(de,de)*(1.-t)*(1.-t)>dot(dx,dx)*t*t)along=t;
      else back=t;
    }
    float t=.5*(along+back);
    vec2 change=X.xy*a-E.xy*b;
    for(int j=0;j<2;j++){
      vec2 u=mix(a,b,t);
      vec2 s=mix(E.xy,X.xy,t)/u;
      vec3 de=E-vec3(s,0.),dx=X-vec3(s,0.);
      float l=length(de),r=length(dx);
      float correction=dot(change/(u*u),mix(de.xy/l,-dx.xy/r,t));
      t=clamp(t+mix(l,-r,t)/max(.00001,l+r+correction),along,back);
    }
    return mix(E.xy,X.xy,t)/mix(a,b,t)*leafOptics.xy;
  }
`

function install(shader,uniforms){
  Object.assign(shader.uniforms,uniforms)
  shader.vertexShader='varying float vSilver;\n'+shader.vertexShader.replace('#include <begin_vertex>',`
    #include <begin_vertex>
    vSilver=(finish==${lav}.0||finish==${crew}.0)?1.:0.;
  `)
  shader.fragmentShader=`
    varying float vSilver;
    uniform highp sampler2D mirrorField,mirrorZ;
    uniform float silverDistance[${slots}];
    uniform vec4 silverLamp[20];

    // Intersect the actual room emitters, which have no mesh. A normal
    // camera never sees them, but Cycles includes them in glossy rays.
    vec3 lampImage(vec3 p,vec3 ray,float limit){
      vec3 result=vec3(0.);
      for(int j=0;j<20;j+=4){
        vec4 power=silverLamp[j+3];
        if(power.w<.5)break;
        vec4 source=silverLamp[j];
        vec3 u=silverLamp[j+1].xyz,v=silverLamp[j+2].xyz;
        vec3 axis=normalize(cross(u,v));
        float cosA=dot(axis,ray);
        if(cosA<.00001)continue;
        float hit=dot(axis,source.xyz-p)/cosA;
        if(hit<.0001||hit>=limit)continue;
        vec3 delta=p+hit*ray-source.xyz;
        vec2 st=vec2(dot(delta,u)/dot(u,u),dot(delta,v)/dot(v,v));
        float radius=source.w>.5?length(st):max(abs(st.x),abs(st.y));
        float edge=min(.35,.0021*hit/max(.0001,min(length(u),length(v))*cosA));
        float coverage=1.-smoothstep(1.-edge,1.+edge,radius);
        float beam=max(0.,1.-silverLamp[j+1].w*sqrt(max(0.,1.-cosA*cosA))/cosA);
        result+=coverage*beam*power.rgb;
      }
      return result;
    }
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
        // The rounded perimeter gives the interpolated surface a small
        // curvature. Transfer the true reflected ray into this leaf's
        // virtual camera and use the measured depth to locate the hit.
        float distanceToGlass=silverDistance[k];
        vec3 n=normalize(vec3(vec4(geometryNormal,0.)*viewMatrix));
        vec3 ray=reflect(normalize(vSurface-cameraPosition),n);
        float forward=dot(ray,silverPlane[k].xyz);
        vec2 uv=tile.xy+st*tile.zw;
        float z=textureLod(mirrorZ,uv,0.).x;
        // Subpixel gaps beyond the room use the local reflection field.
        if(z>.999999)continue;
        float reach=distanceToGlass+.0006;
        float weight=1.-distanceToGlass*mix(1./reach,1./(reach+10.),z);
        vec2 lo=max(tile.xy,uv-halfStep),hi=min(tile.xy+tile.zw,uv+halfStep);
        vec3 image=.25*(textureLod(mirrorField,lo,0.).rgb+textureLod(mirrorField,hi,0.).rgb+
          textureLod(mirrorField,vec2(lo.x,hi.y),0.).rgb+textureLod(mirrorField,vec2(hi.x,lo.y),0.).rgb);

        float within=distanceToGlass*weight/max((1.-weight)*forward,.0001);
        if(forward>0.)image+=lampImage(vSurface,ray,within+.005);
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
    this.refined=new Map()
    this.projectors=new WeakMap()
    this.lens={realEye:{value:new V()},virtualOrigin:{value:new V()},leafOptics:{value:new T.Vector4()}}
    this.rooms=new Map()
    this.active=[]
    this.frustum=new T.Frustum()
    const rows=()=>({value:Array.from({length:slots},()=>new T.Vector4())})
    this.u={silverLamp:{value:new Float32Array(80)},mirrorField:{value:null},mirrorZ:{value:null},silverDistance:{value:new Float32Array(slots)},silverPlane:rows(),silverX:rows(),silverY:rows(),silverTile:rows()}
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
  curved(base){
    if(Array.isArray(base))return base.map(m=>this.curved(m))
    if(!this.projectors.has(base)){
      const mat=base.clone()
      mat.customProgramCacheKey=()=>base.customProgramCacheKey()+'-projection'
      mat.onBeforeCompile=(shader,r)=>{
        base.onBeforeCompile(shader,r)
        Object.assign(shader.uniforms,this.lens)
        shader.vertexShader=projection+shader.vertexShader.replace('#include <project_vertex>',`
          #include <project_vertex>
          gl_Position.xy=silverPoint(mvPosition.xyz)*gl_Position.w;
        `)
      }
      this.projectors.set(base,mat)
    }
    return this.projectors.get(base)
  }
  aim(eye,p){
    position(this.camera,eye,p)
    const {realEye,virtualOrigin,leafOptics}=this.lens
    const site=(v,point)=>v.copy(point).sub(p.center).set(v.dot(p.x),v.z,v.dot(p.n))
    site(realEye.value,eye)
    site(virtualOrigin.value,this.camera.position)
    leafOptics.value.set(2/p.width,2/p.height,p.flat?0:.192/(p.width-.009),p.flat?0:.192/(p.height-.009))
  }
  clear(){
    for(const [base,g] of this.refined)if(g!==base)g.dispose()
    this.refined.clear()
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
    const lighting=this.u.silverLamp.value
    lighting.fill(0)
    const sources=stage.radiance.current.profile.vanities?.[room]
    sources?.forEach((lamp,i)=>lighting.set(lamp,i*16))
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
    const passes=this.local.map(o=>[o,o.material,o.frustumCulled,o.geometry,o.layers.mask])
    try{
      for(const [obj,base,,g] of passes){
        if(!this.refined.has(g))this.refined.set(g,tessellate(g,this.size>512?.196:.246))
        obj.geometry=this.refined.get(g)
        obj.material=this.curved(base)
        obj.frustumCulled=false
        obj.layers.enable(0)
      }
      // Reflection draws see the ordinary material only, never the atlas
      // being written. The real room, lights and occupancy fields stay live.
      shadows.autoUpdate=shadows.needsUpdate=false
      stage.model.children=this.local
      for(let k=0;k<slots;k++){
        const p=visible[k],u=this.u
        if(!p){u.silverPlane.value[k].set(0,0,0,1);continue}
        const cap=k?size/2:size
        const dim=Math.round(cap*scale)
        const tx=k?size+((k-1)>>1)*cap:0,ty=k&&!(k&1)?cap:0
        const w=Math.min(dim,Math.ceil(dim*p.width/p.height))
        const h=Math.min(dim,Math.ceil(dim*p.height/p.width))
        this.aim(eye,p)
        this.target.viewport.set(tx,ty,w,h)
        const patch=p.patch
        const x=Math.max(0,Math.floor(w*patch.x)-4),y=Math.max(0,Math.floor(h*patch.y)-4)
        const right=Math.min(w,Math.ceil(w*patch.u)+4),top=Math.min(h,Math.ceil(h*patch.v)+4)
        this.target.scissor.set(tx+x,ty+y,right-x,top-y)
        r.setRenderTarget(this.target)
        stage.radiance.onDraw(this.camera)
        r.render(stage.scene,this.camera)
        u.silverDistance.value[k]=this.camera.near-.0006
        u.silverPlane.value[k].set(...p.n,-p.n.dot(p.center))
        u.silverX.value[k].set(p.x.x/p.width,p.x.y/p.width,0,.5-p.x.dot(p.center)/p.width)
        u.silverY.value[k].set(0,0,1/p.height,.5-p.center.z/p.height)
        u.silverTile.value[k].set((tx+.5)/this.target.width,(ty+.5)/size,(w-1)/this.target.width,(h-1)/size)
      }
    }finally{
      r.setRenderTarget(before)
      shadows.autoUpdate=auto;shadows.needsUpdate=update
      for(const [obj,base,cull,g,mask] of passes){
        obj.material=base;obj.frustumCulled=cull;obj.geometry=g;obj.layers.mask=mask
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
