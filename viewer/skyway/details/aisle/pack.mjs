import {MeshoptEncoder as encoder,MeshoptSimplifier as simplifier} from 'meshoptimizer'
import {smooth} from '../denoise.mjs'
import {sourceRuns,recordSources} from '../sources.mjs'
import {readFile,writeFile,mkdir} from 'node:fs/promises'
import {deflateSync} from 'node:zlib'
import {execFileSync} from 'node:child_process'
import {fileURLToPath} from 'node:url'
import path from 'node:path'
const here=path.dirname(fileURLToPath(import.meta.url))
const root=path.resolve(here,'../../../..'),src=path.join(root,'qa/skyway/v4-aisle'),dst=path.join(root,'build/skyway/details')
await Promise.all([encoder.ready,simplifier.ready,mkdir(dst,{recursive:true})])
const name='aisle'
const {meta,tex}=JSON.parse(await readFile(path.join(src,name+'.meta')))
const raw=await readFile(path.join(src,name+'.raw'))
const ao=await readFile(path.join(src,name+'.ao'))
const lighting=new Float16Array(ao.buffer,ao.byteOffset,ao.length/2)
if(lighting.length!==10*meta.reduce((sum,m)=>sum+m.v,0))throw Error('Mismatched contact samples for '+name)

// Both the seat backs and wall displays use the same mountain painting.
// Keep its original resolution and consolidate the smaller labels.
const tiles={
 31:[8,8,1008,504],33:[8,520,192,96],32:[208,520,192,96],18:[408,520,96,96],
 24:[8,624,256,256],21:[272,624,216,252],20:[512,526,504,89]
}
const textures=[19,31,27].map((index,i)=>({i,index,repeat:index===27}))
function atlas(m,vertices){
 if(m.texture<0)return -1
 const {index}=tex[m.texture]
 if(index===19||index===34)return 0
 if(index===27)return 2
 const [x,y,w,h]=tiles[index]
 for(let i=12;i<vertices.length;i+=14){
  vertices[i]=(x+vertices[i]*w)/1024
  vertices[i+1]=(y+vertices[i+1]*h)/896
 }
 return 1
}
function illumination(m,vertices,site){
 if(m.texture>=0&&tex[m.texture].index!==27)return
 const seat=m.props?.seat_id
 for(let j=0;j<m.v;j++){
  const k=14*j,l=10*(site+j),a=lighting,id=vertices[k+9]
  if([134,135,161,168,174,178,243,254].includes(id))continue
  // Contact on the trim, independent pools from both overhead strips,
  // soft daylight from the three nearest windows and low port sun.
  const contact=.531+.17*a[l]+.181*a[l+1]+.086*a[l+2]+.032*a[l+3]
  const window=Math.min(.271,.213*(a[l+4]+a[l+5]+a[l+6]))
  const lamp=Math.min(.152,.227*(a[l+7]+a[l+8]))
  const beam=a[l+9]
  const diffuse=seat?1.103:1.04
  for(let h=0;h<3;h++){
   const wash=diffuse+lamp*[1,.873,.71][h]+window*[.685,.84,1][h]
   const gain=contact*wash+beam*[.62,.37,.21][h]
   vertices[k+6+h]=Math.min(255,vertices[k+6+h]*gain)
  }
 }
}
function simplify(m,vertices,indices,texture){
 // The individual courses of the reveal meet at a hairline seam. The
 // geometry on either side belongs to different materials.
 if(m.n<=120||texture>=0&&texture!==2||[6,45,85,98,9726,9727,1749,3350].includes(m.id))return indices
 const attr=new Float32Array(m.v*6)
 for(let j=0;j<m.v;j++)for(let k=0;k<6;k++)attr[j*6+k]=vertices[j*14+k+3]/(k<3?1:255)
 const close=m.id===993
 const edge=/^(6[0-9][CD]|61[EFG])$/.test(m.props?.seat_id)
 const rate=close?.147:edge?.191:.101
 const amount=close?.0021:.0017,c=close?.009:.008
 const err=close?.00038:m.id===2534?.00103:edge?.00115:.0027
 return simplifier.simplifyWithAttributes(indices,vertices,14,attr,6,[amount,amount,amount,c,c,c],null,3*Math.floor(m.n*rate/3),err,['ErrorAbsolute','Prune'])[0]
}
const batches=new Map()
function queue(key,row,texture){
 if(!batches.has(key))batches.set(key,{texture,spin:'Fixed',twice:false,alpha:0,rows:[]})
 batches.get(key).rows.push(row)
}
let off=raw.byteOffset,site=0
for(const m of meta){
 const vertices=new Float32Array(raw.buffer,off,m.v*14);off+=m.v*14*4
 const input=new Uint32Array(raw.buffer,off,m.n);off+=m.n*4
 illumination(m,vertices,site)
 site+=m.v
 const texture=atlas(m,vertices)
 if(texture<0)smooth(m,vertices,input,true)
 const indices=simplify(m,vertices,input,texture)
 if(!indices.length)continue
 const key=texture>=0?texture:m.id===2534?'wall':m.id===993?'monitor':m.props?.seat_id?'seats':'cabin'
 queue(key,{m,vertices,indices},texture)
}
// The exposed fuselage backing behind the window seals and the forward
// pressure partition. A grazing ray through a 2 mm trim seam should
// reach the structure behind it instead of the flight's exterior sky.
const backing=new Float32Array(14*8)
for(let k=0;k<8;k++){
 const x=k&1?28.69:5.21,y=k&2?3.572:-3.572,z=k&4?7.809:5.058
 backing.set([x,y,z,1,0,0,72,78,87,253],k*14)
}
queue('cabin',{m:{v:8},vertices:backing,indices:[
 0,1,2,2,1,3,4,5,6,6,5,7,0,1,4,4,1,5,2,3,6,6,3,7,0,2,4,4,2,6,1,3,5,5,3,7
]},-1)
const parts=[],buffers=[],sources=[]
for(const [key,{texture,spin,twice,alpha,rows}] of batches.entries()){
 const min=[Infinity,Infinity,Infinity,Infinity,Infinity],max=min.map(x=>-x)
 const stride=texture<0?12:16
 const indices=new Uint32Array(rows.reduce((s,o)=>s+o.indices.length,0))
 let v=0,i=0
 for(const row of rows){
  const {vertices,indices:ix,m}=row
  for(const j of ix)indices[i++]=j+v
  for(let j=0;j<m.v;j++)for(let k=0;k<5;k++){
   const t=vertices[j*14+(k<3?k:k+9)]
   min[k]=Math.min(min[k],t);max[k]=Math.max(max[k],t)
  }
  row.base=v;v+=m.v
 }
 const span=max.map((x,k)=>Math.max(1e-8,x-min[k])),[remap,count]=encoder.reorderMesh(indices,true,true)
 sources.push(sourceRuns(rows,remap,count))
 const bytes=new Uint8Array(stride*count),words=new Uint16Array(bytes.buffer)
 for(const {m,base,vertices:a} of rows){
  for(let j=0;j<m.v;j++){
   const dst=remap[j+base]
   if(!(dst<count))continue
   const ix=dst*stride,o=j*14
   for(let k=0;k<(texture<0?3:5);k++)words[ix/2+(k<3?k:k+3)]=Math.round(65535*(a[o+(k<3?k:k+9)]-min[k])/span[k])
   const x=a[o+3],y=a[o+4],z=a[o+5],inv=1/(Math.abs(x)+Math.abs(y)+Math.abs(z)||1)
   bytes[ix+6]=Math.round(127.5+127.5*(z<0?(x<0?-1:1)*(1-Math.abs(y)*inv):x*inv))
   bytes[ix+7]=Math.round(127.5+127.5*(z<0?(y<0?-1:1)*(1-Math.abs(x)*inv):y*inv))
   for(let k=0;k<3;k++)bytes[ix+8+k]=Math.round(a[o+6+k])
   bytes[ix+11]=a[o+9]
  }
 }
 const verts=encoder.encodeVertexBufferLevel(bytes,count,stride,3),ix=encoder.encodeIndexBuffer(new Uint8Array(indices.buffer),indices.length,4)
 parts.push({spin,twice,texture,alpha,v:count,n:indices.length,vs:verts.length,is:ix.length,min,span,stride})
 buffers.push(verts,ix)
 console.log(name,key,texture,count,indices.length/3,verts.length+ix.length)
}
const calibration=JSON.parse(await readFile(path.join(root,'build/photometry/coatings.json')))
const noise=Buffer.from(calibration.grain,'base64')
buffers.push(noise.filter((_,k)=>k%4===3),Buffer.from(calibration.weave,'base64'))
const head=Buffer.from(JSON.stringify({parts,textures})),size=Buffer.alloc(4)
size.writeUInt32LE(head.length)
const data=deflateSync(Buffer.concat([size,head,...buffers]),{level:9})
if(!process.env.SKIP_TEXTURES)execFileSync(path.join(root,'.venv/bin/python'),['scripts/skyway_details/aisle/textures.py'],{cwd:root,input:JSON.stringify(tiles)})
await writeFile(path.join(dst,name+'.mesh'),data)
await recordSources(src,name,sources,data)
console.log(name,data.length,parts.reduce((s,p)=>s+p.n/3,0),'triangles')
