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
  const stems=[]
  // Fine streamers die out before the return stroke. Use an independent
  // random sequence so refining their shape never moves the main channels.
  function traces(){
    const saved=seed
    for(const [path,level,power] of stems){
      const count=level?3:18
      for(let j=0;j<count;j++){
        const origin=Math.floor((.094+.787*(j+random())/count)*path.length)
        let [x,y]=path[origin]
        const sign=random()<.5?1:-1
        const reach=(level?42:97)*(.23+.91*random())
        let angle=sign*(.39+1.31*random())
        const samples=18
        const x0=x,y0=y
        pen.beginPath()
        pen.moveTo(x,y)
        for(let i=0;i<samples;i++){
          angle+=.427*(random()-.5)
          const kink=angle+1.466*(random()-.5)
          const length=(.37+1.14*random())*reach/samples
          x+=Math.sin(kink)*length
          y+=Math.cos(kink)*length
          if(x<26||x>487||y<19||y>478)break
          pen.lineTo(x,y)
        }
        pen.lineWidth=.71+.43*random()
        pen.globalAlpha=power*(.264+.31*random())
        const beam=pen.createLinearGradient(x0,y0,x,y)
        beam.addColorStop(0,'#00ff55')
        beam.addColorStop(.59,'#00b642')
        beam.addColorStop(1,'#00ff5500')
        pen.strokeStyle=beam
        pen.stroke()
      }
    }
    seed=saved
    stems.length=0
  }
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
    if(level<2)stems.push([points,level,energy])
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
    traces()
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

// A window frame can entirely hide an off-centre strike, particularly
// after leaning in on a wide screen. Test the high cell and the channel
// through the pressure panes. Prefer darker gaps to the sunlit opening.
function place(camera,uniforms,sightline,x,y,span,panelOpen){
  const clear=sightline&&sightline(camera)
  const {data,width,height}=uniforms.anvil.value.image
  const p=new T.Vector3(),v=new T.Vector3()
  let best=Infinity,chosen=x
  const aim=new T.Vector3()
  const day=1-uniforms.climate.value.z
  const samples=panelOpen?[x,.66*x,.34*x]:[x,.69*x,.36*x,0,-.36*x,-.69*x,-x]
  for(const u of samples){
    for(const step of clear?[0,.144,.285]:[0]){
      p.set(u,y-step,.55).unproject(camera).sub(camera.position).normalize()
      let cost=Math.abs(x-u)+1.2*step
      if(clear){
        if(!clear(p))cost+=7
        const reach=span*Math.min(1,camera.aspect)*.52
        for(const [dx,dy] of [[-.31,0],[.31,0],[0,.68],[0,-.31]]){
          v.set(u+dx*reach/camera.aspect,y-step-dy*reach,.55)
          v.unproject(camera).sub(camera.position).normalize()
          if(!clear(v))cost+=.93
        }
      }
      if(day>.1&&data){
        const i=Math.min(width-1,Math.floor(width*(.5-Math.atan2(p.y,p.x)/(2*Math.PI))))
        const j=Math.min(height-1,Math.floor(height*Math.acos(p.z)/Math.PI))
        const luminance=data[4*(j*width+i)+1]/255
        cost+=day*2.18*T.MathUtils.smoothstep(luminance,.49,.93)
      }
      if(cost<best){
        best=cost
        chosen=u
        aim.copy(p)
      }
    }
  }
  if(Math.abs(aim.z)>.999)aim.x=.046
  uniforms.strike.value.copy(aim).normalize()
  return chosen
}

export function stormCell(report){
  const panel=document.getElementById('skyPanel')
  let age=0,next=2.1,number=0,offset=0
  return (dt,strength,motion,camera,uniforms,sightline)=>{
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
      offset=place(camera,uniforms,sightline,offset,height+.064*Math.sin(number),span,panel&&!panel.hidden)
      // Reflect alternating sets of cells, preserving the exit point.
      const k=number%landings.length
      const flip=Math.floor(number/landings.length)%2
      uniforms.leader.value=number%32
      uniforms.discharge.value.z=(landings[k]/512-.5)*(flip?-1:1)
      const size=2*Math.min(1,camera.aspect)/camera.projectionMatrix.elements[5]
      uniforms.discharge.value.x=Math.min(.62,size*span*(1+.09*Math.sin(12.1*number)))
    }
    if(!motion)return
    if(t>=0&&t<dt)report?.({strike:number,pan:offset})
    // A soft precursor and one isolated discharge with a long afterglow.
    // No strobe train or change to the exposure of the entire canvas.
    uniforms.discharge.value.y=t
    const diffuse=Math.exp(-((t+.02)**2)*12)
    const stroke=Math.exp(-Math.abs(t)*(t<0?21:4.7))
    state.w=(.26*diffuse+.68*stroke)*strength
  }
}
