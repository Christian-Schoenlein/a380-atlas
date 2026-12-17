// Vertex sampling follows the flight detail extractor. The original Light
// shaders provide calibrated RGB while the lamps are traced separately.
import {servicePose} from './poses.js'
import {localCamera} from '../poses.js'
import {mirrorClip,serviceMirror} from './lighting.js'
const T=window.Three,A=window.catalogue,frame=window.airframe,r=frame.renderer
const vector=(...v)=>new T.Vector3(...v)
const bytesToString=bytes=>{
 if(bytes.toBase64)return bytes.toBase64()
 let s=''
 for(let i=0;i<bytes.length;i+=32000)s+=String.fromCharCode(...bytes.subarray(i,i+32000))
 return btoa(s)
}
async function save(key,data){await window.save(key,bytesToString(new Uint8Array(data.buffer)))}

const area=new T.Box3(vector(15.3,-3.56,7.85),vector(23.86,1.53,10.73))
const surroundings=new Set([25,26,84,87,94,97,1731,1732,1733,1734,1737,1738,1853,2360,2361,2362,2561,2563,2564,2565])

async function objects(name){
 const rows=[],lib=frame.source
 for(const o of frame.model.children){
  if(!o.userData.ids||Array.isArray(o.material)||o.material.transparent)continue
  for(const id of o.userData.ids){
   const item=A.items[id],mat=o.material
   const wc=name==='washroom',subject=wc?item.name.startsWith('WC U1R'):id>=1827&&id<=1845
   if(!subject&&(wc||!surroundings.has(id)))continue
   if(!subject&&mat.map&&id!==1731)continue
   let g=o.geometry
   const m=A.meshes[item.mesh],key=item.mesh+'h'
   if(subject&&!m.same&&m.hf){
    // GU11 is just outside the original view and uses a proxy. All of the
    // service equipment in the move must use the source's full mesh.
    const rec=lib.parts.get(key)??lib.unpackOne(key,'h',item.mesh,await lib.load(m.hf[0]))
    g=rec.parts.find(p=>(p.d.tex>=0)===!!mat.map)?.g??g
   }
   const mesh=new T.Mesh(g,mat)
   mesh.matrix.copy(item.xf);mesh.matrixAutoUpdate=false
   const ix=g.index.array,indices=[]
   if(!subject){
    const box=new T.Box3(),v=vector()
    for(let i=0;i<ix.length;i+=3){
     box.makeEmpty()
     for(let j=0;j<3;j++)box.expandByPoint(v.fromBufferAttribute(g.attributes.position,ix[i+j]).applyMatrix4(mesh.matrix))
     if(box.intersectsBox(area))indices.push(ix[i],ix[i+1],ix[i+2])
    }
    if(!indices.length)continue
   }
   rows.push({mesh,id,item,mat,g,subject,indices:subject?ix:indices})
  }
 }
 return rows
}

// Retain the union of views with generous framing and two rings of
// adjacent faces. Occluders outside it stay in the ray tracing geometry.
function select(name,rows){
 const w=1488,h=992,scene=new T.Scene(),camera=new T.PerspectiveCamera()
 const target=new T.WebGLRenderTarget(w,h)
 const material=new T.ShaderMaterial({
  vertexShader:`attribute float code;flat varying float label;varying vec3 world,point;
    void main(){label=code;point=position;world=(modelMatrix*vec4(point,1.)).xyz;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
  fragmentShader:`flat varying float label;varying vec3 world,point;
    void main(){${name==='washroom'?mirrorClip:''}
      uint a=uint(label);gl_FragColor=vec4(uvec4(a&255u,(a>>8u)&255u,(a>>16u)&255u,255u))/255.;}`,side:T.DoubleSide})
 let end=1
 for(const row of rows){
  const {mesh,g,indices:index}=row
  const src=g.attributes.position.array
  const pos=new Float32Array(index.length*3),codes=new Float32Array(index.length)
  row.start=end
  for(let j=0;j<index.length;j++){let i=index[j]*3
   pos[3*j]=src[i];pos[3*j+1]=src[i+1];pos[3*j+2]=src[i+2];codes[j]=end+(j/3|0)
  }
  end+=index.length/3
  const geo=new T.BufferGeometry()
  geo.setAttribute('position',new T.BufferAttribute(pos,3));geo.setAttribute('code',new T.BufferAttribute(codes,1))
  geo.applyMatrix4(mesh.matrix)
  const o=new T.Mesh(geo,material)
  o.frustumCulled=false;scene.add(o)
 }
 if(name==='washroom')serviceMirror(scene)
 const hits=new Uint32Array(end),data=new Uint8Array(w*h*4),u=new Uint32Array(data.buffer)
 r.setRenderTarget(target);r.setClearColor(0,0)
 for(let i=0;i<=28;i++)for(const aspect of [2.14,1.04,.61]){
  const p=servicePose(name,aspect,i/28,Math.cos(i*1.52),Math.sin(i*1.89))
  p.height*=1.24;camera.aspect=aspect
  localCamera(camera,p)
  r.render(scene,camera);r.readRenderTargetPixels(target,0,0,w,h,data)
  for(const v of u)hits[v&0xffffff]++
 }
 r.setRenderTarget(null);target.dispose();material.dispose()
 for(const o of scene.children)o.geometry.dispose()
 let total=0
 for(const row of rows){
  const src=row.indices,n=src.length/3
  const kept=new Uint8Array(n),touched=new Uint8Array(row.g.attributes.position.count)
  for(let j=0;j<n;j++)if(hits[row.start+j])kept[j]=1
  for(let pass=0;pass<2;pass++){
   for(let i=0;i<src.length;i++)if(kept[i/3|0])touched[src[i]]=1
   for(let i=0;i<src.length;i++)if(touched[src[i]])kept[i/3|0]=1
  }
  row.indices=[];row.hidden=[]
  for(let j=0;j<n;j++)(kept[j]?row.indices:row.hidden).push(src[3*j],src[3*j+1],src[3*j+2])
  total+=row.indices.length/3
 }
 console.log(name,total,'of',end-1,'triangles in swept frustum')
 return rows
}

window.extract=async name=>{
 frame.enabled=false
 await bake(name,select(name,await objects(name)))
}
function refine(name,row){
 const {g,mesh}=row,attrs=g.attributes,src=attrs.position.array
 const p=[],n=[],f=[],ao=[],uv=[],idx=[],lookup=new Int32Array(attrs.position.count).fill(-1)
 function add(i){
  if(lookup[i]>=0)return lookup[i]
  let a=lookup[i]=f.length
  for(let k=3*i;k<3*i+3;k++){p.push(src[k]);n.push(attrs.normal.array[k]/127)}
  f.push(attrs.finish.array[i]);ao.push(attrs.access.array[2*i]/255,attrs.access.array[2*i+1]/255)
  if(attrs.uv)uv.push(attrs.uv.array[2*i],attrs.uv.array[2*i+1])
  return a
 }
 const eye=vector(...servicePose(name,1.66,.48).eye).applyMatrix4(mesh.matrix.clone().invert())
 const split=new Map()
 function midpoint(a,b){
  const key=Math.min(a,b)*10000000+Math.max(a,b)
  if(split.has(key))return split.get(key)
  const i=f.length
  for(const [array,size] of [[p,3],[n,3],[ao,2],[uv,uv.length?2:0]])for(let k=0;k<size;k++)array.push(.5*(array[a*size+k]+array[b*size+k]))
  f.push(f[a]);split.set(key,i);return i
 }
 const V=(a,k)=>p[3*a+k],ds=(a,b)=>(V(a,0)-V(b,0))**2+(V(a,1)-V(b,1))**2+(V(a,2)-V(b,2))**2
 function tri(a,b,c,depth=0){
  if(depth<15&&(!row.mat.map||!row.subject)){
   const ab=ds(a,b),ac=ds(a,c),bc=ds(b,c),w=Math.max(ab,ac,bc)
   const distance=(eye.x-(V(a,0)+V(b,0)+V(c,0))/3)**2+(eye.y-(V(a,1)+V(b,1)+V(c,1))/3)**2+(eye.z-(V(a,2)+V(b,2)+V(c,2))/3)**2
   // Preserve soft shadows around the oven knobs, bathroom vanity and brewer.
   const gap=!row.subject?.046:name==='galley'?(f[a]===196?.009:row.id>=1834&&row.id!==1839?.014:.029):
      row.id===2033&&f[a]===229?.013:row.id>=2031?.017:.024
   if(w>gap*gap*(.75+distance)&&distance<15){
    if(w===ac)[a,b,c]=[c,a,b];else if(w===bc)[a,b,c]=[b,c,a]
    const m=midpoint(a,b)
    tri(a,m,c,depth+1);tri(m,b,c,depth+1);return
   }
  }
  idx.push(a,b,c)
 }
 const prev=row.indices
 for(let j=0;j<prev.length;j+=3)tri(add(prev[j]),add(prev[j+1]),add(prev[j+2]))
 row.draw=idx.length
 for(const i of row.hidden)idx.push(add(i))
 const geo=new T.BufferGeometry()
 for(const [key,arr,size] of [['position',p,3],['normal',n,3],['finish',f,1],['access',ao,2],['uv',uv,2]]){
  if(arr.length)geo.setAttribute(key,new T.Float32BufferAttribute(arr,size))
 }
 row.output=geo;row.indices=idx
 return f.length
}
async function bake(name,rows){
 const scene=frame.scene,camera=frame.live
 frame.model.visible=false
 scene.traverse(o=>{if(o.isMesh&&o.visible)o.visible=false})
 const width=2048
 let count=0
 for(const row of rows){row.offset=count;count+=refine(name,row)}
 const height=Math.ceil(count/width)
 console.log('vertices',count,'exposure',frame.finish.u.exposure.value)
 const target=new T.WebGLRenderTarget(width,height,{depthBuffer:false})
 for(const row of rows){
  const {mesh,mat,output:g}=row
  const pix=new Float32Array(g.attributes.position.count*2)
  for(let j=0;j<pix.length/2;j++){
   const k=row.offset+j;pix[j*2]=((k%width)+.5)*2/width-1;pix[j*2+1]=((k/width|0)+.5)*2/height-1
  }
  g.setAttribute('pixel',new T.BufferAttribute(pix,2))
  const b=mat.clone()
  b.depthTest=false;b.depthWrite=false;b.alphaTest=0;b.map=null
  b.customProgramCacheKey=()=>mat.customProgramCacheKey()+'-bake'
  b.onBeforeCompile=shader=>{
   mat.onBeforeCompile(shader)
   shader.uniforms.bakeCurve=frame.finish.u.agx
   shader.uniforms.bakeExposure=frame.finish.u.exposure
   shader.vertexShader='attribute vec2 pixel;\n'+shader.vertexShader.replace(/}\s*$/,'gl_Position=vec4(pixel,0.,1.);gl_PointSize=1.;}')
   shader.fragmentShader='uniform highp sampler3D bakeCurve;uniform float bakeExposure;\n'+shader.fragmentShader
    .replace('#include <normal_fragment_begin>',T.ShaderChunk.normal_fragment_begin.replace('gl_FrontFacing','(dot(vNormal,vViewPosition)>=0.)'))
    .replace(/float resolved=1.-smoothstep\([^;]+;/,'float resolved=0.;')
    .replace(/}\s*$/,`vec3 encoded=clamp(log2(1.+256.*max(vec3(0.),outgoingLight*bakeExposure))/12.,0.,1.);
    gl_FragColor=vec4(texture(bakeCurve,(.5+63.*encoded)/64.).rgb,1.);}`)
  }
  const pts=new T.Points(g,b)
  pts.matrixAutoUpdate=false;pts.matrix.copy(mesh.matrix);pts.matrixWorldNeedsUpdate=true;pts.frustumCulled=false;pts.receiveShadow=true
  scene.add(pts)
 }
 scene.background=null
 r.setRenderTarget(target);r.setClearColor(0,0);r.clear()
 r.render(scene,camera)
 const values=new Uint8Array(width*height*4)
 r.readRenderTargetPixels(target,0,0,width,height,values)
 r.setRenderTarget(null)
 console.log('coverage',values.filter((v,i)=>i%4===3&&v>0).length,'sample',JSON.stringify([...values.slice(0,20)]))
 let num=0
 const meta=[]
 for(const row of rows){
  const {mesh,mat,output:g,indices}=row
  g.applyMatrix4(mesh.matrix)
  const a=g.attributes,v=a.position.count
  const bin=new Float32Array(v*14)
  const norm=new T.Vector3()
  for(let j=0;j<v;j++){
   const k=(j+row.offset)*4,i=j*14
   bin.set(a.position.array.subarray(j*3,j*3+3),i)
   norm.fromBufferAttribute(a.normal,j).normalize().toArray(bin,i+3)
   bin.set(values.subarray(k,k+3),i+6)
   const finish=a.finish.array[j]
   bin[i+9]=finish;bin[i+10]=a.access.getX(j);bin[i+11]=a.access.getY(j)
   if(a.uv){bin[i+12]=a.uv.getX(j);bin[i+13]=a.uv.getY(j)}
  }
  row.bin=bin
  meta.push({id:row.id,name:row.item.name,v,n:indices.length,draw:row.draw,texture:mat.map&&row.subject?0:-1,alpha:mat.alphaTest})
  num+=bin.length+indices.length
 }
 const data=new Float32Array(num),ix=new Uint32Array(data.buffer)
 let off=0
 for(const {bin,indices} of rows){
  data.set(bin,off);off+=bin.length
  ix.set(indices,off);off+=indices.length
 }
 await save(name+'.raw',data)
 const tex=[{i:0,index:-8,repeat:false}]
 await window.dump(name+'.meta',JSON.stringify({meta,tex,finishes:A.finishes}))
 console.log(name,meta.length,meta.reduce((s,o)=>s+o.n/3,0),'triangles')
}
