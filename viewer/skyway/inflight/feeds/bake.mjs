import {fixture,dir,root,out} from './fixture.mjs'
import {readFile,writeFile} from 'node:fs/promises'
import path from 'node:path'
import {execFileSync} from 'node:child_process'
import {MeshoptEncoder,MeshoptSimplifier} from 'meshoptimizer'
import {deflateSync} from 'node:zlib'

await fixture(`import * as T from 'three';import {airframe,packet,picture} from '../../flight/air.js';Object.assign(window,{T,airframe,packet,picture})`,async page=>{
 await page.evaluate(async()=>{
  const canvas=document.querySelector('canvas'),renderer=new T.WebGLRenderer({canvas,antialias:true,alpha:true,preserveDrawingBuffer:true})
  const base=location.origin+'/air/',signal=new AbortController().signal
  const [air,far,bank,sky]=await Promise.all([airframe(base,signal),packet(base,'far',signal),packet(base,'bank',signal),picture(base+'world.webp',signal,true)])
  air.include(far);air.include(bank)
  air.groups.rad.visible=false
  air.surface.atmosphere.value=sky
  air.shadows(renderer,3072)
  air.update({})
  const scene=new T.Scene(),camera=new T.PerspectiveCamera(82,16/9,.06,300)
  scene.add(air.root)
  const x=66.6,z=23.66
  camera.position.set(x,0,z);camera.up.set(0,0,1);camera.lookAt(x-1,0,z-Math.tan(21.5*Math.PI/180))
  camera.updateMatrixWorld()
  const w=3840,h=2160
  renderer.setSize(w,h)
  renderer.render(scene,camera)
  await save('paint.png',canvas.toDataURL('image/png').split(',')[1])
  const pv=new T.Matrix4().multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse)
  // Preserve actual surfaces throughout the range of camera vibration.
  // A separate coverage pass only decides which triangles to include.
  const mask=new T.Scene(),parts=[]
  let count=1
  air.root.traverseVisible(mesh=>{
   if(!mesh.isMesh)return
   const g=mesh.geometry.toNonIndexed()
   const mat=new T.ShaderMaterial({side:T.DoubleSide,uniforms:{offset:{value:count}},
    vertexShader:`uniform int offset; flat varying int code;
     void main(){code=offset+gl_VertexID/3;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
    fragmentShader:`flat varying int code;void main(){gl_FragColor=vec4(ivec4(code&255,(code>>8)&255,(code>>16)&255,255))/255.;}`})
   const obj=new T.Mesh(g,mat)
   obj.matrixAutoUpdate=false;obj.matrix.copy(mesh.matrixWorld);obj.matrixWorldNeedsUpdate=true
   mask.add(obj);parts.push({offset:count,mesh})
   count+=mesh.geometry.index.count/3
  })
  const hit=new Uint8Array(count),rt=new T.WebGLRenderTarget(w,h),pixels=new Uint8Array(w*h*4)
  renderer.setRenderTarget(rt)
  for(const [dy,dz] of [[0,0],[.06,-.07],[-.06,.07]]){
   camera.position.set(x,dy,z+dz)
   renderer.render(mask,camera)
   renderer.readRenderTargetPixels(rt,0,0,w,h,pixels)
   for(const a of new Uint32Array(pixels.buffer))hit[a&0xffffff]=1
  }
  const pos=[],ix=[],p=new T.Vector3()
  for(const {offset,mesh} of parts){
   const {index,attributes}=mesh.geometry
   const remap=new Map()
   for(let j=0;j<index.count;j+=3)if(hit[offset+j/3]){
    for(let i=0;i<3;i++){
     const v=index.array[j+i]
     if(!remap.has(v)){
      remap.set(v,pos.length/3)
      p.fromBufferAttribute(attributes.position,v).applyMatrix4(mesh.matrixWorld)
      pos.push(p.x,p.y,p.z)
     }
     ix.push(remap.get(v))
    }
   }
  }
  const data=new Float32Array(17+pos.length+ix.length)
  data.set(pv.elements);data[16]=pos.length;data.set(pos,17);data.set(ix,17+pos.length)
  await save('visible.f32',new Uint8Array(data.buffer).toBase64())
 })
})
await Promise.all([MeshoptEncoder.ready,MeshoptSimplifier.ready])
const bytes=await readFile(path.join(out,'visible.f32'))
const a=new Float32Array(bytes.buffer,bytes.byteOffset,bytes.byteLength/4)
const pos=a.subarray(17,17+a[16]),all=Uint32Array.from(a.subarray(17+a[16]))
const [ix]=MeshoptSimplifier.simplify(all,pos,3,Math.floor(all.length*.15/3)*3,.009,['ErrorAbsolute','Prune'])
const [keys,n]=MeshoptEncoder.reorderMesh(ix,true,true)
const v=new Uint16Array(n*3)
for(let i=0;i<keys.length;i++)if(keys[i]<n){
 for(let k=0;k<3;k++)v[3*keys[i]+k]=Math.round((pos[i*3+k]+(k===1?40:0))*[850,800,2500][k])
}
const Index=n<65536?Uint16Array:Uint32Array
const mesh=deflateSync(Buffer.concat([Buffer.from(v.buffer),Buffer.from(new Index(ix).buffer)]),{level:9})
const clouds=path.join(root,'build/v2-feeds/clouds')
if(!process.env.REUSE_CLOUDS){
 await import('node:fs/promises').then(fs=>fs.mkdir(path.dirname(clouds),{recursive:true}))
 execFileSync('clang++',['-std=c++17','-O3','-ffast-math',path.join(dir,'clouds.cpp'),'-o',clouds])
 execFileSync(clouds,['1600','1920',path.join(out,'weather.f32')])
}
execFileSync(path.join(root,'.venv/bin/python'),[path.join(dir,'maps.py')],{cwd:out})
const [paint,sky,weather]=await Promise.all(['surface','sky','weather'].map(n=>readFile(path.join(out,n+'.webp'))))
const header=new Float32Array([...a.slice(0,16),n,ix.length,mesh.length,paint.length,sky.length])
console.log('Vertices',n,'Faces',ix.length/3,'Mesh',mesh.length,'Paint',paint.length,'Sky',sky.length,'Weather',weather.length)
await writeFile(path.join(dir,'tail.bin'),Buffer.concat([Buffer.from(header.buffer),mesh,paint,sky,weather]))
