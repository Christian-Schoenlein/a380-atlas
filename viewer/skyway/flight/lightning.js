import * as T from 'three'

// Four independently branched discharge channels. Paint only the path and
// halo here. The cloud volume, direction and timing are resolved in flight.
export function leaders(){
  const page=document.createElement('canvas'),s=512
  page.width=page.height=s*2
  const pen=page.getContext('2d')
  pen.fillStyle='#000'
  pen.fillRect(0,0,page.width,page.height)
  let seed=8077
  const random=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)
  function fork(x,y,u,v,level){
    const points=[[x,y]]
    function subdivide(a,b,c,d,depth){
      if(!depth){points.push([c,d]);return}
      const span=Math.hypot(c-a,d-b)
      const mid=(a+c)*.5+(random()-.5)*span*.42
      const k=(b+d)*.5+(random()-.5)*span*.21
      subdivide(a,b,mid,k,depth-1)
      subdivide(mid,k,c,d,depth-1)
    }
    subdivide(x,y,u,v,level===0?8:5)
    const l=pen.createLinearGradient(x,y,u,v)
    l.addColorStop(0,level?'#fff':'#fff0')
    l.addColorStop(.21,'#fff')
    l.addColorStop(.67,level?'#fff6':'#fff')
    l.addColorStop(1,'#fff0')
    pen.strokeStyle=l
    if(!level||level===1){
      for(let i=0;i<(level?2:11);i++){
        const [a,b]=points[Math.floor((.12+.55*random())*points.length)]
        const delta=(level?24:110)*(.45+.73*random())
        fork(a,b,a+(random()>.5?1:-1)*delta,b+delta*(.11+random()),level+1)
      }
    }
    pen.beginPath()
    for(const [a,b] of points)pen.lineTo(a,b)
    for(const [width,intensity] of [[15,.042],[4,.20],[1.37,1]]){
      pen.lineWidth=width/(1+level*.51)
      pen.globalAlpha=intensity/(1+level)
      pen.stroke()
    }
  }
  pen.lineCap=pen.lineJoin='round'
  pen.globalCompositeOperation='lighter'
  for(let i=0;i<4;i++){
    pen.save()
    pen.translate(i%2*s,Math.floor(i*.5)*s)
    pen.beginPath();pen.rect(6,6,s-12,s-12);pen.clip()
    fork(254+102*(random()-.5),72,224+126*(random()-.5),435,0)
    pen.restore()
  }
  const texture=new T.CanvasTexture(page)
  texture.flipY=false
  texture.minFilter=T.LinearFilter
  texture.generateMipmaps=false
  return texture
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
      offset=(number%2?-.62:.49)+.133*Math.sin(35.56*number)
      let height=camera.aspect<.87?.33:.54
      if(panel&&!panel.hidden){
        const box=panel.getBoundingClientRect()
        if(box.left>innerWidth*.39){
          offset=-.49+.175*Math.sin(12.37+number*2.35)
        }else{
          height=Math.min(height,1-2*box.bottom/innerHeight-.13)
          offset=(camera.position.y>0?-1:1)*(.59+.14*Math.sin(number*3.13+.39))
        }
      }
      target.set(offset,height+.064*Math.sin(number),.55)
      target.unproject(camera).sub(camera.position).normalize()
      bearing.copy(target)
      if(Math.abs(bearing.z)>.999)bearing.x=.046
      uniforms.strike.value.copy(bearing).normalize()
      uniforms.leader.value=number%4
    }
    if(t>=0&&t<dt)report?.({strike:number,pan:offset})
    if(!motion)return
    // A soft precursor and one isolated discharge with a long afterglow.
    // No strobe train or change to the exposure of the entire canvas.
    const diffuse=Math.exp(-((t+.07)**2)*14)
    const stroke=Math.exp(-Math.abs(t)*(t<0?33:6.7))
    state.w=(.26*diffuse+.68*stroke)*strength
  }
}
