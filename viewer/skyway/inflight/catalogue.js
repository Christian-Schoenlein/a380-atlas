import {line,cranePath} from './panel.js'

// The zoomed controls can be portrait on a phone. Keep the hardware's
// landscape proportions, using the actual sorted rows and decoded covers.
export function catalogue(c,view,state,t,rows,drawCover){
  c.save()
  const ink='#071c36'
  const fill=(color,x,y,w,h)=>{c.fillStyle=color;c.fillRect(x,y,w,h)}
  function gradient(x,y,u,v,a,b){
    const g=c.createLinearGradient(x,y,u,v)
    g.addColorStop(0,a)
    g.addColorStop(1,b)
    return g
  }
  function text(s,x,y,size,color=ink,align='left',weight=500){
    c.fillStyle=color
    c.font=weight+' '+size+'px "Helvetica Neue",Arial,sans-serif'
    c.textAlign=align
    c.fillText(s,x,y)
    return c.measureText(s).width
  }
  function mark(key,x,y,size=16,color='white'){
    c.save()
    c.translate(x-size/2,y-size/2)
    c.scale(size/24,size/24)
    c.strokeStyle=color
    c.lineWidth=key==='pause'?4:1.75
    c.stroke(new Path2D(line[key]))
    c.restore()
  }
  c.textBaseline='middle'
  c.lineCap=c.lineJoin='round'
  c.imageSmoothingQuality='high'
  fill(gradient(0,0,0,52,'#0d2241','#061934'),0,0,768,52)
  c.save()
  c.translate(35,26)
  c.scale(.124,.124)
  c.beginPath()
  c.arc(0,0,97,0,2*Math.PI)
  c.lineWidth=7
  c.strokeStyle=c.fillStyle='white'
  c.stroke()
  c.fill(new Path2D(cranePath))
  c.restore()
  text('Lufthansa',53,27,18,'white','left',700)
  const rule='#adc0d625'
  ;['home','info','language','off'].forEach((key,i)=>{
    const x=418+100*i
    fill(rule,x-50,0,1,52)
    mark(key,x,18)
    text(t(key),x,36,10.5,'white','center')
  })
  fill(gradient(0,52,0,392,'#112544','#061731'),0,392,768,40)
  const icons=['prev','play','next','list',null,null,'clock','brightness','volume']
  const centers=[24,72,120,168,294,498,628,684,740]
  for(const [i,x] of centers.entries()){
    if(i)fill(rule,(i<4?x-24:i<6?x-102:x-28),392,1,40)
    if(icons[i]){
      const key=i===1&&rows.some(r=>r.playing)?'pause':i===8&&!state.volume?'mute':icons[i]
      mark(key,x,412)
    }else{
      const width=text(t(i===4?'myMusic':'myVideos'),x+10,413,11,'white','center')
      mark(i===4?'music':'movies',x-4-width/2,412,14)
    }
  }

  fill(gradient(0,52,768,392,'#fbfcff','#e2e8f0'),0,52,768,340)
  text(t(view),26,82,20,ink,'left',700)
  const close=text(t('close'),742,81,12.5,ink,'right',700)
  mark('close',729-close,81,15,ink)
  const films=view==='movies'
  if(films){
    for(const [i,label] of ['genre','order'].entries()){
      const x=26+359*i
      fill(i?'#d7e0ec':'#ffb900',x,110,357,39)
      text(t(label)+'   ·   '+t(i?state.sort:state.filter),x+12,130,12.4,ink,'left',700)
      mark('down',x+340,130,13,ink)
    }
  }
  const top=films?154:110,height=films?48:88,cover=films?40:74
  const offset=Math.max(0,rows.length*height-(382-top))*(state.scroll||0)
  c.beginPath()
  c.rect(26,top,716,382-top)
  c.clip()
  for(const [i,row] of rows.entries()){
    const y=top+i*height-offset,mid=y+height/2
    if(row.playing)fill('#dde7f4',26,y,716,height)
    fill('#0c264b24',26,y+height-1,716,1)
    if(row.image.complete&&row.image.naturalWidth)drawCover(c,row.image,28,mid-cover/2,74,cover)
    text(row.title,114,mid-7,films?15.6:18,ink,'left',700)
    const w=text(row.info,114,mid+11,11.2,'#263951','left',700)
    fill('#3b4e6580',122+w,mid+5,1,9)
    text(row.duration,131+w,mid+11,11.2,'#263951','left',700)
    mark(row.playing?'pause':'play',722,mid,17,ink)
  }
  c.restore()
  // The emissive glass goes through the cabin's exposure and tone map.
  // Leave headroom for the pale page, especially after mip filtering.
  fill('#06182d2a',0,0,768,432)
}
