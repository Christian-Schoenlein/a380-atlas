import {camera,clamp,coordinates,itinerary,rad,route,telemetry} from './globe.js'
import {chart,terrain,legend,words} from './chart.js'

export {telemetry}

// Same instant and route as the overnight display in scripts/night_art.py.
export function flightData(elapsed=0){
  const seconds=Math.max(0,elapsed)
  const remaining=Math.max(0,4920-seconds)
  return {remaining,progress:telemetry(remaining).progress,utc:(4740+seconds)%86400}
}

const icons=[
  'M12 5v14M5 12h14',
  'M5 12h14',
  'M12 2v3m0 14v3M2 12h3m14 0h3M20 12a8 8 0 1 1-16 0 8 8 0 1 1 16 0M14 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
  'M6 17c0-6 6-10 12-10M9 17a3 3 0 1 1-6 0 3 3 0 1 1 6 0M21 7a3 3 0 1 1-6 0 3 3 0 1 1 6 0'
]
// A phone and a physical cabin monitor have different aspect ratios.
// Reproject the saved camera onto the glass instead of stretching a grab
// of the portrait navigation surface.
export function renderMap(context,position,flight,language){
  const {width:w,height:h}=context.canvas
  const top=h-62,l=words(language)
  const g=camera(position?.at||itinerary,w,top)
  terrain(context,g,w,top)
  chart(context,g,w,top,flight,l,false,language)
  legend(context,w,h,top,flight,l,language,false)
}

export function mountMap(host,{signal,language='en',elapsed=0,position={}}={}){
  if(signal?.aborted)return
  const born=performance.now(),l=words(language)
  const now=()=>flightData(elapsed+(performance.now()-born)/1000)
  const root=document.createElement('div')
  root.style.cssText='position:relative;width:100%;height:100%;overflow:hidden;isolation:isolate;touch-action:none;user-select:none;background:#06172c'
  root.setAttribute('role','group');root.setAttribute('aria-label',l[6])
  const base=document.createElement('canvas'),canvas=document.createElement('canvas')
  for(const layer of [base,canvas]){
    layer.style.cssText='position:absolute;inset:0;width:100%;height:100%;max-width:none;touch-action:none;cursor:grab'
    root.append(layer)
  }
  const backdrop=base.getContext('2d',{alpha:false}),c=canvas.getContext('2d')
  const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches
  // A compositor-only position pulse avoids redrawing the chart at
  // animation rate for a flight that moves by a few pixels per minute.
  const marker=document.createElement('div')
  marker.style.cssText='position:absolute;pointer-events:none;border:1px solid #a6e3ff;box-shadow:0 0 8px #8bd1ff77 inset;border-radius:50%;display:none'
  root.insertBefore(marker,canvas)
  const pulse=!reduced&&marker.animate([{transform:'scale(.42)',opacity:.85},{transform:'scale(1.34)',opacity:0}],{duration:2700,iterations:Infinity,easing:'ease-out'})
  let w,h,top,small,dirty=true,raf,timer,animation,following=false,panned=false,closed=false
  let aircraft
  const at={...itinerary,...position.at}
  following=!!position.following
  panned=!!position.panned
  const move=()=>{dirty=true;if(!raf&&!closed)raf=requestAnimationFrame(draw)}
  function paintButton(node,id){
    node.setAttribute('aria-label',l[7+id])
    node.title=l[7+id]
    node.innerHTML='<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+icons[id]+'"/></svg>'
  }
  const group=document.createElement('div')
  group.style.cssText='position:absolute;display:flex;flex-direction:column;justify-content:center;gap:4px;right:min(1.6%,14px)'
  root.append(group)
  const buttons=icons.slice(0,3).map((_,i)=>{
    const node=document.createElement('button')
    node.type='button'
    node.style.cssText='all:unset;box-sizing:border-box;display:grid;place-items:center;cursor:pointer;border:1px solid #c9e6ff3d;background:#05162de6;color:#eff8ff;border-radius:50%;touch-action:manipulation'
    paintButton(node,i)
    node.onpointerenter=()=>node.style.background='#234563'
    node.onpointerleave=()=>node.style.background='#05162de6'
    node.onfocus=()=>node.style.outline=node.matches(':focus-visible')?'2px solid #ffca54':''
    node.onblur=()=>node.style.outline=''
    node.onclick=e=>{
      e.stopPropagation()
      if(i===2)reframe()
      else zoom(i===0?1.55:1/1.55,true)
    }
    group.append(node)
    return node
  })
  let overview=true
  function state(home){
    if(overview===home)return
    overview=home
    paintButton(buttons[2],home?2:3)
  }
  state(position.overview!==false)
  function draw(stamp){
    raf=0
    if(closed||!w||!h)return
    const flight=now()
    if(animation){
      const {begin,from,to}=animation
      const t=clamp((stamp-begin)/580,0,1),p=t*t*(3-2*t)
      for(const key of ['lon','lat','zoom'])at[key]=from[key]+(to[key]-from[key])*p
      if(t>=1)animation=null
    }
    if(following&&!animation){
      const [x,y]=coordinates(route(flight.progress))
      at.lon=x;at.lat=y;dirty=true
    }
    position.at={...at}
    Object.assign(position,{following,panned,overview})
    const g=camera(at,w,top)
    if(dirty){terrain(backdrop,g,w,top);dirty=false}
    c.clearRect(0,0,w,h)
    aircraft=chart(c,g,w,top,flight,l,small,language)
    const [x,y,s]=aircraft
    marker.style.display=pulse&&s&&flight.remaining?'block':'none'
    marker.style.width=marker.style.height=60*s+'px'
    marker.style.left=x-30*s+'px';marker.style.top=y-30*s+'px'
    canvas.setAttribute('aria-label','LH 425 · Boston – '+l[0]+' · '+l[4]+' '+Math.ceil(flight.remaining/60)+' min')
    legend(c,w,h,top,flight,l,language,small)
    if(animation)move()
    clearTimeout(timer)
    if(!animation)timer=setTimeout(()=>{if(!closed&&!raf)raf=requestAnimationFrame(draw)},1000)
  }
  function size(){
    w=root.clientWidth;h=root.clientHeight;small=w<510||h<218
    const dpr=Math.min(2.5,devicePixelRatio,Math.sqrt(2200000/Math.max(1,w*h)))
    for(const layer of [base,canvas]){
      layer.width=Math.round(w*dpr);layer.height=Math.round(h*dpr)
      layer.getContext('2d').setTransform(dpr,0,0,dpr,0,0)
    }
    top=h-Math.round(small?Math.min(h*.25,36):clamp(h*.156,45,64))
    const button=clamp(Math.floor((top-12)/3),25,small?30:37)
    for(const b of buttons)b.style.width=b.style.height=button+'px'
    group.style.top=Math.round((top-3*button-8)/2)+'px'
    move()
  }
  function glide(to,smooth){
    const from={...at}
    from.lon=to.lon+((from.lon-to.lon+540)%360+360)%360-180
    animation=null
    if(smooth&&!reduced)animation={begin:performance.now(),from,to}
    else Object.assign(at,to)
    move()
  }
  function reframe(){
    panned=false
    following=overview
    const [lon,lat]=coordinates(route(now().progress))
    glide(following?{lon,lat,zoom:2.55}:itinerary,true)
    state(!following)
  }
  function zoom(factor,smooth){
    const target=animation?.to||at
    const zoom=clamp(target.zoom*factor,Math.min(.65,top*.56/w),5)
    const to={...target,zoom}
    // Zooming the untouched route should approach the aircraft, not
    // an empty patch of ocean. Respect a manually chosen center.
    if(!panned&&!following){
      const [x,y]=coordinates(route(now().progress))
      const mix=clamp(Math.log2(zoom),0,1)
      to.lon=itinerary.lon+(x-itinerary.lon)*mix
      to.lat=itinerary.lat+(y-itinerary.lat)*mix
      following=mix===1
    }
    glide(to,smooth)
    state(false)
  }
  const fingers=new Map()
  function gap(){
    const [a,b]=fingers.values()
    return b?Math.hypot(a.x-b.x,a.y-b.y):0
  }
  canvas.onpointerdown=e=>{
    canvas.setPointerCapture(e.pointerId)
    fingers.set(e.pointerId,{x:e.clientX,y:e.clientY})
    canvas.style.cursor='grabbing'
  }
  canvas.onpointermove=e=>{
    const p=fingers.get(e.pointerId)
    if(!p){
      canvas.style.cursor=onPlane(e)?'pointer':'grab'
      return
    }
    const d=gap(),dx=e.clientX-p.x,dy=e.clientY-p.y
    p.x=e.clientX;p.y=e.clientY
    if(d>0&&fingers.size===2)return zoom(gap()/d,false)
    if(!dx&&!dy)return
    panned=true;following=false;animation=null
    const g=camera(at,w,top)
    at.lon-=dx/(g.r*rad*Math.max(.2,Math.cos(at.lat*rad)))
    at.lat=clamp(at.lat+dy/(g.r*rad*Math.cos(g.pitch)),-85,85)
    state(false);move()
  }
  canvas.onpointerup=canvas.onpointercancel=canvas.onlostpointercapture=e=>{
    fingers.delete(e.pointerId)
    if(!fingers.size)canvas.style.cursor='grab'
  }
  canvas.addEventListener('wheel',e=>{
    e.preventDefault();e.stopPropagation()
    zoom(Math.exp(clamp(-e.deltaY*(e.deltaMode===1?.035:e.ctrlKey?.014:.002),-.6,.6)),false)
  },{passive:false})
  function onPlane(e){
    if(!aircraft?.[2])return false
    const box=canvas.getBoundingClientRect()
    return Math.hypot((e.clientX-box.x)*w/box.width-aircraft[0],(e.clientY-box.y)*h/box.height-aircraft[1])<26*aircraft[2]
  }
  canvas.onclick=e=>{if(overview&&onPlane(e))reframe()}
  canvas.ondblclick=e=>{if(!onPlane(e))reframe()}
  host.append(root)
  const observer=new ResizeObserver(size)
  observer.observe(root);size()
  function dispose(){
    if(closed)return
    closed=true
    signal?.removeEventListener('abort',dispose)
    observer.disconnect();clearTimeout(timer);cancelAnimationFrame(raf)
    if(pulse)pulse.cancel()
    base.width=canvas.width=0
    root.remove()
  }
  signal?.addEventListener('abort',dispose,{once:true})
  return dispose
}
