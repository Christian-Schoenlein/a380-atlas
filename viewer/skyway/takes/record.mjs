// Capture the real separation in a deterministic test build. These H.264
// loops are requested only if WebGL is unavailable. No UI, audio or telemetry.
import {test,home,out} from '../qa.mjs'
import {takes,first,length} from '../flight/choices.js'
import {spawn} from 'node:child_process'
import {once} from 'node:events'
import path from 'node:path'
import fs from 'node:fs/promises'
import assert from 'node:assert/strict'

const {DEST=out,FPS=60,CRF=20,WIDTH=1280,ONLY}=process.env
assert(Number.isInteger(+WIDTH)&&+WIDTH>0&&+WIDTH%32===0,'Use a 16:9 size with even height')
const frames=Math.round(length*FPS)
const selected=ONLY?ONLY.split(',').map(Number):takes.map((_,i)=>i)
await fs.mkdir(DEST,{recursive:true})
await test(async({page,device,width,height})=>{
  assert.equal(width/height,16/9)
  await page.goto(home+'rushes.html?partition')
  await page.waitForFunction(()=>window.markers)
  await device()
  assert.equal(await page.evaluate(async()=>{
    await Promise.all(['bank','decks','far','ribs'].map(k=>stage.prepare(k)).concat(stage.fillSky()))
    return stage.count
  }),60)
  for(const take of selected){
    const dest=path.join(DEST,take+'.mp4')
    const tmp=path.join(DEST,take+'.partial.mp4')
    await fs.access(dest).then(()=>{throw Error('Use an empty folder for captures')},()=>{})
    const ff=spawn('ffmpeg',['-hide_banner','-loglevel','error','-y','-f','image2pipe',
      '-framerate',String(FPS),'-vcodec','mjpeg','-i','-','-an','-vcodec','libx264','-threads','4',
      '-crf',String(CRF),'-preset','medium','-vf','scale='+WIDTH+':-2:flags=lanczos:out_color_matrix=bt709','-pix_fmt','yuv420p',
      '-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709',
      '-g',String(Math.round(FPS*.5)),'-movflags','+faststart',tmp],{stdio:['pipe','inherit','inherit']})
    const done=once(ff,'exit')
    try{
      for(let i=0;i<frames;i++){
        const data=await page.evaluate(([t,take])=>{
          const frame=stage.direct(t,1.9+t,0,0,1.9)
          if(frame.release!==undefined)frame.take=take
          shot(frame,t+1.9)
          if(stage.lost)throw Error('Lost renderer')
          return stage.renderer.domElement.toDataURL('image/jpeg',.97).split(',')[1]
        },[first+i/FPS,take])
        const frame=Buffer.from(data,'base64')
        assert(frame.length>3000)
        if(!ff.stdin.write(frame))await once(ff.stdin,'drain')
      }
    }finally{ff.stdin.end()}
    assert.equal((await done)[0],0)
    await fs.rename(tmp,dest)
    console.log(take,takes[take][0],frames,(await fs.stat(dest)).size)
  }
})
