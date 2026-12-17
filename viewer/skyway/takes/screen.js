import {makeStage} from '../flight/stage.js'
import {first} from '../flight/choices.js'

// One renderer and one copy of the aircraft even in a two-up comparison.
// Scissoring is essential because each render clears the colour and depth.
export async function makeScreen(canvas,signal,onLoss,onRestore){
  const scene=await makeStage(canvas,{signal,onLoss,onRestore})
  const {renderer,camera}=scene
  try{
    await Promise.all(['bank','decks','far','ribs'].map(k=>scene.prepare(k)).concat(scene.fillSky()))
    signal.throwIfAborted()
  }catch(e){scene.dispose();throw e}
  let width=0,height=0,quality=1,dpr=0
  function show(views,elapsed,stacked,scale=1){
    const t=first+elapsed,age=t+1.9
    const w=canvas.clientWidth,h=canvas.clientHeight
    if(!w||!h||scene.lost)return
    if(w!==width||h!==height||scale!==quality||dpr!==devicePixelRatio){
      width=w;height=h;quality=scale;dpr=devicePixelRatio
      scene.resize(w,h,quality)
    }
    const pair=views.length>1,vertical=pair&&stacked
    const cw=canvas.width,ch=canvas.height
    const pw=Math.floor(cw/(pair&&!vertical?2:1)),ph=Math.floor(ch/(vertical?2:1))
    camera.aspect=pw/ph
    renderer.setScissorTest(pair)
    for(let i=0;i<views.length;i++){
      const left=vertical?0:i*pw,bottom=vertical?(1-i)*ph:0
      const x=pair&&!vertical&&i?cw-left:pw,y=vertical&&!i?ch-bottom:ph
      renderer.setViewport(left,bottom,x,y)
      if(pair)renderer.setScissor(left,bottom,x,y)
      const frame=scene.direct(t,age,0,0,1.9)
      if(frame.release!==undefined)frame.take=views[i]
      scene.draw(frame,age)
    }
    if(pair)renderer.setScissorTest(false)
  }
  return {show,dispose:scene.dispose,live:true}
}
