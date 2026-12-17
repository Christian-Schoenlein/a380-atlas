import {pose,localCamera} from './poses.js'
import {through} from '../flight/passage.js'
const T=window.Three,A=window.catalogue,frame=window.airframe,r=frame.renderer
const vector=(...v)=>new T.Vector3(...v)
const bytesToString=bytes=>{
 if(bytes.toBase64)return bytes.toBase64()
 let s=''
 for(let i=0;i<bytes.length;i+=32000)s+=String.fromCharCode(...bytes.subarray(i,i+32000))
 return btoa(s)
}
async function save(key,data){await window.save(key,bytesToString(new Uint8Array(data.buffer)))}
function objects(name){
 const rows=[]
 for(const o of frame.model.children){
  if(!o.userData.ids||Array.isArray(o.material)||o.material.transparent)continue
  for(const id of o.userData.ids){
   const item=A.items[id],mat=o.material
   // Some plates are outside the source camera and use a simplified
   // instance. The dolly passes right above those 25 mm steel balls.
   const plate=name==='cargo'&&item.name.includes('swivel ball deck')
   const g=plate?frame.source.parts.get(item.mesh+'h')?.parts[0]?.g??o.geometry:o.geometry
   const box=item.box,{min,max}=box
   if(name==='crew'&&(!item.path.at(-1).startsWith('CCRC')||max.x<19.45))continue
   if(name==='cargo'&&(!item.path.at(-1).startsWith('FWD')&&![70,71].includes(id)||max.x<8.15||min.x>14))continue
   if(name==='cockpit'&&!/FD ·|wiper|windshield/i.test(item.name))continue
   if(name==='cabin'&&(min.x>19||max.x<12||max.z<7.78||min.z>10.9||min.y>1.3||/Rolled stringers|Frame fasteners|Aperture surrounds|Lapped panel|antenna|Carved underside|Floor beams|Machined window|aerials|TITLES/.test(item.name)))continue
   const mesh=new T.Mesh(g,mat)
   mesh.matrix.copy(item.xf);mesh.matrixAutoUpdate=false;mesh.frustumCulled=false;mesh.receiveShadow=true
   rows.push({mesh,id,item,mat,g,spin:item.props?.shaft||'Fixed'})
  }
 }
 return rows
}
// A conservative union of rasterized primitive IDs over the entire camera
// move. Every surviving primitive keeps its actual geometry and material.
function select(name,rows){
 const w=1620,h=1152,scene=new T.Scene(),camera=new T.PerspectiveCamera()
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
 console.log(name,rows.length,end,'initial')
 const hits=new Uint32Array(end),data=new Uint8Array(w*h*4),u=new Uint32Array(data.buffer)
 r.setRenderTarget(target);r.setClearColor(0,0)
 for(let i=0;i<=12;i++){
  const t=i/12
  for(const aspect of (name==='cargo'||name==='crew'?[2.14,1.14,.64]:[2.14,.90])){
   const p=pose(name,aspect,t)
   p.height*=1.104;camera.aspect=aspect===.9?1.18:aspect
   localCamera(camera,p)
  if(name==='engine')for(const row of rows)if(row.preview&&row.spin!=='Fixed'){
   row.preview.matrix.makeRotationX(t*2.013).multiply(row.mesh.matrix);row.preview.matrixWorldNeedsUpdate=true
  }
  r.render(scene,camera);r.readRenderTargetPixels(target,0,0,w,h,data)
  for(const v of u)hits[v&0xffffff]++
  }
 }
 if(name==='cockpit'){
   // The port pressure liner and its three windscreens travel with the
   // outer shell. See behind them during the continuous move into the cabin.
   for(const row of rows)if([2,4,690].includes(row.id)&&row.preview)row.preview.visible=false
   for(let i=0;i<=31;i++)for(const aspect of [2.14,.91]){
     const t=20.6+3.9*i/31
     const {passage:p,spread}=through(t,aspect,0)
     const f=T.MathUtils.smoothstep(spread,.19,.9)
     p.eye[0]+=11*f;p.eye[2]-=4.8*f
     p.target[0]+=11*f;p.target[2]-=4.8*f
     p.height*=1.08;camera.aspect=aspect===.91?1.18:aspect
     localCamera(camera,p)
     r.render(scene,camera);r.readRenderTargetPixels(target,0,0,w,h,data)
     for(const v of u)hits[v&0xffffff]++
   }
 }
 r.setRenderTarget(null);target.dispose();material.dispose()
 let total=0
 for(const row of rows){
  row.preview?.geometry.dispose()
  const src=row.g.index.array,n=src.length/3
  const kept=new Uint8Array(n)
  if(!row.start||name==='engine'&&(row.spin!=='Fixed'||[10845,10846,10847,10848,10849,10850,10851,10852].includes(row.id))||
     name==='cockpit'&&[2,4,41,43,690].includes(row.id))kept.fill(1)
  else{
   for(let j=0;j<n;j++)if(hits[row.start+j])kept[j]=1
   const touched=new Uint8Array(row.g.attributes.position.count)
   for(let pass=0;pass<(name==='engine'?1:2);pass++){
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
window.extract=async key=>{
 const name={'01-59':'crew','01-61':'cargo','25-15':'cockpit','25-17':'cabin','37-01':'engine'}[key]
 frame.enabled=false
 const rows=select(name,objects(name))
 await window.dump(name+'.json',JSON.stringify(rows.map(o=>[o.id,o.item.name,o.indices.length/3,o.spin,o.mat.map?.image?.width||null]).sort((a,b)=>b[2]-a[2])))
 await bake(name,rows)
}
function refine(name,row){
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
 // The outboard LD3 door straddles the ordinary distance cutoff.
 // Refine both halves so the light gradient crosses its diagonal cleanly.
 const ld3=name==='cargo'&&(row.id===2664||row.id===2666)
 const eye=vector(...pose(name,1.66,.48).eye).applyMatrix4(mesh.matrix.clone().invert())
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
  if(name!=='engine'&&depth<15&&!row.mat.alphaTest){
   const ab=ds(a,b),ac=ds(a,c),bc=ds(b,c),w=Math.max(ab,ac,bc)
   const distance=(eye.x-(V(a,0)+V(b,0)+V(c,0))/3)**2+(eye.y-(V(a,1)+V(b,1)+V(c,1))/3)**2+(eye.z-(V(a,2)+V(b,2)+V(c,2))/3)**2
   const gap=name==='cargo'?(ld3?.015:.031):name==='crew'?(row.id===2571?.022:.032):name==='cabin'?(row.id===1551?.017:[87,1738,1737,1733,9726].includes(row.id)?.022:.048):([614,615,616,617,602,612,613].includes(row.id)?.012:[694,692,2,41,690].includes(row.id)?.026:.041)
   if(w>gap*gap*(.58+distance)&&distance<(ld3?24:12)){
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
 const orig=[]
 scene.traverse(o=>{if(o.isMesh&&o.visible){orig.push(o);o.visible=false}})
 const width=2048
 let count=0
 for(const row of rows){row.offset=count;count+=refine(name,row)}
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
   const finish=a.finish.array[j]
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
  const index=A.textures.findIndex((t,k)=>[...frame.source.textures].some(([name,t])=>name.split('-')[1]===String(k)&&t===m))
  tex.push({i,index,label:A.textures[index]?.name,repeat:m.wrapS===T.RepeatWrapping,width:image.width,height:image.height})
  await window.save(name+'-'+i+'.webp',image.src.split(',')[1])
 }
 await window.dump(name+'.meta',JSON.stringify({meta,tex,finishes:A.finishes}))
 console.log(JSON.stringify(tex))
}
