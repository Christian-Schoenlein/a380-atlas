import {MeshoptEncoder as encoder,MeshoptSimplifier as simplifier} from 'meshoptimizer'
import {smooth} from '../denoise.mjs'
import {sourceRuns,recordSources} from '../sources.mjs'
import {roses} from './roses.mjs'
import {readFile,writeFile} from 'node:fs/promises'
import {deflateSync} from 'node:zlib'
import {execFileSync} from 'node:child_process'
import {fileURLToPath} from 'node:url'
import path from 'node:path'
const here=path.dirname(fileURLToPath(import.meta.url))
const root=path.resolve(here,'../../../..'),src=path.join(root,'qa/skyway/v4-service'),dst=path.join(root,'build/skyway/details')

function placards(rows,name){
 const used=new Map(),wc=name==='washroom'
 const cols=wc?4:8,tw=4096/cols,th=256
 for(const {vertices:v} of rows){
  for(let k=12;k<v.length;k+=14){
   const u=v[k]*cols,t=v[k+1]*8,key=Math.floor(u)+Math.floor(t)*cols
   if(!used.has(key))used.set(key,[])
   used.get(key).push({v,k,u:u%1,t:t%1})
  }
 }
 const w=wc?480:288,h=wc?120:144,across=wc?3:4,pack=[]
 const width=w*across,height=h*Math.ceil(used.size/across)
 for(const [key,coords] of used){
  const x=(pack.length%across)*w,y=Math.floor(pack.length/across)*h
  for(const {v,k,u,t} of coords){v[k]=(x+u*w)/width;v[k+1]=(y+t*h)/height}
  pack.push([key%cols*tw,Math.floor(key/cols)*th,tw,th,x,y,w,h])
 }
 return {width,height,pack}
}

// Keep the area behind the trim dark when the flight sky is in the scene.
function cavity(wc){
 const vertices=new Float32Array(14*8)
 for(let i=0;i<8;i++){
  const x=wc?(i&1?11.62:8.39):(i&1?24.05:15.13)
  const y=wc?(i&2?2.73:.81):(i&2?1.62:-3.7)
  vertices.set([x,y,i&4?10.84:7.715,0,0,1,16,19,23,0],14*i)
 }
 const indices=[0,1,2,2,1,3,4,5,6,6,5,7,0,1,4,4,1,5,2,3,6,6,3,7,0,2,4,4,2,6,1,3,5,5,3,7]
 return {vertices,indices,m:{v:8}}
}

await Promise.all([encoder.ready,simplifier.ready])
for(const name of process.argv.slice(2)){
 if(!['galley','washroom'].includes(name))throw Error(name)
 const wc=name==='washroom'
 const {meta,tex}=JSON.parse(await readFile(path.join(src,name+'.meta')))
 const raw=await readFile(path.join(src,name+'.raw'))
 const ao=await readFile(path.join(src,name+'.ao'))
 const lighting=new Float16Array(ao.buffer,ao.byteOffset,ao.length/2)
 if(lighting.length!==10*meta.reduce((sum,m)=>sum+m.v,0))throw Error('Mismatched contact samples for '+name)
 let off=raw.byteOffset,site=0
 const batches=new Map()
 for(const m of meta){
  const vertices=new Float32Array(raw.buffer,off,m.v*14);off+=m.v*14*4
  let indices=new Uint32Array(raw.buffer,off,m.draw??m.n);off+=m.n*4
  if(!indices.length){site+=m.v;continue}
  // Combine the calibrated surface lighting with four additional ranges
  // of visibility and the six finite sources in this compartment.
  for(let j=0;j<m.v;j++){
   const k=14*j,l=10*(site+j),a=lighting
   const id=vertices[k+9]
   if(id===188||id===220||id===231||id===198||id===197)continue
   const ao=.50+.135*a[l]+.184*a[l+1]+.128*a[l+2]+.053*a[l+3]
   const key=a[l+4]+a[l+5],fill=a[l+6]+a[l+7]
   const wash=wc?.166*key+.141*fill+.087*a[l+8]:.186*key+.175*fill+.185*a[l+8]
   const cool=wc?.093*a[l+9]:.138*a[l+9]
   for(let h=0;h<3;h++){
    const gain=(wc?[.99,1.,1.024]:[1.055,1.068,1.094])[h]
    const direct=Math.min(.29,wash)*[1.0,.863,.72][h]+Math.min(.139,cool)*[.79,.94,1.14][h]
    const value=vertices[k+6+h]
    vertices[k+6+h]=Math.min(255,value*(gain+direct)*ao)
   }
  }
  site+=m.v
  const texture=m.texture
  if(texture<0)smooth(m,vertices,indices,true)
  let petals
  if(m.id===2033&&texture<0)({indices,petals}=roses(vertices,indices))
  if(indices.length>180&&texture<0){
   const attr=new Float32Array(m.v*6)
   for(let j=0;j<m.v;j++)for(let k=0;k<6;k++)attr[j*6+k]=vertices[j*14+k+3]/(k<3?1:255)
   const focus=wc?m.id===2033:m.id>=1834&&m.id<=1845
   const amount=focus?.0022:.00135,c=focus?.068:.044
   const err=focus?.00036:.00053
   indices=simplifier.simplifyWithAttributes(indices,vertices,14,attr,6,[amount,amount,amount,c,c,c],null,3*Math.floor(indices.length*(focus?.083:.048)/3),err,['ErrorAbsolute','Prune'])[0]
  }
  if(!indices.length)continue
  if(!batches.has(texture))batches.set(texture,{texture,spin:'Fixed',twice:false,alpha:0,rows:[]})
  batches.get(texture).rows.push({m,vertices,indices})
  if(petals)batches.get(texture).rows.push({...petals,m:{...petals.m,id:m.id}})
 }
 const labels=placards(batches.get(0).rows,name)
 batches.get(-1).rows.push(cavity(wc))
 const parts=[],buffers=[],sources=[]
 for(const {texture,spin,twice,alpha,rows} of batches.values()){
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
  console.log(name,spin,twice,texture,count,indices.length/3,verts.length+ix.length)
 }
 {
  const calibration=JSON.parse(await readFile(path.join(root,'build/photometry/coatings.json')))
  const noise=Buffer.from(calibration.grain,'base64')
  buffers.push(noise.filter((_,k)=>k%4===3),Buffer.from(calibration.weave,'base64'))
 }
 const head=Buffer.from(JSON.stringify({parts,textures:tex})),size=Buffer.alloc(4)
 size.writeUInt32LE(head.length)
 const data=deflateSync(Buffer.concat([size,head,...buffers]),{level:9})
 await writeFile(path.join(dst,name+'.mesh'),data)
 await recordSources(src,name,sources,data)
 if(!process.env.SKIP_TEXTURES)execFileSync(path.join(root,'.venv/bin/python'),['scripts/skyway_details/service/textures.py',name],{cwd:root,input:JSON.stringify(labels)})
 console.log(name,data.length)
}
