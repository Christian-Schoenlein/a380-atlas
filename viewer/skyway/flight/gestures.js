// Angles use one viewport width as a unit on both axes. Preserve the point
// between the fingers while zooming, including on an off-centre lens.
export function addGestures(canvas,{signal,enabled,manipulate,reset,dragging,pick,drift,coast}){
  const fingers=new Map()
  let vx=0,vy=0,stamp=0
  let prev=null,station=null,travel=0,held=false,lastTap=null
  const on=(key,fn,extra={})=>canvas.addEventListener(key,fn,{signal,...extra})
  function read(){
    const a=Array.from(fingers.values())
    if(!a.length)return null
    if(a.length===1)return {...a[0],distance:0}
    const [p,q]=a
    return {x:(p.x+q.x)/2,y:(p.y+q.y)/2,distance:Math.hypot(p.x-q.x,p.y-q.y)}
  }
  function focus(p) {
    const rect=canvas.getBoundingClientRect()
    return [(p.x-rect.x-rect.width*.5)/rect.width,(p.y-rect.y-rect.height*.5)/rect.width]
  }
  on('pointerdown',e=>{
    if(!enabled())return
    if(e.button!==0&&e.button!==1&&e.button!==2)return
    canvas.setPointerCapture(e.pointerId)
    vx=vy=0
    stamp=e.timeStamp
    fingers.set(e.pointerId,{x:e.clientX,y:e.clientY})
    prev=read()
    held=e.shiftKey||e.button>0
    if(fingers.size===1){station=prev;travel=0}
    if(fingers.size>1)travel=1000
    canvas.classList.add('turning')
    dragging(true)
  })
  on('pointermove',e=>{
    if(!enabled()){
      if(e.pointerType==='mouse')drift((e.clientX/innerWidth-.5)*2,(e.clientY/innerHeight-.5)*2)
      return
    }
    if(!fingers.has(e.pointerId))return
    fingers.set(e.pointerId,{x:e.clientX,y:e.clientY})
    const at=read()
    const dx=at.x-prev.x,dy=at.y-prev.y
    travel=Math.max(travel,Math.hypot(at.x-station.x,at.y-station.y))
    if(travel>=5){
      const pan=held||fingers.size>=2||e.shiftKey
      const scale=pan?canvas.clientWidth:Math.min(canvas.clientWidth,canvas.clientHeight*1.72)
      const zoom=prev.distance>2&&at.distance>2?at.distance/prev.distance:1
      if(e.pointerType==='touch'&&!pan){
        const dt=Math.max(.006,(e.timeStamp-stamp)*.001)
        const mix=1-Math.exp(-dt*30)
        vx+=(dx/(scale*dt)-vx)*mix
        vy+=(dy/(scale*dt)-vy)*mix
      }else vx=vy=0
      stamp=e.timeStamp
      manipulate(dx/scale,dy/scale,zoom,...focus(prev),pan)
      prev=at
    }
  })
  function end(e){
    if(!fingers.delete(e.pointerId))return
    prev=read()
    if(fingers.size){vx=vy=0;stamp=e.timeStamp;return}
    dragging(false)
    canvas.classList.remove('turning')
    if(travel>=5&&e.type==='pointerup'&&e.pointerType==='touch'&&e.timeStamp-stamp<70){
      coast(vx,vy)
    }
    if(travel<5&&e.type==='pointerup'){
      const point={x:e.clientX,y:e.clientY,at:performance.now()}
      if(lastTap&&point.at-lastTap.at<310&&Math.hypot(point.x-lastTap.x,point.y-lastTap.y)<25){
        lastTap=null
        reset()
      }else{
        lastTap=point
        pick(point.x,point.y)
      }
    }
  }
  on('pointerup',end)
  on('pointercancel',end)
  on('lostpointercapture',end)
  on('pointerleave',()=>drift(0,0))
  on('wheel',e=>{
    if(!enabled())return
    e.preventDefault()
    const d=e.deltaY*(e.deltaMode===1?17:e.deltaMode===2?300:1)
    const amount=e.ctrlKey?.0105:.00183
    manipulate(0,0,Math.exp(-Math.max(-200,Math.min(200,d))*amount),
      ...focus({x:e.clientX,y:e.clientY}))
  },{passive:false})
  on('contextmenu',e=>{if(enabled())e.preventDefault()})
}
