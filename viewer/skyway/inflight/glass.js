import {clock,remaining,languages} from './panel.js'
import {renderMap} from './map/index.js'
import {catalogue} from './catalogue.js'

// Map a rectangle to the exact four projected points of the seat glass.
// Interpolate its corners before the perspective divide, so an oblique
// screen does not sweep through the seat in a skewed arc.
function perspective(points,width,height){
  const [[x0,y0],[x1,y1],[x2,y2],[x3,y3]]=points
  const ux=x1-x2,uy=y1-y2,vx=x3-x2,vy=y3-y2
  const dx=x0-x1+x2-x3,dy=y0-y1+y2-y3
  const det=ux*vy-vx*uy
  if(Math.abs(det)<.01)return 'none'
  const g=(dx*vy-vx*dy)/det,h=(ux*dy-dx*uy)/det
  const elements=[
    (x1*(1+g)-x0)/width,(y1*(1+g)-y0)/width,0,g/width,
    (x3*(1+h)-x0)/height,(y3*(1+h)-y0)/height,0,h/height,
    0,0,1,0,x0,y0,0,1]
  return 'matrix3d('+elements.join(',')+')'
}
export function approach(body,box,corners,returning,black){
  for(const a of box.getAnimations())a.cancel()
  const b=box.getBoundingClientRect()
  if(!b.width||!b.height)return Promise.resolve()
  const end=[[0,0],[b.width,0],[b.width,b.height],[0,b.height]]
  const data=corners.map(([x,y])=>[x*innerWidth-b.x,y*innerHeight-b.y])
  const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches
  const options={duration:reduced?110:returning?395:545,easing:'cubic-bezier(.27,.78,.26,1)',fill:'both'}
  const steps=Array.from({length:25},(_,i)=>{
    const t=returning?1-i/24:i/24
    return {
      opacity:Math.min(1,t*(black?3:8)),
      transform:reduced?'none':perspective(data.map(([x,y],j)=>[x*(1-t)+end[j][0]*t,y*(1-t)+end[j][1]*t]),b.width,b.height)
    }
  })
  const a=box.animate(steps,options)
  body.classList.toggle('visible',!returning)
  return a.finished.then(()=>{if(!returning)a.cancel()},()=>{})
}

function drawCover(c,art,x,y,w,h){
  if(!art)return
  const u=art.videoWidth||art.naturalWidth||art.width,v=art.videoHeight||art.naturalHeight||art.height
  if(!u||!v)return
  const scale=Math.max(w/u,h/v)
  c.drawImage(art,(u-w/scale)*.5,(v-h/scale)*.5,w/scale,h/scale,x,y,w,h)
}

export const stations=['movies','music','map','camera']
export const poster={movies:'cinema/thumb/25-21.webp',music:'entertainment/cover-1.webp',map:'entertainment/globe.webp',camera:'entertainment/tail.webp'}

// Each used seat keeps one still for the life of the cabin. Some WebKit
// builds return a large lossless PNG for WebP. Use JPEG there, keeping
// the normal 768 px image unless a particularly detailed frame needs less.
let format='image/webp'
function still(canvas){
  let url=canvas.toDataURL(format,.91)
  if(url.startsWith('data:image/png')){
    format='image/jpeg'
    url=canvas.toDataURL(format,.91)
  }
  const limit=48*1024
  if(url.length<=limit)return url
  const small=document.createElement('canvas'),c=small.getContext('2d',{alpha:false})
  for(let width=608;width>=152&&url.length>limit;width/=2){
    small.width=width;small.height=Math.round(width*9/16)
    c.drawImage(canvas,0,0,width,small.height)
    url=small.toDataURL(format,.85)
  }
  return url
}
// Match the control panel as it folds back into the 16:9 seat display.
// Keep just the setting name and values in the existing per-seat state.
function settings(c,state,t,text,flight){
  const key=state.popup
  const h=key==='language'?255:key==='clock'?216:109
  const y=Math.round((432-h)/2),ink='#071c36'
  c.fillStyle='#00102487'
  c.fillRect(0,0,768,432)
  c.fillStyle='#f4f7fb'
  c.fillRect(220,y,328,h)
  text(t(key),239,y+30,15,600,ink)
  text('×',519,y+31,21,400,ink)
  if(key==='volume'||key==='brightness'){
    const v=state[key],min=key==='volume'?0:20,x=217*(v-min)/(100-min)
    c.fillStyle='#a5afbd'
    c.fillRect(240,y+69,217,5)
    c.fillStyle='#eaa000'
    c.fillRect(240,y+69,x,5)
    c.beginPath()
    c.arc(240+x,y+71,7,0,Math.PI*2)
    c.fill()
    text(v+'%',528,y+76,14,500,ink,'right')
    return
  }
  const u=flight.utc
  const items=key==='language'?Object.entries(languages):
    [[clock(u-4*3600),'Boston'],[clock(u),'UTC'],[clock(u+7200),t('city')],
     [clock(u+7200+flight.remaining),t('arrival')+' · MUC']]
  items.forEach(([value,label],i)=>{
    const top=y+48+39*i
    const selected=key==='language'&&value===state.lang
    c.fillStyle=selected?'#ffb900':'#d6dbe2'
    c.fillRect(239,top,290,selected?39:1)
    text(label,248,top+24,13,500,ink)
    if(selected||key==='clock')text(selected?'✓':value,518,top+24,14,600,ink,'right')
  })
}

// Reduced display artwork for the actual four-vertex pane in the cabin.
// The cameras, films, albums and chart stay at the passenger's last view.
// Avoid recording the WebGL framebuffer continuously.
export function preview({view,video,program,state,t,art,clockwork,frame,rows}){
  const a=document.createElement('canvas'),c=a.getContext('2d',{alpha:false})
  a.width=768;a.height=432
  const text=(content,x,y,size,weight=400,color='white',align='left')=>{
    c.fillStyle=color;c.font=weight+' '+size+'px Arial';c.textAlign=align;c.fillText(content,x,y)
  }
  c.fillStyle='#06172e';c.fillRect(0,0,768,432)
  if(view==='player'&&program?.video&&video.readyState>=2)drawCover(c,video,0,0,768,432)
  else if(view==='camera'||view==='duck'){
    const still=frame?.()||(view==='camera'&&art.get('entertainment/'+state.camera+'.webp'))
    if(still){
      if(view==='camera')drawCover(c,still,0,0,768,432)
      else{
        const r=Math.min(768/still.width,432/still.height),w=still.width*r,h=still.height*r
        c.drawImage(still,(768-w)/2,(432-h)/2,w,h)
      }
    }
  }else if(view==='map'){
    renderMap(c,state.mapCamera,clockwork,state.lang)
  }else if(rows){
    catalogue(c,view,state,t,rows,drawCover)
  }else if(view==='player'&&program){
    drawCover(c,art.get(program.poster),0,0,768,432)
    c.fillStyle='rgba(0,12,32,.68)';c.fillRect(0,0,768,432)
    drawCover(c,art.get(program.poster),50,73,286,286)
    text(t(program.id),365,190,39,700)
    text('A380   ·   '+program.track,367,227,23)
    c.fillStyle='rgba(255,255,255,.5)';c.fillRect(367,277,328,4)
    c.fillStyle='#ffc04a';c.fillRect(367,277,328*video.currentTime/program.duration,4)
  }else{
    drawCover(c,art.get('entertainment/alps.webp'),0,48,768,344)
    text('Lufthansa',30,33,23,700)
    ;['home','info','language','off'].forEach((m,i)=>text(t(m),411+94*i,31,16,500,'white','center'))
    c.shadowColor='#081831';c.shadowBlur=14
    text('Boston   →   '+t('city'),384,135,49,700,'white','center')
    text('LH 425    ·    '+remaining(clockwork.remaining,t('mins')),384,174,21,400,'white','center')
    c.shadowBlur=0
    stations.forEach((s,i)=>{
      const x=28+181*i
      c.fillStyle='#f6f7fc';c.fillRect(x,222,168,143)
      drawCover(c,art.get(poster[s]),x,222,168,98)
      text(t(s),x+12,350,18,500,'#06172e')
    })
    text(t('myMusic')+'         '+t('myVideos'),384,419,16,500,'white','center')
    text(clock(clockwork.utc)+' UTC',738,419,15,500,'white','right')
  }
  if(state.popup)settings(c,state,t,text,clockwork)
  c.fillStyle='rgba(0,0,0,'+(1-state.brightness/100)+')'
  c.fillRect(0,0,768,432)
  return still(a)
}
