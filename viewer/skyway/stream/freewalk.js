// The same walkable space and rigid furniture are shared by all four
// cabin lighting conditions. The survey stores visibility, never pixels.
// Unmeasured regions (stairs, nonstandard eyes) draw all the geometry.
import {unpackAsync} from './transfer.js'
import {floorIndex,cellMasks} from './floor-index.mjs'
import {widenFloor} from '../inspector/landing/coverage.js'

let job,grid,last
async function read(){
  const response=await fetch('dawn/freewalk.bin',{priority:'low'})
  if(!response.ok)return
  const bytes=new Uint8Array(await response.arrayBuffer())
  if(bytes.length<5)return
  bytes.rawLength=new DataView(bytes.buffer).getUint32(0,true)
  if(!bytes.rawLength||bytes.rawLength>32*1024*1024||bytes.rawLength%4)return
  const raw=await unpackAsync(bytes,4)
  grid=floorIndex(raw)
  if(globalThis.__FLIGHT_DEBUG__)globalThis.floorSurvey=grid
}

export function prepareFloor(){
  if(!globalThis.__A380_LIGHT_MIP__||window.LIGHT_TUNE?.floorView===false)return
  job??=read().catch(()=>{})
}

export function floorView(stage){
  if(window.LIGHT_TUNE?.floorView===false)return null
  if(!grid){prepareFloor();return null}
  const {p,tags,width,rows,stride}=grid
  const {x,y,z}=stage.live.position
  const deck=Number(z>8)
  // Moving from a room into the aisle can expose the back of a jamb
  // from outside the walk grid. Retain the complete doorway assembly.
  const {entered,room}=stage.walk
  if(entered||room==='U1R'&&deck&&x<13.2||room==='M3R'&&!deck&&Math.abs(x-33.55)<2.2)return null
  if(Math.abs(z-stage.walk.eyes[deck])>.045)return null
  const col=Math.floor(x-5),row=Math.floor((y+3.6)/.90)
  if(col<0||col>=width||row<0||row>=rows)return null
  const cell=8+(deck*rows+row)*width+col
  if(last?.cell===cell&&last.revision===stage.revision)return last
  const masks=cellMasks(grid,cell)
  if(!masks)return null
  return last={cell,revision:stage.revision,masks,p:widenFloor(cell,p,masks),stride,tags}
}
