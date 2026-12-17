import * as T from 'three'
import {unzlibSync} from 'fflate'
import cloudShader from './sky.glsl'

const vertexShader=`
 uniform mat4 capture;
 uniform float time;
 varying vec3 projection,world;
 void main(){
  vec3 p=position/vec3(850.,800.,2500.)-vec3(0.,40.,0.);
  vec4 q=capture*vec4(p,1.);
  // The upper 576 source scanlines contain only sky and are omitted.
  projection=vec3(.5*(q.x+q.w),(.5*(q.w-q.y)-q.w*4./15.)*15./11.,q.w);
  float span=smoothstep(4.,39.,abs(p.y));
  float lift=.18*sin(.72*time+.033*abs(p.y))+.044*sin(2.64*time+.06*p.y);
  p.z+=span*lift;
  world=p;
  gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);
 }`
const fragmentShader=`
 uniform sampler2D paint;
 uniform float time,bank;
 varying vec3 projection,world;
 void main(){
  vec3 c=texture2D(paint,projection.xy/projection.z).rgb;
  float wing=smoothstep(3.,11.,abs(world.y));
  float sun=exp2(-.24*pow(abs(world.y+2.2+bank*5.4),2.));
  float glint=exp2(-.09*pow(abs(world.x-29.+12.*bank-.31*abs(world.y)),2.));
  c+=mix(.067*sun,.057*glint,wing)*vec3(1.,.693,.455);
  c*=1.+.045*sin(world.x*.21-time*.75)*wing;
  gl_FragColor=vec4(c,1.);
 }`

export async function makeView(signal,compact=false){
 const res=await fetch(new URL('./air/tail.bin',location.href),{signal})
 if(!res.ok)throw Error('Camera data unavailable ('+res.status+')')
 const buffer=await res.arrayBuffer()
 const header=new Float32Array(buffer,0,21),[n,size,zip,albedo,sky]=header.subarray(16)
 const capture=new T.Matrix4().fromArray(header)
 const data=unzlibSync(new Uint8Array(buffer,84,zip))
 const Index=n<65536?Uint16Array:Uint32Array
 const images=[],scene=new T.Scene()
 const dispose=()=>{
  scene.traverse(m=>{m.geometry?.dispose();m.material?.dispose()})
  for(const image of images){image.dispose();image.image.close()}
 }
 let offset=84+zip
 try{
  for(const count of [albedo,sky,buffer.byteLength-offset-albedo-sky]){
   signal.throwIfAborted()
   const blob=new Blob([new Uint8Array(buffer,offset,count)],{type:'image/webp'})
   // Keep CPU image backing and GPU mipmaps small alongside the cabin.
   const resize=compact?{resizeWidth:[1536,1536,960][images.length],resizeQuality:'high'}:{}
   const pixels=await createImageBitmap(blob,{...resize,premultiplyAlpha:'none',colorSpaceConversion:'none'})
   const map=new T.Texture(pixels)
   map.flipY=false;map.needsUpdate=true
   images.push(map)
   offset+=count
  }
  signal.throwIfAborted()
  const [paint,globe,weather]=images
  weather.wrapS=weather.wrapT=T.RepeatWrapping
  const mesh=new T.BufferGeometry()
  // The compressed arrays use native packed positions and indices.
  mesh.setAttribute('position',new T.BufferAttribute(new Uint16Array(data.buffer,0,n*3),3))
  mesh.setIndex(new T.BufferAttribute(new Index(data.buffer,n*6,size),1))
  const axes=new T.Matrix3(),belly={value:false},time={value:0},bank={value:0}
  const plane=new T.Mesh(mesh,new T.ShaderMaterial({vertexShader,fragmentShader,side:T.DoubleSide,
    uniforms:{time,bank,paint:{value:paint},capture:{value:capture}}}))
  const skyMesh=new T.Mesh(new T.PlaneGeometry(2,2),new T.ShaderMaterial({
   depthWrite:false,uniforms:{time,belly,axes:{value:axes},globe:{value:globe},weather:{value:weather}},
   vertexShader:'varying vec2 corner;void main(){corner=position.xy;gl_Position=vec4(corner,1.,1.);}',
   fragmentShader:cloudShader
  }))
  skyMesh.renderOrder=10
  skyMesh.frustumCulled=plane.frustumCulled=false
  scene.add(plane,skyMesh)
  const camera=new T.PerspectiveCamera(70,16/9,.06,300)
  const m=new T.Matrix4(),roll=new T.Matrix4()
  camera.up.set(0,0,1)
  function draw(renderer,view,t){
   time.value=t;belly.value=view==='down'
   const tail=plane.visible=view==='tail',forward=view==='forward'
   const shake=.0014*Math.sin(2.052*t)+.00069*Math.sin(7.21*t)
   bank.value=.146*Math.sin(.163*t+.63)+.036*Math.sin(.31*t)
   const pitch=(tail?21.5:forward?9.25:71)*Math.PI/180
   camera.fov=tail?71:forward?54:62
   camera.position.set(tail?66.6:0,tail?.008*Math.sin(3*t):0,tail?23.66:3.1)
   const eye=camera.position
   camera.lookAt(eye.x-1,eye.y+shake,eye.z-Math.tan(pitch+shake))
   camera.rotateZ(.43*shake)
   camera.updateProjectionMatrix();camera.updateMatrixWorld()
   // Only the inertial sky banks. The airframe remains rigidly attached
   // to the tail camera, apart from wing flex.
   m.makeRotationX(bank.value).multiply(roll.makeRotationY(.021*Math.sin(.25*t)))
   const tangent=Math.tan(camera.fov*Math.PI/360)
   axes.setFromMatrix4(m.multiply(camera.matrixWorld).multiply(roll.makeScale(tangent*16/9,tangent,1)))
   renderer.render(scene,camera)
  }
  return {draw,dispose}
 }catch(e){dispose();throw e}
}
