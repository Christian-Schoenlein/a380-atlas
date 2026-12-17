import {MeshoptEncoder as encoder,MeshoptSimplifier as simplifier} from 'meshoptimizer'
import {build} from 'esbuild'
import {casing} from './shell.mjs'
import {backing,placards} from './lower.mjs'
import {smooth} from './denoise.mjs'
import {readFile,writeFile} from 'node:fs/promises'
import {deflateSync} from 'node:zlib'
import {execFileSync} from 'node:child_process'
import {fileURLToPath} from 'node:url'
import path from 'node:path'
const here=path.dirname(fileURLToPath(import.meta.url))
const root=path.resolve(here,'../../..'),src=path.join(root,'qa/skyway/details'),dst=path.join(root,'build/skyway/details')
const license=await readFile(path.join(root,'viewer/node_modules/meshoptimizer/LICENSE.md'),'utf8')
await Promise.all([encoder.ready,simplifier.ready,!process.env.SKIP_DECODER&&build({entryPoints:[path.join(here,'decoder.js')],target:'es2022',platform:'browser',format:'iife',bundle:true,minify:true,banner:{js:'/*! meshoptimizer\n'+license+'*/'},outfile:path.join(dst,'decoder.js')})])
for(const name of process.argv.slice(2)){
 const {meta,tex,finishes}=JSON.parse(await readFile(path.join(src,name+'.meta')))
 const raw=await readFile(path.join(src,name+'.raw'))
 const engine=name==='engine',cabin=name==='cabin'
 const crew=name==='crew',lower=crew||name==='cargo'
 const ao=await readFile(path.join(src,name+'.ao'))
 const lighting=new Float16Array(ao.buffer,ao.byteOffset,ao.length/2)
 if(lighting.length!==10*meta.reduce((sum,m)=>sum+m.v,0))throw Error('Mismatched contact samples for '+name)
 let off=raw.byteOffset,site=0
 const batches=new Map()
 const front=[]
 for(const m of meta){
  const vertices=new Float32Array(raw.buffer,off,m.v*14);off+=m.v*14*4
  let indices=new Uint32Array(raw.buffer,off,m.n);off+=m.n*4
  // Combine the calibrated surface lighting with four additional ranges
  // of visibility. The in-flight windows remain finite area sources.
  for(let j=0;j<m.v;j++){
   const k=14*j,l=10*(site+j),a=lighting
   if(engine){
    vertices[k+10]*=.20+.21*a[l]+.26*a[l+1]+.23*a[l+2]+.10*a[l+3]
    continue
   }
   if(m.alpha)continue
   if(lower){
    const id=vertices[k+9]
    if([249,253,259,260,261].includes(id))continue
    const contact=.52+.16*a[l]+.21*a[l+1]+.125*a[l+2]+.051*a[l+3]
    const strip=a[l+4]+a[l+5]+a[l+7]+a[l+8]
    const direct=crew?.25*strip+.105*a[l+6]:.49*(strip+a[l+6])
    for(let h=0;h<3;h++){
     const gain=crew?[1.02,1.016,1.04][h]:[.97,1.05,1.165][h]
     const pool=(crew?[1,.86,.61]:[.92,.98,1])[h]*Math.min(.46,direct)
     vertices[k+6+h]=Math.min(255,vertices[k+6+h]*contact*(gain+pool))
    }
    continue
   }
   const edge=cabin?(m.id===9726||m.id===2360?.06:m.id===87||m.id===1738?.21:[152,154].includes(vertices[k+9])?.265:.83):.81
   const occlusion=1.-edge*(.485-.135*a[l]-.195*a[l+1]-.115*a[l+2]-.04*a[l+3])
   const window=(a[l+4]+a[l+5]+a[l+6]+(cabin?0:a[l+7]))
   const overhead=cabin?.46*a[l+7]+.23*a[l+8]:a[l+8]
   const shaft=a[l+9]*(cabin&&m.id!==1551?.38:1.)
   for(let h=0;h<3;h++){
    let light=occlusion
    if(cabin){
      light*=.941+Math.min(.184,overhead*.18)+Math.min(.219,window*.175)*[.79,.925,1.][h]
      light+=shaft*[.59,.398,.224][h]
    }else{
      light*=.83+Math.min(.26,overhead*.08)+Math.min(.28,window*.291)
      light+=shaft*[.67,.43,.21][h]
    }
    const value=vertices[k+6+h]
    vertices[k+6+h]=Math.min(255,Math.round(value*(value>247?.5+.5*light:light)))
   }
  }
  if(!engine&&m.texture<0)smooth(m,vertices,indices,cabin||lower)
  if(m.id===616||m.id===617){
   // The original shroud and mounted slate plate are exactly coplanar
   // outside the warning buttons. Recess just the backing by 0.13 mm.
   for(let k=0;k<vertices.length;k+=14)
    if(vertices[k+9]===90&&Math.abs(vertices[k+1])>.50)vertices[k]-=.00013
  }
  site+=m.v
  if(engine&&m.props?.half==='Near'&&m.spin!=='Fixed')continue
  const texture=name==='cockpit'&&m.texture>=0?tex.find(t=>t.index===tex[m.texture].index).i:m.texture
  const rate=lower?(crew?.092:.183):engine?(m.id===10841?.63:m.id===10842?.61:m.spin!=='Fixed'?(m.props.layer==='Blades'?.375:.18):.33):cabin?(m.id===1551?.46:m.id===87?.94:.24):.49
  if(m.n>180&&texture<0){
   const attr=new Float32Array(m.v*6)
   for(let j=0;j<m.v;j++)for(let k=0;k<6;k++)attr[j*6+k]=vertices[j*14+k+3]/(k<3?1:255)
   const amount=engine?.003:cabin?.0024:.0007
   const c=lower?.014:engine?.00005:cabin?.018:.005
   const err=lower?(m.id>=2621&&m.id<=2636?.00023:.00158):engine?.005:cabin?(m.id===87?.00027:.0044):[616,617].includes(m.id)?.00027:.00165
   indices=simplifier.simplifyWithAttributes(indices,vertices,14,attr,6,[amount,amount,amount,c,c,c],null,3*Math.floor(m.n*rate/3),err,['ErrorAbsolute','Prune'])[0]
  }
  if(!indices.length)continue
  if(engine&&m.id>=10845&&m.id<=10852){
   const opposite=vertices.slice()
   for(let j=0;j<m.v;j++){
    for(const k of [1,2,4,5])opposite[j*14+k]*=-1
    opposite[j*14+10]*=.74
   }
   front.push({m,vertices:opposite,indices})
  }
  const queue=(spin,ix)=>{
   if(!ix.length)return
   const twice=engine&&m.props.half==='Far'&&spin!=='Fixed'
   const key=spin+'-'+texture+'-'+twice
   if(!batches.has(key))batches.set(key,{texture,spin,twice,alpha:m.alpha,rows:[]})
   batches.get(key).rows.push({m,vertices,indices:ix})
  }
  if(name==='cockpit'&&[2,4,690].includes(m.id)){
   const port=[],starboard=[]
   for(let j=0;j<indices.length;j+=3){
    const a=indices[j],b=indices[j+1],c=indices[j+2]
    const y=vertices[a*14+1]+vertices[b*14+1]+vertices[c*14+1]
    const into=y<0?port:starboard
    into.push(a,b,c)
   }
   queue('Port',port)
   queue('Fixed',starboard)
  }else queue(m.spin,indices)
 }
 if(engine){
  const outer=await casing(root)
  for(const row of outer){
   const e=row.m.id===432?.0007:.0025
   row.indices=simplifier.simplify(row.indices,row.vertices,14,3*Math.floor(row.m.n*.18),e,['ErrorAbsolute','Prune'])[0]
  }
  batches.set('shell',{texture:-1,spin:'Shell',twice:false,alpha:0,rows:outer.concat(front)})
 }
 let labels
 if(lower){
  for(const {texture,rows} of batches.values()){
   if(texture<0)rows.push(backing(crew))
   else labels=await placards(rows,tex[texture])
  }
 }
 const parts=[],buffers=[]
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
    const f=finishes[a[o+9]],access=a[o+10]
    for(let k=0;k<3;k++){
     const source=a[o+6+k]
     bytes[ix+8+k]=engine?Math.min(255,Math.round(255*Math.sqrt(f[k])*(.22+.78*access))):source
    }
    // The source finish IDs extend past 255 in the lower deck. Reserve
    // disjoint ranges for fabric, brushed alloy and polished metal.
    bytes[ix+11]=lower?([247,256,257,258,265,266,267].includes(a[o+9])?1:f[5]>.78?3:f[5]>.44?2:0):engine?Math.round(f[5]*15)*16+Math.round(f[4]*15):a[o+9]
   }
  }
  const verts=encoder.encodeVertexBufferLevel(bytes,count,stride,3),ix=encoder.encodeIndexBuffer(new Uint8Array(indices.buffer),indices.length,4)
  parts.push({spin,twice,texture,alpha,v:count,n:indices.length,vs:verts.length,is:ix.length,min,span,stride})
  buffers.push(verts,ix)
  console.log(name,spin,twice,texture,count,indices.length/3,verts.length+ix.length)
 }
 if(cabin||lower){
  const calibration=JSON.parse(await readFile(path.join(root,'build/photometry/coatings.json')))
  const noise=Buffer.from(calibration.grain,'base64')
  buffers.push(noise.filter((_,k)=>k%4===3),Buffer.from(calibration.weave,'base64'))
 }
 if(engine)tex.push({i:0,index:-2,repeat:true})
 const head=Buffer.from(JSON.stringify({parts,textures:tex.filter(t=>name!=='cockpit'||t.i<2)})),size=Buffer.alloc(4)
 size.writeUInt32LE(head.length)
 const data=deflateSync(Buffer.concat([size,head,...buffers]),{level:9})
 await writeFile(path.join(dst,name+'.mesh'),data)
 if(!process.env.SKIP_TEXTURES)execFileSync(path.join(root,'.venv/bin/python'),['scripts/skyway_details/textures.py',name],{cwd:root,input:JSON.stringify(labels)})
 console.log(name,data.length)
}
