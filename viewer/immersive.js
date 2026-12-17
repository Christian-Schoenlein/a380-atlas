import * as T from 'three'
import {firstFrame} from './first-frame.js'
import {block,shots} from './library.js'
const clamp=T.MathUtils.clamp
const TAU=Math.PI*2

// One drag/pinch implementation for the photographic and spherical views.
// An image at fit scale can be swiped. A zoomed one pans, without wraparound.
class Gestures {
  constructor(node){
    this.node=node
    this.active=false
    const points=new Map()
    const delta=()=>{
      const [a,b]=[...points.values()]
      return a&&b?Math.hypot(a.x-b.x,a.y-b.y):0
    }
    let start=null,lastTap=0
    node.addEventListener('pointerdown',e=>{
      if(!this.active||e.button!==0)return
      node.setPointerCapture(e.pointerId)
      points.set(e.pointerId,{x:e.clientX,y:e.clientY})
      start=points.size===1?[e.clientX,e.clientY,performance.now()]:null
    })
    node.addEventListener('pointermove',e=>{
      const q=points.get(e.pointerId)
      if(!q||!this.active)return
      const dx=e.clientX-q.x,dy=e.clientY-q.y
      const old=delta()
      q.x=e.clientX;q.y=e.clientY
      if(points.size>1){
        const d=delta()
        if(d>0&&old>0)this.magnify(d/old)
      }else this.pan(dx,dy)
    })
    node.addEventListener('pointerup',e=>{
      if(!points.has(e.pointerId))return
      points.delete(e.pointerId)
      if(!this.active||!start)return
      const dx=e.clientX-start[0],dy=e.clientY-start[1],t=performance.now()
      if(Math.abs(dx)>64&&Math.abs(dx)>Math.abs(dy)*1.6&&t-start[2]<850)this.swipe?.(dx)
      if(Math.hypot(dx,dy)<6&&t-start[2]<380){
        if(t-lastTap<300){this.double(e.clientX,e.clientY);lastTap=0}
        else lastTap=t
      }
      start=null
    })
    for(const ev of ['pointercancel','lostpointercapture'])node.addEventListener(ev,e=>points.delete(e.pointerId))
    node.addEventListener('wheel',e=>{
      if(!this.active)return
      e.preventDefault()
      this.magnify(Math.exp(-clamp(e.deltaY,-150,150)*(e.ctrlKey?.009:.0022)),e.clientX,e.clientY)
    },{passive:false})
  }
}

export class Panorama extends Gestures{
  constructor(node){
    super(node)
    this.token=0
    this.scene=new T.Scene()
    this.cam=new T.OrthographicCamera(-1,1,1,-1,0,1)
    this.r=new T.WebGLRenderer({canvas:node,antialias:false,preserveDrawingBuffer:true})
    this.firstFrame=firstFrame(this.r.getContext())
    this.u={angle:{value:new T.Vector2()},factor:{value:new T.Vector2()},map:{value:null}}
    this.material=new T.ShaderMaterial({
      uniforms:this.u,depthTest:false,depthWrite:false,
      vertexShader:`
       varying vec2 uv0;
       void main(){ uv0=uv*2.-1.;gl_Position=vec4(position.xy,0.,1.); }`,
      fragmentShader:`
        uniform sampler2D map;
        uniform vec2 angle;
        uniform vec2 factor;
        varying vec2 uv0;
        void main(){
          vec3 ray=normalize(vec3(uv0*factor,1.));
          float s=sin(angle.y);float c=cos(angle.y);
          ray.yz=mat2(c,-s,s,c)*ray.yz;
          vec2 pos=vec2(atan(ray.x,ray.z)+angle.x,asin(ray.y))/vec2(6.28318530718,3.14159265359)+.5;
          gl_FragColor=texture2D(map,pos);
        }`
    })
    const plane=new T.Mesh(new T.PlaneGeometry(2,2),this.material)
    plane.frustumCulled=false;this.scene.add(plane)
  }
  async show(id){
    const t=++this.token
    this.homePitch=clamp(Math.asin(-shots[id].world[10]),-.52,.4)
    this.reset()
    const [jpg]=await Promise.all([block('pano-'+id),this.firstFrame])
    const image=new Image()
    image.src='data:image/jpeg;base64,'+jpg
    await image.decode()
    if(t!==this.token)return false
    this.active=true
    this.node.hidden=false
    this.u.map.value?.dispose()
    const texture=new T.Texture(image)
    texture.wrapS=T.RepeatWrapping
    texture.colorSpace=T.NoColorSpace
    texture.needsUpdate=true
    this.u.map.value=texture
    this.resize()
    this.node.dataset.view=id
    return true
  }
  stop(){
    ++this.token
    this.active=false;this.node.hidden=true
    this.u.map.value?.dispose();this.u.map.value=null
  }
  reset(){this.yaw=0;this.pitch=this.homePitch??-.085;this.fov=1.255;this.draw()}
  resize(){
    if(!this.active)return
    this.w=this.node.clientWidth;this.h=this.node.clientHeight
    this.r.setPixelRatio(Math.min(2,devicePixelRatio))
    this.r.setSize(this.w,this.h,false)
    this.draw()
  }
  draw(){
    if(!this.active||!this.u.map.value)return
    const y=Math.tan(this.fov*.5)
    this.u.factor.value.set(y*this.w/this.h,y)
    this.u.angle.value.set(this.yaw,this.pitch)
    this.r.render(this.scene,this.cam)
  }
  double(){if(this.fov<.9)this.reset();else this.magnify(1.86)}
  pan(x,y){
    this.yaw=(this.yaw-x*this.fov/this.h)%TAU
    this.pitch=clamp(this.pitch+y*this.fov/this.h,-1.56,1.56)
    this.draw()
  }
  magnify(factor){this.fov=clamp(this.fov/factor,.38,1.78);this.draw()}
}

export class Gallery extends Gestures{
  constructor(node,step){
    super(node)
    this.token=0;this.step=step
    this.shell=document.getElementById('shellImage')
    this.mask=document.getElementById('shellMask')
    this.grip=document.getElementById('splitGrip')
    this.wipe=52
    this.compare=false
    let anchor=null
    this.grip.addEventListener('pointerdown',e=>{
      if(!e.isPrimary||e.button!==0)return
      e.preventDefault()
      this.grip.setPointerCapture(e.pointerId)
      anchor={x:e.clientX,initial:this.wipe,id:e.pointerId}
    })
    this.grip.addEventListener('pointermove',e=>{
      if(anchor?.id===e.pointerId)this.slide(anchor.initial+100*(e.clientX-anchor.x)/this.visibleWidth)
    })
    this.grip.addEventListener('lostpointercapture',()=>{anchor=null})
    this.grip.addEventListener('keydown',e=>{
      const to={ArrowLeft:this.wipe-5,ArrowDown:this.wipe-5,ArrowRight:this.wipe+5,ArrowUp:this.wipe+5,Home:0,End:100}[e.key]
      if(to===undefined)return
      e.stopPropagation();e.preventDefault()
      this.slide(to)
    })
    this.grip.addEventListener('dblclick',()=>this.slide(52))
    this.grip.addEventListener('wheel',e=>{
      if(!this.active)return
      e.preventDefault()
      this.magnify(Math.exp(-clamp(e.deltaY,-150,150)*.0022),e.clientX,e.clientY)
    },{passive:false})
    this.reset()
  }
  slide(cut){this.wipe=clamp(cut,0,100);this.draw()}
  hideSplit(){this.mask.hidden=this.grip.hidden=true}
  align(w,h,scaledWidth,scaledHeight){
    const dx=Math.max(0,(w-scaledWidth)*.5),dy=Math.max(0,(h-scaledHeight)*.5)
    this.visibleWidth=w-2*dx
    const px=dx+this.visibleWidth*this.wipe*.01
    this.shell.style.transform=this.node.style.transform
    this.grip.style.top=dy+'px'
    this.grip.style.height=h-2*dy+'px'
    this.mask.style.setProperty('--wipe',px+'px')
    this.grip.style.setProperty('--wipe',clamp(px,dx+18,w-dx-18)+'px')
    this.grip.setAttribute('aria-valuenow',String(Math.round(this.wipe)))
    this.grip.setAttribute('aria-valuetext',Math.round(this.wipe)+'% cutaway')
  }
  async show(src,alt,closed,maintain=false){
    const t=++this.token
    this.hideSplit()
    if(!maintain)this.reset()
    const img=new Image()
    img.src=src
    const promises=[img.decode()]
    if(closed){
      const cover=new Image()
      cover.src=closed
      promises.push(cover.decode())
    }
    await Promise.all(promises)
    if(t!==this.token)return false
    this.node.src=src;this.node.alt=alt
    this.node.hidden=false;this.active=true
    if(closed){
      this.shell.src=closed
      this.mask.hidden=this.grip.hidden=false
    }
    this.draw()
    return true
  }
  swipe(dx){if(this.zoom===1)this.step(dx<0?1:-1)}
  stop(){this.active=false;this.node.hidden=true;this.hideSplit();this.compare=false;++this.token}
  reset(){this.x=this.y=0;this.zoom=1;this.wipe=52;this.draw()}
  draw(){
    if(!this.active)return
    const w=this.node.clientWidth,h=this.node.clientHeight
    const scale=Math.min(w/this.node.naturalWidth,h/this.node.naturalHeight)*this.zoom
    const maxX=Math.max(0,(this.node.naturalWidth*scale-w)/2)
    const maxY=Math.max(0,(this.node.naturalHeight*scale-h)/2)
    this.x=clamp(this.x,-maxX,maxX)
    this.y=clamp(this.y,-maxY,maxY)
    this.node.style.transform='translate3d('+this.x+'px,'+this.y+'px,0) scale('+this.zoom+')'
    this.node.style.cursor=this.zoom===1?'zoom-in':'grab'
    if(!this.mask.hidden)this.align(w,h,this.node.naturalWidth*scale,this.node.naturalHeight*scale)
  }
  resize(){this.draw()}
  pan(x,y){this.x+=x;this.y+=y;this.draw()}
  magnify(factor,x=innerWidth*.5,y=innerHeight*.5){
    const z=clamp(this.zoom*factor,1,9)
    const dx=x-innerWidth*.5,dy=y-innerHeight*.5
    this.x=dx-(dx-this.x)*z/this.zoom;this.y=dy-(dy-this.y)*z/this.zoom
    this.zoom=z;this.draw()
  }
  double(x,y){if(this.zoom>1.01)this.reset();else this.magnify(2.6,x,y)}
}
