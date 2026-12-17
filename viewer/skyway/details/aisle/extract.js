import {aislePose} from './poses.js'
import {localCamera} from '../poses.js'
const frame=window.airframe, r=frame.renderer, T=window.Three,A=window.catalogue
window.extractAisle=async opt=>{
 frame.enabled=false
 if(opt.survey){
  const c=frame.live
  for(const [w,h] of [[896,530],[390,844]]){
   c.aspect=w/h
   r.setSize(w,h)
   for(let j=0;j<=opt.steps;j++){
     const eye=aislePose(c.aspect,j/opt.steps)
     localCamera(c,eye)
     frame.radiance.onDraw(c)
     frame.finish.draw(frame,c,true,1.)
     await save('survey-'+w+'-'+j+'.jpg',r.domElement.toDataURL('image/jpeg',.91).split(',')[1])
   }
  }
  return
 }

 const source=await objects()
 await shadowScene(source)
 const rows=select(source,opt.steps)
 await window.dump('aisle-items.json',rows.map(o=>[o.id,o.item.name,o.indices.length/3,o.mat.map?.image?.width||null]).sort((a,b)=>b[2]-a[2]))
 await bake('aisle',rows)
}
const vector=(...v)=>new T.Vector3(...v)
const bytesToString=bytes=>{
 if(bytes.toBase64)return bytes.toBase64()
 let s=''
 for(let i=0;i<bytes.length;i+=32000)s+=String.fromCharCode(...bytes.subarray(i,i+32000))
 return btoa(s)
}
async function save(key,data){
 const bytes=new Uint8Array(data.buffer)
 for(let i=0;i<bytes.length;i+=1<<22){
  await window.save(key,bytesToString(bytes.subarray(i,i+(1<<22))),i>0)
 }
}
// Cruise view 24-19 has the right photometry but selects LODs from one
// eye point. Restore the original topology all the way from rows 61 to 69.
async function objects(){
 const lib=frame.source,rows=[]
 const ids=new Set(frame.model.children.flatMap(o=>o.userData.ids||[]))
 for(const id of ids){
  const item=A.items[id],group=item.path.at(-1),{min,max}=item.box
  if(item.plate||max.x<5.4||min.x>28.35||max.z<5.13||min.z>7.77)continue
  const glass=id===6||id===45
  if(!glass&&id!==1730&&!/^(Seats • Main|Main • (Vestibules|Cabin floor|Slot diffusers)|Bin lids • M|Ceilings • M|WC M1|GM1|Forward stair|M • Crew access|FCRC • passage|(Port|Starboard) • (Window wells|Exits))/.test(group))continue
  const mesh=A.meshes[item.mesh],high=!mesh.same&&mesh.hf&&max.x>18.6&&min.y<2.82
  const level=high?'h':'l',key=item.mesh+level
  const data=lib.parts.get(key)??lib.unpackOne(key,level,item.mesh,await lib.load(mesh[level+'f'][0]))
  for(const {g,d} of data.parts){
   if(d.alpha===2&&!glass)continue
   const mat=lib.material(glass?{...d,alpha:0}:d,true,null,true)
   rows.push({mesh:{matrix:item.xf},id,item,mat,g,glass,spin:'Fixed'})
  }
 }
 return rows
}
// The camera never sees the far side of the seat ahead, but it does cast
// a contact shadow. Keep every opaque original in the Vulkan acceleration
// structure, independent of the smaller set that goes to the browser.
async function shadowScene(source){
 const solid=source.filter(o=>!o.glass&&!o.mat.alphaTest&&!o.mat.map)
 const v=solid.reduce((s,o)=>s+o.g.attributes.position.count,0)
 const n=solid.reduce((s,o)=>s+o.g.index.count,0)
 const ints=new Uint32Array(4+solid.length*2+v*6+n+32),data=new Float32Array(ints.buffer)
 const v3=vector()
 ints.set([v,n/3,solid.length,2])
 let offset=4,base=0
 for(const {g,item} of solid){
  const pos=g.attributes.position
  ints[offset++]=pos.count;ints[offset++]=g.index.count
  for(let i=0;i<pos.count;i++){
   v3.fromBufferAttribute(pos,i).applyMatrix4(item.xf).toArray(data,offset)
   offset+=6
  }
  for(const j of g.index.array)ints[offset++]=base+j
  base+=pos.count
 }
 await save('aisle.geo',ints)
}
// A conservative union of rasterized primitive IDs over the entire camera
// move. Every surviving primitive keeps its actual geometry and material.
function select(rows,steps){
 const w=1504,h=1010,scene=new T.Scene(),camera=new T.PerspectiveCamera()
 const target=new T.WebGLRenderTarget(w,h)
 const material=new T.ShaderMaterial({
  vertexShader:`attribute float code;flat varying float label;void main(){label=code;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
  fragmentShader:`flat varying float label;void main(){uint a=uint(label);gl_FragColor=vec4(uvec4(a&255u,(a>>8u)&255u,(a>>16u)&255u,255u))/255.;}`,side:T.DoubleSide})
 let end=1
 for(const row of rows){
  const {mesh,g,mat}=row
  if(mat.alphaTest)continue
  const src=g.attributes.position.array,index=g.index.array
  const pos=new Float32Array(index.length*3),codes=new Float32Array(index.length)
  row.start=end
  for(let j=0;j<index.length;j++){let i=index[j]*3
   pos[3*j]=src[i];pos[3*j+1]=src[i+1];pos[3*j+2]=src[i+2];codes[j]=end+(j/3|0)
  }
  end+=index.length/3
  const geo=new T.BufferGeometry()
  geo.setAttribute('position',new T.BufferAttribute(pos,3));geo.setAttribute('code',new T.BufferAttribute(codes,1))
  const o=new T.Mesh(geo,material)
  o.matrixAutoUpdate=false;o.matrix.copy(mesh.matrix);o.matrixWorldNeedsUpdate=true;row.preview=o;scene.add(o)
 }
 console.log('aisle',rows.length,end,'initial')
 if(end>=16777216)throw Error('Too many faces in ID pass')
 const hits=new Uint32Array(end),data=new Uint8Array(w*h*4),u=new Uint32Array(data.buffer)
 r.setRenderTarget(target);r.setClearColor(0,0)
 for(let i=0;i<=steps;i++){
  const t=i/steps
  for(const aspect of [2.14,.46]){
   const p=aislePose(aspect,t,(i&1)?1:-1,(i&2)?-1:1)
   p.height*=1.13
   camera.aspect=aspect===.46?1.16:aspect
   localCamera(camera,p)
   r.render(scene,camera);r.readRenderTargetPixels(target,0,0,w,h,data)
   for(let j=0;j<u.length;j++)hits[u[j]&0xffffff]++
  }
 }
 r.setRenderTarget(null);target.dispose();material.dispose()
 let total=0
 for(const row of rows){
  row.preview?.geometry.dispose()
  const src=row.g.index.array,n=src.length/3
  const kept=new Uint8Array(n)
  if(!row.start)kept.fill(1)
  else{
   for(let j=0;j<n;j++)if(hits[row.start+j])kept[j]=1
   const touched=new Uint8Array(row.g.attributes.position.count)
   for(let pass=0;pass<2;pass++){
    for(let i=0;i<src.length;i++)if(kept[i/3|0])touched[src[i]]=1
    for(let i=0;i<src.length;i++)if(touched[src[i]])kept[i/3|0]=1
   }
  }
  row.indices=[]
  for(let j=0;j<n;j++)if(kept[j])row.indices.push(src[3*j],src[3*j+1],src[3*j+2])
  total+=row.indices.length/3
 }
 console.log('selected',total)
 return rows.filter(o=>o.indices.length)
}
function refine(row){
 const {g,mesh}=row,attrs=g.attributes,src=attrs.position.array,basis=mesh.matrix
 const p=[],n=[],f=[],ao=[],uv=[],idx=[],lookup=new Int32Array(attrs.position.count).fill(-1)
 function add(i){
  if(lookup[i]>=0)return lookup[i]
  let a=lookup[i]=f.length
  for(let k=3*i;k<3*i+3;k++){p.push(src[k]);n.push(attrs.normal.array[k]/127)}
  f.push(attrs.finish.array[i]);ao.push(attrs.access.array[2*i]/255,attrs.access.array[2*i+1]/255)
  if(attrs.uv)uv.push(attrs.uv.array[2*i],attrs.uv.array[2*i+1])
  return a
 }
 // Sample the continuous gradient across the bins and headrest mouldings.
 const gap=row.item.name==='69C'?.014:row.id===2534?.039:row.id===1725||row.id===1724?.135:row.item.props?.seat_id?.052:.047
 const basisInv=basis.clone().invert()
 const eyes=Array.from({length:10},(_,i)=>vector(...aislePose(1.7,.1+i*.1).eye).applyMatrix4(basisInv))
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
  if(depth<16&&!row.mat.alphaTest){
   const ab=ds(a,b),ac=ds(a,c),bc=ds(b,c),w=Math.max(ab,ac,bc)
   const x=(V(a,0)+V(b,0)+V(c,0))/3,y=(V(a,1)+V(b,1)+V(c,1))/3,z=(V(a,2)+V(b,2)+V(c,2))/3
   let d=99
   if(w>gap*gap*.62)for(const e of eyes)d=Math.min(d,(x-e.x)**2+(y-e.y)**2+(z-e.z)**2)
   // Long, narrow edging cannot carry independent shadow detail across
   // its width. Avoid splitting it as often as the broad moulded faces.
   const cross=2*(ab*ac+ac*bc+bc*ab)-ab*ab-ac*ac-bc*bc
   const slender=cross<w*w*.00025
   if(w>gap*gap*(.62+d)*(slender?10:1)&&d<11){
    if(w===ac)[a,b,c]=[c,a,b];else if(w===bc)[a,b,c]=[b,c,a]
    const m=midpoint(a,b)
    tri(a,m,c,depth+1);tri(m,b,c,depth+1);return
   }
  }
  idx.push(a,b,c)
 }
 const prev=row.indices
 for(let j=0;j<prev.length;j+=3)tri(add(prev[j]),add(prev[j+1]),add(prev[j+2]))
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
 scene.traverse(o=>{if(o.isMesh)o.visible=false})
 const width=2048
 let count=0
 for(const row of rows){row.offset=count;count+=refine(row)}
 const height=Math.ceil(count/width)
 console.log('vertices',count,'exposure',frame.finish.u.exposure.value)
 const target=new T.WebGLRenderTarget(width,height,{depthBuffer:false})
 const textures=new Map()
 for(const row of rows){
  const {mesh,mat,output:g}=row
  const pix=new Float32Array(g.attributes.position.count*2)
  for(let j=0;j<pix.length/2;j++){
   const k=row.offset+j;pix[j*2]=((k%width)+.5)*2/width-1;pix[j*2+1]=((k/width|0)+.5)*2/height-1
  }
  g.setAttribute('pixel',new T.BufferAttribute(pix,2))
  if(mat.map&&!textures.has(mat.map))textures.set(mat.map,textures.size)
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
 r.setRenderTarget(target);r.setClearColor(0,0)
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
   const finish=row.glass?254:a.finish.array[j]
   bin[i+9]=finish;bin[i+10]=a.access.getX(j);bin[i+11]=a.access.getY(j)
   if(a.uv){bin[i+12]=a.uv.getX(j);bin[i+13]=a.uv.getY(j)}
  }
  row.bin=bin
  meta.push({id:row.id,name:row.item.name,props:row.item.props,v,n:indices.length,texture:textures.get(mat.map)??-1,alpha:mat.alphaTest,spin:row.spin})
  num+=bin.length+indices.length
 }
 const data=new Float32Array(num),ix=new Uint32Array(data.buffer)
 let off=0
 for(const {bin,indices} of rows){
  data.set(bin,off);off+=bin.length
  ix.set(indices,off);off+=indices.length
 }
 await save(name+'.raw',data)
 const tex=[]
 for(const [m,i] of textures){
  const image=m.image
  await image.decode()
  const index=A.textures.findIndex((t,k)=>[...frame.source.textures].some(([name,t])=>name.split('-')[1]===String(k)&&t===m))
  tex.push({i,index,label:A.textures[index]?.name,repeat:m.wrapS===T.RepeatWrapping,width:image.width,height:image.height})
  await window.save(name+'-'+i+'.webp',image.src.split(',')[1])
 }
 await window.dump(name+'.meta',{meta,tex,finishes:A.finishes})
 console.log(JSON.stringify(tex))
}
