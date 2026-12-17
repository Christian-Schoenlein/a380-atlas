// Step the live camera at fixed intervals. The intro itself always runs in
// WebGL. CLEAN records a separate short for the on-demand seatback player.
import {test,home,out} from './qa.mjs'
import {sequence,duration} from './flight/itinerary.js'
import {spawn} from 'node:child_process'
import {once} from 'node:events'
import path from 'node:path'
const {FPS=60,PRE=1.9,POST=2.15,CRF=16,WIDTH=1920,STILLS}=process.env
await test(async({page,shot,device})=>{
  await page.goto(home)
  await page.waitForFunction(()=>window.flightQA?.player?.isReady&&document.body.dataset.ready==='home')
  await device()
  await page.evaluate(async sequence=>{
    const p=flightQA.player
    p.freeze(true)
    for(const k of sequence)await p.stage.prepare(k)
    await p.stage.fillSky()
    await document.fonts.ready
    if(p.loaded.length<sequence.length)throw Error('Missing capture geometry')
  },sequence)
  await page.waitForTimeout(1230)
  if(process.env.CLEAN)await page.addStyleTag({content:'body *{visibility:hidden!important} #flight{visibility:visible!important}'})
  const ff=STILLS?null:spawn('ffmpeg',['-hide_banner','-loglevel','error','-n','-f','image2pipe','-framerate',String(FPS),'-vcodec','mjpeg','-i','-',
      '-vf','scale='+WIDTH+':-2:flags=lanczos:in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p',
      '-threads','6','-c:v','libx264','-preset','medium','-crf',String(CRF),'-movflags','+faststart',
      '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',path.join(out,'Explore.mp4')],{stdio:['pipe','ignore','inherit']})
  const done=ff&&once(ff,'exit')
  const stamps=STILLS?STILLS.split(',').map(Number):Array.from({length:Math.round((+PRE+duration+(+POST))*FPS)},(_,i)=>i/FPS-PRE)
  const start=Date.now()
  try{
    for(const [i,t] of stamps.entries()){
      const status=await page.evaluate(async({t,now,duration})=>{
        const p=flightQA.player
        const mode=t<0?'home':t<duration?'tour':'flight'
        if(document.body.dataset.view!==mode){
          if(mode==='tour')document.getElementById('explore').click()
          else flightQA.bookmark.to(mode,{replace:true,animate:false,end:true})
          await Promise.resolve()
          await Promise.resolve()
          await Promise.resolve()
          p.freeze(true)
          document.body.getBoundingClientRect()
          window.tweens=document.getAnimations().map(anim=>{
            anim.pause()
            return anim
          })
        }
        for(const anim of window.tweens||[]){
          anim.currentTime=(t-(mode==='flight'?duration:0))*1000
        }
        const frame=p.stage.direct(Math.max(0,Math.min(t,duration)),now)
        p.stage.draw(frame,now,{preview:t<0})
        return [mode,frame.detail||'flight',p.stage.renderer.info.render.triangles]
      },{t,duration,now:t+(+PRE)+1.08})
      if(i%Math.round(2*FPS)===0||STILLS)console.log(i,t,status,Math.round((Date.now()-start)/100)/10)
      if(STILLS)await shot(String(t))
      else if(!ff.stdin.write(await page.screenshot({type:'jpeg',quality:98,animations:'allow'})))await once(ff.stdin,'drain')
    }
  }finally{
    if(ff){
      ff.stdin.end()
      if((await done)[0]!==0)throw Error('Failed to encode')
    }
  }
})
