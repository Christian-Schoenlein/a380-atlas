import {readFile} from 'node:fs/promises'

// Keep the print resolution of the original artwork, packing just the labels
// visible on this path. Source and target both use a top-left origin.
export async function placards(rows,texture){
 const atlas=Object.values(JSON.parse(await readFile(new URL('../../../assets/holds/placards.json',import.meta.url))))
 const used=new Map()
 for(const {vertices:v} of rows){
  for(let k=12;k<v.length;k+=14){
   const u=v[k]*texture.width,t=v[k+1]*texture.height
   const box=atlas.find(([x,y,w,h])=>u>=x-.1&&u<=x+w+.1&&t>=y-.1&&t<=y+h+.1)
   if(!box)throw Error('Unknown label at '+[u,t])
   if(!used.has(box))used.set(box,[])
   used.get(box).push({v,k,u,t})
  }
 }
 const width=1536,tiles=[]
 let left=6,top=6,band=0
 for(const box of [...used.keys()].sort((a,b)=>b[3]-a[3])){
  const [x,y,w,h]=box
  if(left+w+6>width){top+=band+12;left=6;band=0}
  for(const {v,k,u,t} of used.get(box)){v[k]=(u-x+left)/width;v[k+1]=t-y+top}
  tiles.push([...box,left,top])
  left+=w+12;band=Math.max(h,band)
 }
 const height=top+band+6
 for(const {vertices:v} of rows)for(let k=13;k<v.length;k+=14)v[k]/=height
 Object.assign(texture,{width,height,repeat:false})
 return {width,height,tiles}
}

// The reduced study omits the aircraft shell and structure outside these
// compartments. Keep the unlit void behind the doorway and panel seams dark
// when the background flight sky is rendered in the same scene.
export function backing(crew){
 const v=new Float32Array(14*8)
 for(let i=0;i<8;i++){
  const x=(crew?16:6)+(i&1?10:0),y=i&2?3.5:-3.5,z=i&4?5.1:2.91
  v.set([x,y,z,0,0,1,13,16,22,0],14*i)
 }
 const indices=[0,1,2,2,1,3,4,5,6,6,5,7,0,1,4,4,1,5,2,3,6,6,3,7,0,2,4,4,2,6,1,3,5,5,3,7]
 return {vertices:v,indices,m:{v:8}}
}
