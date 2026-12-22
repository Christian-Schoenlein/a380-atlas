// The glass follows the colour conventions of assets/cockpit/avionics.png.
// All dial angles are in degrees clockwise from 12 o'clock.
export const black='#050a13',white='#eff6ff',green='#4aff81',cyan='#39e1ff',
  amber='#ffac38',red='#ff3e37',yellow='#ffe337',magenta='#fc65ee',
  slate='#344454',pale='#9eb3c5',panel='#1b283a',rad=Math.PI/180
export const clamp=(n,lo=0,hi=1)=>Math.max(lo,Math.min(hi,n))
export const pad=(n,d=2)=>String(Math.round(n)).padStart(d,'0')
export const fuel=s=>Math.round(s.fuel/10)*10
export const gross=s=>343900+fuel(s)
export const flapLabels=['0','1+F','2','3','FULL']
export const heading=250
export const selected=s=>(s.hdg-heading+540)%360-180
export const altitude=s=>360+Math.round((s.qnh-1016)*2.7)*10
export function utc(s){
  const sec=5*3600+42*60+16+Math.floor(s.time)
  return pad(Math.floor(sec/3600)%24)+':'+pad(Math.floor(sec/60)%60)+':'+pad(sec%60)
}

const type=[]
const brushes=new WeakMap()
export function brush(c){
  if(brushes.has(c))return brushes.get(c)
  function label(x,y,value,size=12,color=white,align='center',limit=800){
    const font=type[size]??= '600 '+size+'px Menlo, Consolas, monospace'
    if(c.font!==font)c.font=font
    c.fillStyle=color
    c.textAlign=align
    c.fillText(value,x,y,limit)
  }
  function box(x,y,w,h,fill,edge,width=1.5){
    if(fill){c.fillStyle=fill;c.fillRect(x,y,w,h)}
    if(edge){c.strokeStyle=edge;c.lineWidth=width;c.strokeRect(x,y,w,h)}
  }
  function line(color,width,...p){
    c.strokeStyle=color
    c.lineWidth=width
    c.beginPath()
    c.moveTo(p[0],p[1])
    for(let i=2;i<p.length;i+=2)c.lineTo(p[i],p[i+1])
    c.stroke()
  }
  function shape(color,...p){
    c.fillStyle=color
    c.beginPath()
    c.moveTo(p[0],p[1])
    for(let i=2;i<p.length;i+=2)c.lineTo(p[i],p[i+1])
    c.closePath()
    c.fill()
  }
  function arc(x,y,r,start,end,color=white,width=1.7){
    c.beginPath()
    c.arc(x,y,r,(start-90)*rad,(end-90)*rad)
    c.strokeStyle=color
    c.lineWidth=width
    c.stroke()
  }
  function tick(x,y,r,a,len,color=white,width=1.6){
    const u=Math.sin(a*rad),v=-Math.cos(a*rad)
    line(color,width,x+u*r,y+v*r,x+u*(r-len),y+v*(r-len))
  }
  function clip(x,y,w,h){
    c.save()
    c.beginPath()
    c.rect(x,y,w,h)
    c.clip()
  }
  const pen={c,label,box,line,shape,arc,tick,clip}
  brushes.set(c,pen)
  return pen
}

const segments={'0':'abcdef','1':'bc','2':'abdeg','3':'abcdg','4':'bcfg','5':'acdfg','6':'acdefg','7':'abc','8':'abcdefg','9':'abcdfg','-':'g','+':'gh',
  S:'acdfg',t:'defg',d:'bcdeg'}
export function digits(ctx,x,y,str,h,lit){
  const cell=.859*h
  ctx.fillStyle=lit?'#ffbf68':'#232122'
  ctx.shadowColor=lit?'#ff8b3180':'transparent'
  ctx.shadowBlur=lit?4:0
  for(let i=0;i<str.length;i++){
    ctx.save()
    ctx.translate(x+(i-(str.length-1)/2)*cell,y)
    ctx.scale(h,h)
    for(const [k,a,b,vertical] of [['a',0,-.47],['b',.293,-.235,1],['c',.293,.235,1],['d',0,.47],['e',-.293,.235,1],['f',-.293,-.235,1],['g',0,0],['h',0,0,1]]){
      if(!segments[str[i]]?.includes(k))continue
      ctx.save()
      ctx.translate(a,b)
      if(vertical)ctx.rotate(Math.PI*.5)
      const r=vertical?.205:.27
      ctx.beginPath()
      for(const [u,v] of [[-r,0],[-r+.054,-.057],[r-.054,-.057],[r,0],[r-.054,.057],[-r+.054,.057]])ctx.lineTo(u,v)
      ctx.fill()
      ctx.restore()
    }
    ctx.restore()
  }
  ctx.shadowBlur=0
  ctx.shadowColor='transparent'
}
