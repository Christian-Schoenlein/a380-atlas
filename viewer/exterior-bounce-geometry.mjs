// Expose the viewer's exact decoded outer meshes to the offline Metal pass.
import fs from 'node:fs'
import assert from 'node:assert/strict'
import { ready, inflate, unpack } from './decode.js'
await ready
const {meshes,items,scenes,finishes}=JSON.parse(fs.readFileSync('build/web/manifest.json'))
const tmp=process.argv[2]
const bounced=process.env.PANEL_ENERGY==='1'
const vestibule=process.env.PANEL_DOORS==='1'
const lining=new Set([1,11,12,13,16,17,18,19])
const exterior=new Set([0,2,3,4,5,6,8,32,34,44,46,47,50,51,55])
const select=(id,k)=>{
  const item=items[id],g=meshes[item.mesh].g
  if(item.path[0]==='19 • Open doors')return true
  if(k==='19'&&vestibule&&lining.has(g))return true
  if(g===53)return item.props?.layer==='Fan'||/outlet guide|flow splitter|bypass/i.test(item.name)
  // Microdetails and painted fasteners remain in the local AO pass.
  return exterior.has(g)&&!item.props?.['Painted fasteners']&&!/Frame fasteners to|APU shroud rivets|cheek rivets|Aperture surrounds|Lapped panel joints/i.test(item.name)
}
const selected=k=>scenes[k].items.filter(id=>select(id,k))
const transforms=k=>selected(k).map(i=>[items[i].mesh,items[i].matrix])
for(const k of ['25','27'])assert.deepEqual(transforms(k),transforms('24'))
const colour=finishes.map(([r,g,b,a,rough,metal])=>{
  // For incoming secondary rays use hemispherical reflectance. A conductor
  // has weak diffuse albedo, but returns its coloured specular energy.
  if(process.env.PANEL_ENERGY==='ggx'){
    const a=x=>Math.round(Math.min(1,Math.max(0,x))*255)
    const data=(Math.round(15*rough)<<4)+Math.round(15*metal)
    return a(r)|(a(g)<<8)|(a(b)<<16)|(data<<24)
  }
  const albedo=x=>Math.round(Math.min(1,bounced?x+(1-x)*.065*(1-metal):x*(1-.83*metal))*255)
  return albedo(r)|(albedo(g)<<8)|(albedo(b)<<16)
})
for(const key of process.argv.length>3?process.argv.slice(3):['01','19','22','24']){
  const files=new Map()
  for(const id of selected(key)){
    const it=items[id],m=meshes[it.mesh],file=(m.hf||m.lf)[0]
    if(!files.has(file))files.set(file,[])
    files.get(file).push(it)
  }
  const geo=fs.openSync(tmp+'/'+key+'.geo','w')
  const idx=fs.openSync(tmp+'/'+key+'.idx','w')
  // Interior blockers affect rays through the doors, but the cabin has its
  // own high-resolution solver. Only project exterior surfaces onto this grid.
  const shell=key==='19'&&vestibule?fs.openSync(tmp+'/'+key+'.shell','w'):null
  let base=0,tris=0
  for(const [file,placements] of files){
    const block=inflate(fs.readFileSync('build/web/'+file+'.bin')),cache=new Map()
    for(const it of placements){
      const m=meshes[it.mesh],start=(m.hf||m.lf)[1]
      if(!cache.has(start))cache.set(start,unpack(block,start,m.h||m.l))
      for(const {position,alpha,finish,index} of cache.get(start)){
        if(alpha)continue
        const world=it.matrix||[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]
        const data=new Float32Array(finish.length*4),u=new Uint32Array(data.buffer)
        for(let v=0;v<finish.length;v++){
          const x=position[3*v],y=position[3*v+1],z=position[3*v+2]
          for(let d=0;d<3;d++)data[v*4+d]=world[d]*x+world[d+4]*y+world[d+8]*z+world[d+12]
          u[v*4+3]=colour[finish[v]]
        }
        const keys=new Uint32Array(index.length)
        for(let j=0;j<index.length;j++)keys[j]=base+index[j]
        fs.writeSync(geo,data)
        fs.writeSync(idx,keys)
        if(shell!==null&&(!lining.has(m.g)||it.path[0]==='19 • Open doors'))fs.writeSync(shell,keys)
        base+=finish.length;tris+=index.length/3
      }
    }
  }
  fs.closeSync(geo);fs.closeSync(idx);if(shell!==null)fs.closeSync(shell)
  console.log(key,base,'world-space vertices',tris,'exterior triangles')
}
