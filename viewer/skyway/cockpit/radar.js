// Exhibit's synthetic radar returns. Use the same coordinates as the
// departure plot so a cell stays put as range or orientation changes.
// Paint only on demand and share one small tile across the ND modes.
const size=288
let tile,key
function hash(x,y){
  let h=Math.imul(x,0x1f1f1f1f)^Math.imul(y,0x51ed270b)
  h=Math.imul(h^h>>>15,0x85ebca6b)
  return ((h^h>>>13)>>>0)/4294967296
}
function noise(x,y){
  const u=Math.floor(x),v=Math.floor(y)
  let a=x-u,b=y-v
  a*=a*(3-2*a)
  b*=b*(3-2*b)
  return (hash(u,v)*(1-a)+hash(u+1,v)*a)*(1-b)+(hash(u,v+1)*(1-a)+hash(u+1,v+1)*a)*b
}
function ridges(x,y){
  const a=x*.073+y*.091,b=y*.032-x*.022
  const spine=1-2*Math.abs(.5-noise(a+noise(b,a),b))
  const base=noise(x*.015+16,y*.015)
  return .49*spine+.20*noise(a*4,b*5)+.1*noise(a*9,b*14)+.21*base
}
function returns(x,y){
  // Broken bands, broad soft halos, concentrated inner cells. Fixed
  // world-space grain prevents random flicker between display updates.
  const a=x*.083-y*.048,b=x*.036+y*.032
  const belt=noise(a+1.6*noise(b,a),b)
  const cell=noise(a*2+10,b*3)
  return .53*belt+.28*cell+.12*noise(a*5,b*7)+.07*noise(a*15,b*20)
}
function raster(span,weather){
  if(!tile){
    tile=document.createElement('canvas')
    tile.width=tile.height=size
  }
  const id=weather?-span:span
  if(id===key)return tile
  const c=tile.getContext('2d'),image=c.createImageData(size,size)
  const data=image.data,half=size/2
  for(let j=0;j<size;j++)for(let i=0;i<size;i++){
    const u=i-half,v=half-j,r=u*u+v*v
    if(r>half*half||r<29||weather&&v<Math.abs(u)*.23)continue
    const x=span*u/half,y=span*v/half
    const grain=hash(i+33,j+97)
    let color
    if(weather){
      const strength=returns(x,y)+.063*(grain-.5)
      if(strength<.538||grain<.075)continue
      color=strength<.585?0x057531:strength<.642?0x18cf46:strength<.701?0xf9be0e:0xf8212a
    }else{
      const elevation=ridges(x,y)
      if(elevation<.32||grain<.29)continue
      color=elevation<.55?0x025530:elevation<.69?0x15ad49:elevation<.77?0xc88012:0xf7cb17
    }
    const offset=(j*size+i)*4
    data[offset]=color>>>16
    data[offset+1]=color>>>8&255
    data[offset+2]=color&255
    data[offset+3]=weather?210:180
  }
  c.putImageData(image,0,0)
  key=id
  return tile
}

export function paintRadar(p,s,x,y,r,rotation){
  if(!s.layers.WX&&!s.layers.TERR)return
  const {c}=p
  c.save()
  c.translate(x,y)
  c.rotate(rotation)
  if(s.cruise)c.globalAlpha=.42
  c.imageSmoothingEnabled=false
  c.drawImage(raster(s.range,s.layers.WX),-r,-r,r*2,r*2)
  c.restore()
}
