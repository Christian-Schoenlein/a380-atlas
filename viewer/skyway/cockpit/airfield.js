import * as T from 'three'

// A fictional Frankfurt stand for the parked flight deck, in the aircraft's
// Z-up frame. The view looks down -X. Keep the existing twilight sky, sun
// and film response. The scenery needs no extra probes or shadow renders.
const tau=2*Math.PI
const stacks=[[-33,-39],[-31,-39],[-62,-11],[-64,-11],[-58,-27],[-57,69]]
const bus=[-59,37]
const masts=[[-69,-37,11.9],[-75,-17,9.25],[-74,32,12.4],[-49,78,15.1],[-40,-79,14.4]]
const gates=[17,49,74,95]
// Shift the non-intersecting background into a shallower depth interval.
// The flight deck's 6 mm near clip would otherwise cause z-fighting on
// the gate details at ~100 m. Scale XYZ together to preserve perspective.
const depthScale='.31'
// Nose position, yaw and apparent size of the parked short-haul jets.
const aircraft=[[-94,-12,-1.03,.96,0x21395e],[-86,13.87,.29,.88,0x142954],[-84,70,.06,.91,0x934846]]
const end=`
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
`
const haze=`
  vec3 air(vec3 rgb,vec3 p){
    vec2 delta=p.xy-cameraPosition.xy;
    float d=length(delta);
    float glow=pow(max(0.,dot(delta/max(.1,d),vec2(-.824,-.567))),12.);
    float veil=smoothstep(0.,190.,d);
    return mix(rgb,vec3(.52,.46,.475)+glow*vec3(.57,.33,.19),.19*veil);
  }
`

// Project low sunlight and contact shadows onto a small apron light map.
// The baggage train has its own moving shadow in the surface shader.
function shelter(){
  const canvas=document.createElement('canvas')
  canvas.width=canvas.height=1024
  const g=canvas.getContext('2d',{alpha:false})
  g.fillStyle='white'
  g.fillRect(0,0,1024,1024)
  g.setTransform(5,0,0,5,706,512)
  const shape=(points,colour)=>{
    g.fillStyle=colour
    g.beginPath()
    for(const p of points)g.lineTo(...p)
    g.closePath()
    g.fill()
  }
  function shade(x,y,l,w,h,z=0){
    const a=x-l/2+z*4,b=a+l,c=y-w/2+z*2.7,d=c+w,u=h*4,v=h*2.7
    shape([[a,c],[b,c],[b+u,c+v],[b+u,d+v],[a+u,d+v],[a,d]],'#a2b9de')
    if(z===0){
      g.fillStyle='#414969'
      g.fillRect(a-.15,c-.15,l+.3,w+.3)
    }
  }
  shade(-106,55,17,89,10)
  shade(-127,-8,3.8,4.9,3.07)
  shade(-127,-8,1.8,1.8,12.5)
  for(const [x,y,h] of masts)shade(x,y,.23,.23,h)
  for(const y of gates){
    shade(-91,y,15,2.6,2.7,4.1)
    shade(-82,y,1.9,2.5,4)
    shade(-82,y,4,3.8,3.3,3.9)
  }
  for(const [x,y] of stacks)shade(x,y-2.85,1.62,8.2,1.89)
  shade(...bus,2.77,12.58,3.3)
  for(const [x,y,a,size] of aircraft){
    g.save()
    g.translate(x,y)
    g.scale(size,size)
    g.rotate(a)
    const dx=4*Math.cos(a)+2.7*Math.sin(a),dy=2.7*Math.cos(a)-4*Math.sin(a)
    const shadow=(path,z)=>shape(path.map(([x,y])=>[x+dx*z,y+dy*z]),'#92a8ce')
    for(const s of [-1,1]){
      shadow([[11,0],[20.1,s*16],[21.4,s*16],[18,0]],3.4)
      shadow([[26,0],[33,s*5.7],[34,s*5.7],[31,0]],4.29)
      shape([[9,s*1.5],[21,s*2],[27,s*.6],[12,0]],'#8195b9')
    }
    shadow([[0,0],[4,-2],[26,-2],[35,0],[26,2],[4,2]],3.6)
    shape([[25+dx*4,dy*4],[32+dx*11,dy*11],[34+dx*11,dy*11],[33+dx*4,dy*4]],'#a2b9de')
    for(const [u,v] of [[4.8,0],[15,3.2],[15,-3.2]])shade(u,v,.85,.77,1.8)
    g.restore()
  }
  // Keep the outside of the projected map clean when the view wraps around.
  g.resetTransform()
  g.strokeStyle='white'
  g.lineWidth=8
  g.strokeRect(0,0,1024,1024)
  const texture=new T.CanvasTexture(canvas)
  texture.flipY=false
  return texture
}

// A single filtered noise channel, shared by the glaze and weathering of
// each slab. All line widths are in metres, with a pixel footprint at range.
function concrete(random,uniforms){
  const values=new Uint8Array(128*128)
  for(let i=0;i<values.length;i++)values[i]=random()*256
  const grain=new T.DataTexture(values,128,128,T.RedFormat)
  grain.generateMipmaps=true
  grain.wrapS=grain.wrapT=T.RepeatWrapping
  grain.magFilter=T.LinearFilter
  grain.minFilter=T.LinearMipmapLinearFilter
  grain.needsUpdate=true
  const ground=new T.Mesh(new T.PlaneGeometry(372,372),new T.ShaderMaterial({
    uniforms:{...uniforms,grain:{value:grain},shade:{value:shelter()}},
    vertexShader:`
      varying vec3 site;
      void main(){
        site=position;
        gl_Position=projectionMatrix*vec4((modelViewMatrix*vec4(position,1.)).xyz*${depthScale},1.);
      }`,
    fragmentShader:haze+`
      uniform sampler2D grain,shade;
      uniform float lamp,warning,traffic,nav;
      varying vec3 site;
      float line(float d,float w){
        float px=max(.0001,fwidth(d));
        return clamp((d+w)/px+.5,0.,1.)-clamp((d-w)/px+.5,0.,1.);
      }
      void main(){
        vec2 p=site.xy;
        float x=p.x,y=p.y;
        vec2 q=(p+vec2(.57,2.1))/6.125;
        float lot=textureLod(grain,(floor(q)+.5)/128.,0.).r;
        vec2 seam=(fract(q+.5)-.5)*6.125;
        vec2 footprint=fwidth(p);
        vec2 gap=clamp((seam+.013)/footprint+.5,0.,1.)-clamp((seam-.013)/footprint+.5,0.,1.);
        float dirt=texture2D(grain,p/87.).r-.5;
        float sand=texture2D(grain,p/14.).r-.5;
        float concrete=.89+.22*lot+.19*dirt+.21*sand-.74*max(gap.x,gap.y);
        float lane=x+46.;
        float road=1.-smoothstep(4.05,4.35,abs(lane));
        vec3 c=mix(vec3(.154,.15,.152)*concrete,vec3(.056,.067,.083),road);
        float paint=.92+.13*sand+.16*dirt;
        vec3 white=vec3(.76,.727,.67)*paint;
        float border=line(abs(lane)-3.98,.09);
        border+=line(lane,.075)*step(1.7,mod(y,4.2));
        border+=line(x+22.1,.07)*step(1.,mod(y,2.2));
        c=mix(c,white,min(border,1.));
        c=mix(c,vec3(.48,.079,.04)*paint,max(line(abs(y)-39.,.105),line(x+25.8,.10)));
        float lead=length(vec2(min(x+55.,0.),min(y-17.,0.)))-17.;
        if(y>17.)lead=x+72.;
        c=mix(c,vec3(.04,.04,.05),line(lead,.185));
        c=mix(c,vec3(.87,.487,.043)*paint,line(lead,.103));
        float verge=smoothstep(110.,110.7,abs(y));
        c=mix(c,vec3(.052,.085,.064)*(.9+.13*sand+.25*dirt),verge);
        vec3 v=normalize(site-cameraPosition);
        float solar=pow(max(0.,dot(v.xy,vec2(-.824,-.567))),18.);
        float marks=abs(abs(lane-1.42)-.64);
        c*=1.-.26*line(marks,.14)*paint;
        vec3 shadeColour=texture2D(shade,(p*5.+vec2(706.,512.))/1024.).rgb;
        c+=vec3(.88,.43,.183)*(.34+.36*dirt+.17*sand)*solar;
        c+=vec3(.06,.046,.054)*smoothstep(12.,165.,length(p));
        c*=shadeColour*shadeColour;
        vec2 skid=vec2(lane-1.42,(y-traffic+2.6)*.24);
        float under=length(max(abs(vec2(lane-1.42,y-traffic+4.))-vec2(.72,5.55),0.));
        c*=1.-.78*(1.-smoothstep(.03,.61,under));
        c*=1.-vec3(.47,.37,.22)*(1.-smoothstep(.88,1.4,length((skid-vec2(3.9,-.35))*vec2(.23,.66))));
        float beams=length(vec2((x+44.)*.39,abs(y)-9.));
        c+=lamp*vec3(.47,.37,.229)*(1.-smoothstep(1.,13.,beams));
        c+=warning*vec3(.11,.005,.002)*(1.-smoothstep(0.,64.,length(p)));
        float side=length(vec2((x-28.)*.56,abs(y)-45.));
        c+=nav*(y<0.?vec3(.032,.0,.0):vec3(.0,.022,.006))*(1.-smoothstep(0.,23.,side));
        gl_FragColor=vec4(air(c,site),1.);
    `+end+`}`
  }))
  ground.name='Apron · concrete, lead-in and service road'
  return ground
}

// Batch the metalwork and the moving tug separately. Vertex colours bake
// the warm western light and the cool underside of the terminal overhang.
function scenery(material){
  const positions=[],colours=[],rgb=new T.Color()
  function quad(a,b,c,d,hex,k=1,bottom=1){
    positions.push(...a,...b,...c,...d)
    rgb.setHex(hex).multiplyScalar(k)
    for(let i=0;i<4;i++){
      const n=i<2?bottom:1
      colours.push(rgb.r*n,rgb.g*n,rgb.b*n)
    }
  }
  function box(x,y,z,l,w,h,tint,k=1){
    const a=x-l/2,b=x+l/2,c=y-w/2,d=y+w/2,e=z+h
    const base=[[b,c,z],[b,d,z],[a,d,z],[a,c,z]]
    const top=base.map(([x,y])=>[x,y,e])
    for(let i=0;i<4;i++){
      const j=(i+1)%4
      quad(base[i],base[j],top[j],top[i],tint,k*[.67,.82,1.14,1.28][i],.79)
    }
    quad(...top,tint,1.25*k)
  }
  function drum(x,y,z,r,h,R,hex,n=12){
    const edge=(i,r,z)=>[x+r*Math.cos(i*tau/n),y+r*Math.sin(i*tau/n),z]
    for(let i=0;i<n;i++){
      const light=.84-.37*Math.cos((i+.5)*tau/n-.45)
      quad(edge(i,r,z),edge(i+1,r,z),edge(i+1,R,z+h),edge(i,R,z+h),hex,light,.79)
    }
  }
  // A pair seen from the apron, with a bright hub on the near side.
  function wheels(x,y,r,width){
    const edge=(j,w,R=r)=>[x+w,y+R*Math.cos(tau*j/10),r+R*Math.sin(tau*j/10)]
    for(let i=0;i<10;i++){
      const a=width/2
      quad(edge(i,-a),edge(i+1,-a),edge(i+1,a),edge(i,a),0x171c23)
      quad(edge(i,a),edge(i+1,a),edge(i+1,a,r*.45),edge(i,a,r*.45),0x242631)
    }
    for(let i=1;i<9;i+=2)quad(...[0,i,i+1,i+2].map(j=>edge(j,width/2,r*.45)),0x8190a0)
  }
  function mesh(name){
    const g=new T.BufferGeometry(),indices=[]
    for(let i=0;i<positions.length/3;i+=4)indices.push(i,i+1,i+2,i,i+2,i+3)
    g.setIndex(indices)
    g.setAttribute('position',new T.Float32BufferAttribute(positions,3))
    g.setAttribute('color',new T.Float32BufferAttribute(colours,3))
    const result=new T.Mesh(g,material)
    result.name=name
    return result
  }
  return {box,quad,drum,wheels,mesh}
}

// The virtual distance is compressed behind the ramp. Three separate
// contours stand in for the wooded Taunus hills, treeline and perimeter.
function skyline(m,random){
  const {quad,box}=m
  for(let i=0;i<3;i++){
    const r=[174,163,156][i],n=i===2?960:420
    let a,b
    for(let j=0;j<=n;j++){
      const u=j*tau/n,t=u+4*i
      const x=-r*Math.cos(u),y=r*Math.sin(u)
      const h=[11.6,8.48,5.6][i]+Math.sin(t*5)*1.6+Math.sin(t*15)*.64+Math.sin(t*51)*.31+random()*(i===2?1.15:.57)
      const c=[x,y,-1],d=[x,y,h]
      if(j)quad(a,c,d,b,[0xc5c1ca,0x9596a0,0x50615f][i],1.18,.85)
      a=c;b=d
    }
  }
  for(let i=0;i<21;i++){
    const y=3.38*i-114,x=-93-random()*11
    const h=3+random()*5+(i===5||i===12||i===14?random()*9:0)
    const w=1.3+random()*3.2
    box(x,y,0,4.35,w,h,i%2?0x778497:0x9ca5b0)
    for(let z=3;z<h-.18;z+=.74){
      const a=x+2.21,b=y-w*.45,c=y+w*.45
      quad([a,b,z],[a,c,z],[a,c,z+.39],[a,b,z+.39],0x384554)
      quad([x-2,b+w*.96,z],[a,b+w*.96,z],[a,b+w*.96,z+.39],[x-2,b+w*.96,z+.39],0x465063)
    }
    box(x+.25,y+.11,h,1.91,w*.6,i%4===0?1.12:.45,0x768094)
    if(i===5||i===14)box(x,y,h,.09,.09,2.1,0x646570)
  }
  // The perimeter fence and hangars break up the skyline at the low sun.
  box(-84,-95,0,.33,91,2.84,0x646e75)
  for(let i=0;i<27;i++)box(-83.75,-50-i*3.4,0,.12,.15,3.31,0x727888)
  for(const [x,y,w,z] of [[-126,-67,22,6],[-128,-48,14,5],[-136,-19,20,6],[-138,2,21,5.2],[-135,34,41,7]]){
    box(x,y,0,10,w,z,0xabb3bf)
    box(x+5.06,y,0,.2,w*.81,z*.77,0x778696)
    box(x+5.24,y,z*.45,.18,w*.8,.58,0x384551)
    box(x+4,y,z,5,w+.94,.41,0x737882)
    for(let i=-1;i<2;i++)box(x+1.6,y+i*w*.33,z,.91,1.55,.59,0x9099a4)
    for(let i=-3;i<4;i++)box(x+5.37,y+i*w*.114,0,.17,.13,z*.77,0x86909b)
  }
}

function tower(m,glow){
  const {drum,box}=m
  const x=-127,y=-8
  box(x,y,0,3.8,4.9,3.07,0x8491a2)
  drum(x,y,0,.99,11.8,.82,0xd1c9bd)
  box(x+.88,y,2,.19,.61,10.6,0x47546a)
  for(const [z,r,h,R,c] of [
    [11.36,.93,.92,1.89,0x57616f],[12.28,1.89,.31,1.97,0xe6e1d6],
    [12.59,1.95,.58,1.95,0x494e5b],[13.17,2.23,.17,2.23,0xe6ddce],
    [13.34,1.66,1.37,2.35,0x35506a],[14.71,2.53,.28,2.53,0xdbd6c6],
    [15,1.3,.44,1.02,0xa3a9ad],[15.44,.68,.31,.52,0xcacacc]
  ])drum(x,y,z,r,h,R,c,16)
  for(let i=0;i<11;i++){
    const a=tau*i/11
    box(x+Math.cos(a),y+Math.sin(a),15,.062,.062,i===0?2.16:.51+i%3*.45,0x454954)
  }
  glow(x+1,y,17.2,.9,0xff4630,1)
  glow(x+1.78,y-.83,12.77,1.15,0xffc48d)
}

function pier(m,glow,random){
  const {box,quad}=m
  const x=-98,y0=11,span=89
  box(x-8.8,y0+span/2,0,16.9,span,11.2,0xa1a3a5)
  box(x-.2,y0+span/2,.01,.41,span,3.43,0x363d4d)
  box(x+.26,y0+span/2,3.44,2.5,span+.18,.53,0x838991)
  // Two stories of mullioned glazing and a deep roof overhang.
  for(let j=0;j<68;j++){
    const y=y0+j*1.3
    for(let level=0;level<2;level++){
      const z=4+level*3.1,lit=random()>.79
      const tint=lit?(j%2?0xd4b284:0xc0ad9a):(j%3?0x54687e:0x5c7589)
      quad([x,y,z],[x,y+1.3,z],[x,y+1.3,z+3.1],[x,y,z+3.1],tint,.65+.75*random(),.21)
      if(lit)quad([x+.09,y,z+2.32],[x+.09,y+1.22,z+2.32],[x+.09,y+1.22,z+2.46],[x+.09,y,z+2.46],0xffca8e,1.94)
    }
    const w=j%4 ? .06 : .17
    quad([x+.08,y,3.9],[x+.08,y+w,3.9],[x+.08,y+w,10.25],[x+.08,y,10.25],0xc1bcb9)
    if(j%8===0){
      box(x+1.8,y,.05,.41,.42,10.4,0xbeb9b0)
      box(x+.66,y,10.43,6.58,.29,.45,0x64696d)
      glow(x+1.93,y,9.78,.74,0xffd5a5)
    }
  }
  for(const h of [6.9,9.92])box(x+.08,y0+span/2,h,.21,span,.29,0x687687)
  for(const h of [4.85,8.34])box(x+.115,y0+span/2,h,.12,span,.095,0x333d4b)
  box(x-.48,y0+span/2,10.13,7.88,span+1.8,.45,0x4c5563)
  box(x-.35,y0+span/2,10.61,8.11,span+2.2,.69,0xbfc6cf)
  for(let i=0;i<23;i++){
    const y=y0+.7+4*i
    box(x-.5,y,11.27,8,.27,.11,0x6c707a)
    if(i%3===0)box(x-2,y,11.29,1.21,3.5,random()*.52+.32,0xadada7)
  }
  // Passenger bridges, their bellows and the illuminated gate numbers.
  for(const [gate,y] of gates.entries()){
    const h=4.1
    box(x+8,y,h,15,2.6,2.68,0xabb6bf)
    box(x+8,y+1.33,h+.87,14.9,.12,.87,0x3e5366)
    box(x+8,y-1.33,h+.87,14.9,.12,.87,0x3e5366)
    box(x+8,y,h+2.59,16,2.83,.24,0xd1cfca)
    box(x+16,y,0,1.1,1.38,h,0x485564)
    box(x+16,y,0,1.47,2.35,.67,0x303743)
    box(x+16,y,h-.4,3.82,3.4,3.31,0xc4c4bf)
    box(x+16.3,y-1.75,h-.32,2.79,.32,3.1,0x2d3740)
    for(let i=0;i<6;i++)box(x+15.2+i*.47,y-1.91,h-.29,.17,.08,3.08,0x475361)
    box(x+17.96,y,h+.87,.19,2.34,1.05,0x465d74)
    glow(x+18,y+1.31,h+.13,.59,0xfea150)
    box(x+1,y+2,7.7,.28,2.03,1.33,0x1e2d4d)
    for(const [digit,bits] of [0x66,[0x06,0x5b,0x4f,0x66][gate]].entries()){
      const segments=[[0,2],[1,1],[1,-1],[0,-2],[-1,-1],[-1,1],[0,0]]
      for(const [j,[u,v]] of segments.entries()){
        if(!(bits&(1<<j)))continue
        const a=x+1.2,b=y+1.63+digit*.74+u*.2,c=8.36+v*.204
        const w=u ? .045 : .21,h=u ? .21 : .045
        quad([a,b-w,c-h],[a,b+w,c-h],[a,b+w,c+h],[a,b-w,c+h],0xffc763,1.97)
      }
    }
  }
}

function airliner(m,x,y,yaw,size,navy){
  const c=Math.cos(yaw)*size,b=Math.sin(yaw)*size
  const local=(u,v,h)=>[x+u*c-v*b,y+u*b+v*c,h*size]
  const surface=(a,b,c,d,hex,k=1,shade=1)=>m.quad(local(...a),local(...b),local(...c),local(...d),hex,k,shade)
  // Ring lofts, including the nacelle lip and recessed core.
  function loft(y0,profile,n=16){
    for(let i=0;i<n;i++){
      const section=([x,z,r],j)=>[x,y0+r*Math.cos(j*tau/n),z+r*Math.sin(j*tau/n)]
      const top=Math.sin((i+.5)*tau/n)
      const light=.67+.48*top+.19*top*top
      for(let j=1;j<profile.length;j++){
        const a=profile[j-1],d=profile[j]
        surface(section(a,i),section(d,i),section(d,i+1),section(a,i+1),d[3]||0xfbfafa,light)
      }
    }
  }
  loft(0,[[0,3.04,.04],[.58,3.12,.85],[1.67,3.26,1.29],[2.38,3.44,1.5],[4.5,3.62,1.85],
    [6.8,3.63,1.88],[24,3.63,1.88],[26.5,3.71,1.8],[29,3.93,1.47,navy],[31.8,4.27,.91,navy],[34.6,4.44,.2,navy]])
  for(const s of [-1,1]){
    const profile=(a,b,c,d,h,k=1,v=1)=>surface(...[a,b,c,d].map(([x,y,z])=>[x,y*s,z]),h,k,v)
    profile([1.62,.12,3.99],[1.93,1.18,3.94],[2.45,1.28,4.4],[2.26,.12,4.59],0x293d53)
    profile([2.02,1.26,3.94],[3.46,1.62,4.03],[3.36,1.49,4.55],[2.53,1.32,4.41],0x283544)
    for(let j=0;j<29;j++){
      const f=6.2+j*.657
      profile([f,1.92,4.04],[f+.26,1.92,4.04],[f+.27,1.82,4.38],[f,1.82,4.38],0x283953)
    }
    for(const f of [4.78,24.98]){
      profile([f,1.87,3.02],[f+.89,1.87,3.02],[f+.88,1.67,4.69],[f,1.67,4.69],0x90979d)
      profile([f+.06,1.92,3.08],[f+.82,1.92,3.08],[f+.82,1.72,4.62],[f+.06,1.72,4.62],0xc6c7cb)
    }
    // Wing, fence, pylon, engine, tailplane and fin.
    profile([11,1,2.52],[18.54,1,2.67],[21.4,16,3.66],[20.1,16,3.76],0x98a6bb,1.28,.53)
    profile([11,1,2.48],[20.1,16,3.74],[20.19,16,3.89],[11.27,1,2.91],0xb8c3ce)
    profile([20.15,16,3.63],[21.42,16,3.58],[21.44,16.3,4.82],[20.95,16.3,4.85],navy)
    profile([10.95,5.91,2.44],[14.5,5.91,2.49],[14.6,5.91,3.29],[11.47,5.91,3.04],0x656e77)
    loft(5.94*s,[[10.61,1.66,0],[10.23,1.66,.97,0x141d2a],[10.33,1.66,1.15,0xc0c5c6],
      [10.81,1.66,1.22],[12.68,1.69,1.18],[13.62,1.72,.96],[13.59,1.68,.7,0x272c36],[14.93,1.71,.56,0x646371],[15.34,1.71,.02,0x36333b]],12)
    profile([27.42,.8,4.54],[31.7,.64,4.57],[33.4,6.1,5.84],[32.2,6.1,5.86],0xa6acb8)
    profile([24.62,.34,4.67],[31.7,.24,4.69],[32.99,.09,11.46],[31.11,.09,11.4],navy,1.24,.77)
    profile([27.5,.36,7.53],[32.21,.27,7.87],[32.35,.24,8.35],[28.2,.29,8.16],0xb7c5d5)
  }
  for(const [u,v] of [[4.8,0],[15,3.2],[15,-3.2]]){
    const [a,d]=local(u,v,0)
    m.wheels(a,d,.42,.78)
    m.box(a,d,.71,.24,.25,1.97,0x505664)
    m.box(a,d,1.82,.38,.27,.87,0x7d8593)
  }
}

function pole(m,glow,x,y,h){
  m.drum(x,y,0,.17,h,.074,0x596573,6)
  m.box(x,y,h-.44,.38,2.52,.47,0x404551)
  for(const a of [-.98,-.31,.31,.98]){
    m.box(x+.2,y+a,h-.38,.044,.52,.33,0xe8c790,4.2)
    glow(x+.26,y+a,h-.23,.73,0xffcb85)
  }
  glow(x,y,h+.12,.51,0xed492d,1)
}

// Low approach lights and red-and-white equipment huts seen through the
// two side windows. Keep the centre clear of bright or distracting colour.
function perimeter(m,glow){
  const {box,drum}=m
  for(const s of [-1,1]){
    for(let i=0;i<18;i++){
      const x=-53+i*6,y=s*109
      box(x,y,0,.32,.32,.31,0x353942)
      glow(x,y,.37,.77,0x468fff)
    }
    const x=s*13,y=s*121
    box(x,y,0,8.52,4.07,2.77,0xd1c2b9)
    box(x,y,2.79,8.81,4.19,.25,0x6a7280)
    for(let i=0;i<6;i++)box(x+(i-2.5)*1.42,y,i%2*1.39,1.42,4.16,1.385,0x8c342e)
    for(let i=0;i<5;i++)drum(x+3,y,3+i*1.83,.24,1.84,.22,i%2?0xc1bab1:0x822f2b,6)
    glow(x+3,y,12.35,.83,0xff4630,1)
    box(x-36,y+6*s,0,16.3,4.39,2.3,0x737f87)
    for(let i=-1;i<=1;i++){
      const a=x-36+i*5.2
      drum(a,y,0,2.3,4.12,2.3,0xb7bdc0)
      drum(a,y,4.12,2.3,.22,.11,0xd1d4d7)
    }
  }
}

function carts(m,x,y){
  const {box}=m
  for(let i=0;i<3;i++){
    const a=y-i*2.83
    for(const s of [-1,1])m.wheels(x,a+s*.72,.227,1.48)
    box(x,a,.36,1.56,2.51,.18,0x252731)
    box(x,a+1.4,.36,.078,.49,.09,0x303445)
    box(x,a,.54,1.49,2.21,1.39,0xc5c8ca)
    box(x+.75,a,.61,.06,2.08,1.26,0x464e5f)
    for(const t of [-1,0,1])box(x+.8,a+t*.58,.64,.03,.045,1.19,0x7b8896)
    box(x+.8,a,.51,.1,2.15,.087,0xd99042)
    box(x,a,1.94,1.54,2.28,.074,0xc4c6bf)
  }
}

function shuttle(m,x,y){
  const {box,wheels}=m
  for(const a of [-3.88,4.2])wheels(x,y+a,.49,2.79)
  box(x,y,.44,2.68,12.41,.84,0xbdc8cb)
  box(x,y,1.28,2.69,12.43,1.58,0x263953)
  box(x,y,2.86,2.76,12.48,.24,0xb7c4c9)
  box(x,y-2.8,3.10,1.93,3.1,.26,0x939fa1)
  box(x,y,.91,2.76,12.52,.25,0x294a84)
  for(let i=-4;i<=4;i++)box(x+1.36,y+i*1.35,1.25,.04,.16,1.61,0x495462)
  for(const h of [-5.47,0,5.47]){
    box(x+1.39,y+h,.37,.11,1.18,2.65,0x172b3b)
    box(x+1.47,y+h,.4,.05,.058,2.57,0x919ba7)
  }
  for(const s of [-1,1])box(x+s*1.07,y-6.25,.77,.27,.12,.17,0xffd695,2.84)
}

function tractor(m){
  const x=-44.58
  const {box}=m
  carts(m,x,-3.18)
  for(const s of [-1,1])m.wheels(x,s,.33,1.69)
  box(x,0,.37,1.5,3.57,.79,0xdbd6c9)
  box(x,.49,1.11,1.42,1.66,1.04,0x28384b)
  box(x,.5,2.14,1.58,1.81,.12,0xe2ddd1)
  for(const i of [-1,1]){
    box(x,.5+i*.78,1.1,1.47,.081,1.13,0xeee9d9)
    box(x+i*.58,1.78,.74,.19,.09,.16,0xffdb9e,6)
  }
  box(x+.78,-1.49,.62,.042,.4,.27,0xd57819)
  box(x+.78,.41,.8,.046,1.27,.11,0x184477)
  box(x,.12,2.24,.23,.23,.18,0xff8c18,3)
}

// A lens halo has a finite size in the image even if the lamp is far
// smaller than a pixel. Extinguish it behind structures and cockpit trim.
function lights(){
  const p=[],t=[],c=[],i=[],idx=[]
  function glow(x,y,z,r,hex,pulse=0){
    const rgb=new T.Color(hex),base=p.length/3
    for(const [u,v] of [[-1,-1],[1,-1],[1,1],[-1,1]]){
      p.push(x,y,z);t.push(u*r,v*r);c.push(...rgb.toArray());i.push(pulse)
    }
    idx.push(base,base+1,base+2,base,base+2,base+3)
  }
  function finish(uniforms){
    const g=new T.BufferGeometry()
    g.setIndex(idx)
    for(const [id,arr,count] of [['position',p,3],['offset',t,2],['pulse',i,1],['color',c,3]])
      g.setAttribute(id,new T.Float32BufferAttribute(arr,count))
    const material=new T.ShaderMaterial({
      uniforms,vertexColors:true,transparent:true,blending:T.CustomBlending,depthWrite:false,
      blendSrc:T.OneFactor,blendDst:T.OneFactor,
      blendSrcAlpha:T.ZeroFactor,blendDstAlpha:T.OneFactor,
      vertexShader:`
        uniform float traffic,seconds;
        attribute vec2 offset;
        attribute float pulse;
        varying vec3 tint;
        varying vec2 uv0;
        void main(){
          vec3 point=position;
          float d=1.;
          if(pulse==1.)d=.05+.95*pow(max(0.,cos(seconds*5.)),8.);
          if(pulse==2.){
            point.y+=traffic;
            d=.06+.94*pow(max(0.,cos(seconds*11.)),4.);
          }
          vec4 mv=modelViewMatrix*vec4(point,1.);
          mv.xy+=offset;
          tint=color*d;
          uv0=sign(offset);
          gl_Position=projectionMatrix*vec4(mv.xyz*${depthScale},1.);
        }`,
      fragmentShader:`
        varying vec3 tint;
        varying vec2 uv0;
        void main(){
          float r=dot(uv0,uv0);
          gl_FragColor=vec4(tint*(2.1*exp(-r*36.)+.25*exp(-r*5.)),1.);
        }`
    })
    const lamps=new T.Mesh(g,material)
    lamps.renderOrder=-2
    lamps.name='Ramp fixtures'
    return lamps
  }
  return {glow,finish}
}

export function airfield(){
  const group=new T.Group()
  group.name='Frankfurt · stand'
  let seed=381
  const random=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)
  const uniforms={lamp:{value:0},warning:{value:0},seconds:{value:0},traffic:{value:0},nav:{value:0}}
  const floor=concrete(random,uniforms)
  const material=new T.ShaderMaterial({
    vertexColors:true,side:T.DoubleSide,
    vertexShader:haze+`
      varying vec3 tint;
      void main(){
        vec4 p=modelMatrix*vec4(position,1.);
        tint=air(color*vec3(.57,.66,.82),p.xyz);
        gl_Position=projectionMatrix*vec4((viewMatrix*p).xyz*${depthScale},1.);
      }`,
    fragmentShader:`
      varying vec3 tint;
      void main(){
        gl_FragColor=vec4(tint,1.);
      `+end+`}`
  })
  const staticField=scenery(material),motor=scenery(material)
  const {glow,finish}=lights()
  skyline(staticField,random)
  tower(staticField,glow)
  pier(staticField,glow,random)
  perimeter(staticField,glow)
  for(const xy of masts)pole(staticField,glow,...xy)
  for(const [x,y] of stacks)carts(staticField,x,y)
  shuttle(staticField,...bus)
  for(const pose of aircraft)airliner(staticField,...pose)
  tractor(motor)
  glow(-44.58,.12,2.5,1.08,0xff8b10,2)
  const tug=motor.mesh('Baggage tug')
  group.add(floor,staticField.mesh('Terminal, tower and wooded ridge'),tug,finish(uniforms))
  function update(s){
    const t=s.time
    uniforms.seconds.value=t
    // Both ends of the route are behind the tree line.
    uniforms.traffic.value=tug.position.y=(t*4.3+156)%340-170
    uniforms.lamp.value=+!!(s.power&&s.landing)
    uniforms.nav.value=+!!(s.power&&s.nav)
    uniforms.warning.value=s.power&&s.beacon?Math.pow(Math.max(0,Math.cos(t*5.3)),12):0
  }
  function dispose(){
    group.removeFromParent()
    floor.material.uniforms.grain.value.dispose()
    floor.material.uniforms.shade.value.dispose()
    for(const m of new Set(group.children.map(o=>o.material)))m.dispose()
    for(const child of group.children)child.geometry.dispose()
    group.clear()
  }
  return {group,update,dispose}
}
