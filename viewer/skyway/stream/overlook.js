// Optional, verified 360° visibility at one exact camera origin. Each
// camera loads its own small packet. It contains triangle runs, never color.
import {unpackAsync} from './transfer.js'
import {widen} from '../inspector/landing/coverage.js'

export function prepareView(stage){
  const eye=stage.eyeline
  if(!eye?.active||eye.bay||eye.fetching||!globalThis.__A380_LIGHT_MIP__||
      window.LIGHT_TUNE?.spheres===false||window.LIGHT_TUNE?.around==='audit')return
  const shot=stage.activeShot.id
  eye.fetching=fetch('dawn/eyes/'+shot+'.bin',{priority:'low'}).then(async response=>{
    if(!response.ok)return
    const bytes=new Uint8Array(await response.arrayBuffer())
    bytes.rawLength=new DataView(bytes.buffer).getUint32(0,true)
    if(bytes.rawLength===0||bytes.rawLength>512*1024||bytes.rawLength%4)return
    const raw=await unpackAsync(bytes,4)
    if(stage.eyeline!==eye||raw.byteLength!==bytes.rawLength)return
    const p=new Uint32Array(raw.buffer,raw.byteOffset,raw.byteLength/4)
    if(p[0]!==0xa3805a02||p[1]!==+shot.replace('-','')||!p[2])return
    const [x,y,z,near]=new Float32Array(raw.buffer,raw.byteOffset+12,4)
    const masks=new Map()
    for(let i=7;i<p.length;){
      const token=p[i++],len=token>>>24
      if(i+len>p.length)return
      masks.set(token&0xffffff,len?i:0)
      i+=len
    }
    eye.coverage={x,y,z,near,masks,p:widen(shot,p,masks),stride:p[2]*3}
  }).catch(()=>{})
}

export function lookView(stage){
  const eye=stage.eyeline,d=eye?.coverage
  if(!d||!eye.active||stage.clip||window.LIGHT_TUNE?.spheres===false)return null
  const v=stage.live.position
  if(Math.abs(stage.live.near-d.near)>.0001||
      Math.abs(v.x-d.x)+Math.abs(v.y-d.y)+Math.abs(v.z-d.z)>.00001)return null
  if(eye.view?.revision!==stage.revision)eye.view={...d,revision:stage.revision}
  return eye.view
}
