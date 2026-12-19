import * as T from 'three'

const landings=[312,146,238,363]

// Bake four discharge trees once. Red is the return stroke, green is the
// branching leader and blue carries scattered light along both paths.
export function leaders(){
  const page=document.createElement('canvas'),s=512
  page.width=page.height=s*2
  const pen=page.getContext('2d')
  pen.fillStyle='#000'
  pen.fillRect(0,0,page.width,page.height)
  let seed=8077
  const random=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)
  function fork(x,y,u,v,level,energy){
    const points=[[x,y]]
    function subdivide(a,b,c,d,depth){
      if(!depth){points.push([c,d]);return}
      // Offset across the channel, so even nearly horizontal forks kink.
      const bend=(random()+random()-1)*(.33-.015*depth)
      const mid=(a+c)*.5+(d-b)*bend
      const k=(b+d)*.5-(c-a)*bend
      subdivide(a,b,mid,k,depth-1)
      subdivide(mid,k,c,d,depth-1)
    }
    subdivide(x,y,u,v,[8,6,4][level])
    const count=[14,4,0][level]
    for(let i=0;i<count;i++){
      const index=Math.floor((.06+.81*(i+random())/count)*points.length)
      const [a,b]=points[index]
      const angle=Math.atan2(u-x,v-y)+(random()<.5?-1:1)*(.32+random()*1.04)
      const reach=Math.min((level?67:199)*(.18+random()**1.8),
        (angle>0?475-a:a-37)/Math.abs(Math.sin(angle)),(478-b)/Math.max(.05,Math.cos(angle)))
      if(reach>16)fork(a,b,a+Math.sin(angle)*reach,b+Math.cos(angle)*reach,level+1,
        energy*(.38+.53*random()))
    }
    pen.beginPath()
    for(const [a,b] of points)pen.lineTo(a,b)
    for(const [width,gain,color] of [[24,.065,'#00f'],[8,.22,'#00f'],[3.6,.38,'#00f'],[1.82,1,level?'#0f0':'#f00']]){
      const ink=pen.createLinearGradient(x,y,u,v)
      ink.addColorStop(0,level?color:color+'0')
      ink.addColorStop(.13,color)
      ink.addColorStop(level?.48:.87,level?color+'a':color)
      ink.addColorStop(1,color+'0')
      pen.lineWidth=width/(1+level*.38)
      pen.globalAlpha=gain*energy
      pen.strokeStyle=ink
      pen.stroke()
    }
  }
  pen.lineCap=pen.lineJoin='round'
  pen.globalCompositeOperation='lighter'
  for(let i=0;i<4;i++){
    pen.save()
    pen.translate(i%2*s,Math.floor(i*.5)*s)
    pen.beginPath();pen.rect(6,6,s-12,s-12);pen.clip()
    fork(256,28,landings[i],482,0,1)
    pen.restore()
  }
  const texture=new T.CanvasTexture(page)
  texture.flipY=false
  return texture
}

// Both the lightning atlas and the star chart use raw RGB, with mip
// levels for the scattered light. Put them on one texture because the
// clock shader already uses all 16 guaranteed fragment texture units.
export async function starChart(blob,map,signal){
  const image=await createImageBitmap(blob,{premultiplyAlpha:'none',colorSpaceConversion:'none'})
  try{
    signal.throwIfAborted()
    if(image.width!==1024||image.height!==768)throw Error('Invalid sky chart')
    const page=document.createElement('canvas')
    page.width=1024
    page.height=1792
    const pen=page.getContext('2d')
    pen.drawImage(map.image,0,0)
    pen.drawImage(image,0,1024)
    const texture=new T.CanvasTexture(page)
    texture.flipY=false
    return texture
  }finally{image.close()}
}

export function stormCell(report){
  const target=new T.Vector3(),bearing=new T.Vector3()
  const panel=document.getElementById('skyPanel')
  let age=0,next=2.1,number=0,offset=0
  return (dt,strength,motion,camera,uniforms)=>{
    const state=uniforms.climate.value
    state.w=0
    if(strength<.001){age=0;next=2.1;return}
    age+=dt
    if(age>next+.94){
      number++
      next=age+3.6+3.9*(.5+.5*Math.sin(52.62*number))
    }
    const t=age-next
    if(t<-.45)return
    if(t-dt<-.45){
      // Choose a distant cell once. Looking around during the strike must
      // not drag it with the lens. Avoid hiding it behind the fuselage.
      const portrait=camera.aspect<.87
      offset=(number%2?1:-1)*(portrait?.27:.676)+.087*Math.sin(35.56*number)
      let height=portrait?.665:.64
      let span=portrait?.65:.72
      if(panel&&!panel.hidden){
        const box=panel.getBoundingClientRect()
        if(box.left>innerWidth*.39){
          offset=-.611+.118*Math.sin(12.37+number*2.35)
        }else{
          height=Math.min(height,1-2*box.bottom/innerHeight-.095)
          span=.50
          offset=(camera.position.y>0?-1:1)*(.725+.092*Math.sin(number*3.13+.39))
        }
      }
      target.set(offset,height+.064*Math.sin(number),.55)
      target.unproject(camera).sub(camera.position).normalize()
      bearing.copy(target)
      if(Math.abs(bearing.z)>.999)bearing.x=.046
      uniforms.strike.value.copy(bearing).normalize()
      uniforms.leader.value=number%landings.length
      uniforms.discharge.value.z=landings[uniforms.leader.value]/512-.5
      const size=2*Math.min(1,camera.aspect)/camera.projectionMatrix.elements[5]
      uniforms.discharge.value.x=Math.min(.62,size*span*(1+.09*Math.sin(12.1*number)))
    }
    if(t>=0&&t<dt)report?.({strike:number,pan:offset})
    if(!motion)return
    // A soft precursor and one isolated discharge with a long afterglow.
    // No strobe train or change to the exposure of the entire canvas.
    uniforms.discharge.value.y=t
    const diffuse=Math.exp(-((t+.02)**2)*12)
    const stroke=Math.exp(-Math.abs(t)*(t<0?21:4.7))
    state.w=(.26*diffuse+.68*stroke)*strength
  }
}
