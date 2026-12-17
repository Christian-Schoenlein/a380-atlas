import {inflate,ready,unpack} from '../../decode.js'
import {readFile} from 'node:fs/promises'
import path from 'node:path'
import {Matrix4,Vector3} from 'three'
import {engineFrame} from './poses.js'
export async function casing(root){
 await ready
 const data=JSON.parse(await readFile(path.join(root,'build/web/manifest.json')))
 const read=async(folder,id)=>inflate(await readFile(path.join(root,'build',folder,id+'.bin')))
 const inverse=new Matrix4().fromArray(engineFrame).invert(),p=new Vector3()
 const rows=[]
 for(const id of [432,433,434,436,12118,12119,12120]){
  const item=data.items[id],g=data.meshes[item.mesh],level=g.h?'h':'l',[file,offset]=g[level+'f']
  const model=inverse.clone().multiply(new Matrix4().fromArray(item.matrix))
  let start=0
  for(const m of data.meshes){
   const ref=m[level+'f']
   if(ref?.[0]===file&&ref[1]<offset)for(const prim of m[level])start+=prim[2]*2
  }
  const ao=await read('atlas-ao',file).catch(()=>null)
  for(const prim of unpack(await read('web',file),offset,g[level])){
   const vertices=new Float32Array(prim.finish.length*14)
   for(let i=0;i<prim.finish.length;i++){
    p.fromArray(prim.position,i*3).applyMatrix4(model).toArray(vertices,i*14)
    p.fromArray(prim.normal,i*3).transformDirection(model).toArray(vertices,i*14+3)
    vertices[14*i+9]=prim.finish[i]
    vertices[14*i+10]=ao?(ao[start+2*i+1]/255):1
   }
   start+=prim.finish.length*2
   rows.push({m:{id,name:item.name,v:prim.finish.length,n:prim.index.length,props:{}},indices:new Uint32Array(prim.index),vertices})
  }
 }
 return rows
}
