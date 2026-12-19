import * as T from 'three'
import ground from './coast-common.glsl'

// A single, low-cost mesh for the long spans and the Liberty Island
// silhouette. Survey coordinates are local metres, east / north / up.
// An extra metre or two on the main cables keeps them visible at altitude.
function structures(){
  const V=T.Vector3,positions=[],colors=[],normals=[],indices=[],lanes=[]
  let lane=null
  const axis=new V(0,0,1)
  function face(a,b,c,d,paint){
    const base=positions.length/3
    const n=b.clone().sub(a).cross(c.clone().sub(a)).normalize()
    for(const p of [a,b,c,d]){
      positions.push(p.x,p.y,p.z)
      normals.push(n.x,n.y,n.z)
      colors.push(...paint)
      if(lane)lanes.push(...lane(p))
      else lanes.push(0,0)
    }
    indices.push(base,base+1,base+2,base,base+2,base+3)
  }
  function beam(a,b,w,h,color){
    const v=b.clone().sub(a).normalize()
    const l=v.clone().cross(Math.abs(v.z)>.999?new V(0,1,0):axis).normalize()
    const u=l.clone().cross(v).normalize().multiplyScalar(-.5*h)
    l.multiplyScalar(.5*w)
    const p=(pt,i,j)=>pt.clone().addScaledVector(l,i).addScaledVector(u,j)
    const ends=q=>[p(q,-1,-1),p(q,1,-1),p(q,1,1),p(q,-1,1)]
    const from=ends(a),to=ends(b)
    face(from[0],from[3],from[2],from[1],color)
    face(...to,color)
    for(let i=0;i<4;i++){
      const j=(i+1)%4
      face(from[i],from[j],to[j],to[i],color)
    }
  }
  const lamp=[245,193,113,179],stone=[176,154,124,81],wire=[151,156,169,61]
  const steel=[101,124,139,49],line=[110,108,103,63],brake=[255,62,29,227]
  function span(x,y,a,length,width,high,deck,kind,left,right){
    const c=Math.cos(a),s=Math.sin(a)
    const at=(d,u,z)=>new V(x+d*c-u*s,y+d*s+u*c,z)
    const bar=(p,q,w,h,paint)=>beam(at(...p),at(...q),w,h,paint)
    const towers=kind==='stone'?stone:steel
    const side=length*.5
    const rise=deck+8
    for(const i of [-1,1]){
      const d=side*i
      bar([d,0,0],[d,0,8],width+15,24,stone)
      for(const k of [-1,1]){
        const u=(width/2+1)*k
        const w=kind==='stone'?8:6.4
        bar([d,u,0],[d,u,high],w,w+2,towers)
        bar([d,u,high],[d,u,high+3],3,3,brake)
        if(kind==='stone'){
          bar([d,0,0],[d,0,high-8],7,8,towers)
          bar([d,u,.75*high],[d,u*.5,high-8],4,6,towers)
          bar([d,u*.5,high-8],[d,0,.75*high],4,6,towers)
        }else{
          bar([d,u,deck+6],[d,-u,high-8],3.2,3.8,towers)
          bar([d,u,15],[d,-u,deck-4],3.3,4.2,towers)
        }
      }
      for(const z of [deck-4,high-6])
        bar([d,-width*.56,z],[d,width*.56,z],kind==='stone'?12:7,5,towers)
    }
    // Grade down to the road beyond each anchorage. The two inner
    // cantilevers share a level connection over Roosevelt Island.
    function height(d){
      const offset=Math.abs(d)-side
      if(offset<=0)return deck-3*(d/side)**2
      const length=d<0?left:right
      return length<0?deck-3:T.MathUtils.lerp(deck-3,1,T.MathUtils.smoothstep(offset,0,length))
    }
    function road(d,e){
      const z=height(d),v=height(e)
      lane=p=>[(p.x-x)*c+(p.y-y)*s,((p.y-y)*c-(p.x-x)*s)/width]
      bar([d,0,z],[e,0,v],width,5,line)
      lane=null
      for(const k of [-1,1]){
        const u=k*width*.49
        bar([d,u,z+3],[e,u,v+3],1.5,1.7,lamp)
      }
    }
    for(let j=0;j<12;j++)road((j/6-1)*side,((j+1)/6-1)*side)
    for(const i of [-1,1]){
      const run=i<0?left:right
      const count=Math.ceil(Math.abs(run)/54)
      const dist=j=>i*(side+Math.abs(run)*j/count)
      for(let j=0;j<count;j++){
        const d=dist(j),e=dist(j+1)
        road(d,e)
        if((j%2===1&&height(d)>4)||j===count-1){
          bar([d,0,0],[d,0,height(d)-1],8,width*.72,towers)
          bar([d,-width*.48,height(d)-3],[d,width*.48,height(d)-3],9,4,towers)
        }
      }
    }
    for(const k of [-1,1]){
      const u=width*.497*k
      const count=kind==='truss'?10:20
      const cable=kind==='truss'?t=>deck+11+(high-deck-14)*Math.abs(t)**1.39:
        t=>rise+(high-rise-3)*t*t
      for(let j=0;j<count;j++){
        const t=2*j/count-1,b=t+2/count
        const p=[t*side,u,cable(t)],q=[b*side,u,cable(b)]
        if(j>0)bar(p,[t*side,u,deck],1.24,1.24,wire)
        bar(p,q,kind==='truss'?4.2:2.4,2.4,wire)
        if(kind==='truss'||kind==='stone'&&Math.abs(t)>.63)
          bar(q,[t*side,u,deck],1.7,1.7,towers)
      }
      for(const i of [-1,1]){
        const run=i<0?left:right
        const ramp=Math.min(Math.abs(run)*.91,side*.91)
        const anchor=height(i*(side+ramp))
        const atRamp=t=>[i*(side+t*ramp),u,anchor+(high-3-anchor)*(1-t)**1.58]
        for(let j=0;j<7;j++)bar(atRamp(j/7),atRamp((j+1)/7),2.56,2.35,wire)
      }
    }
  }
  span(-201,-1388,-.789,486.3,26,84.3,45,'stone',691,197)
  span(305,-1255,-1.156,448.1,35,102.4,45,'steel',330,300)
  span(1820,-512,-.374,487.7,36,94.5,46,'steel',760,640)
  span(3049,4374,-.498,360,29,101,44,'truss',564,-59)
  span(3443,4160,-.498,300,29,99,44,'truss',-59,647)
  span(3283,14821,-.244,1067,36,184,69,'steel',544,558)

  // Concrete aprons and paired ventilation louvres on the three river
  // shafts. Leave the buildings themselves in their footprint surveys.
  for(const [x,y,a,l,w,h] of [[-1814,869,1.433,28,14,39],[-2823,1064,1.46,33,14,33],
    [-1532,-2927,1.067,36,26,33]]){
    const c=Math.cos(a),s=Math.sin(a)
    const p=(d,u,z)=>new V(x+d*c-u*s,y+d*s+u*c,z)
    for(const [z,b,d,ink] of [[1,5,19,steel],[4,2,13,stone],[h+1,2,2,wire]])
      beam(p(-(l+d)/2,0,z),p((l+d)/2,0,z),w+d,b,ink)
    for(const i of [-1,1]){
      const u=(w+1)*i/2
      for(let z=h-14;z<h-3;z+=4)beam(p(-l*.39,u,z),p(l*.39,u,z),1.9,2,steel)
      beam(p(l*.5,i*(w+6)/2,4),p(l*.5,i*(w+6)/2,9),1.85,1.85,brake)
    }
  }

  // The park, fort and pedestal occupy only a few pixels in the ordinary
  // view. A silhouette and the gold torch also hold up at full zoom.
  const liberty=(x,y,z)=>new V(-4264+x,-3299+y,z)
  const patina=[79,154,137,135],flame=[255,195,77,229],trim=[201,195,173,79]
  function ring(z,w,h,n=12,x=0,y=0,fold=0){
    return Array.from({length:n},(_,i)=>{
      const a=i*Math.PI*2/n+.279
      const r=i%2?1-fold:1
      return liberty(x+w*Math.cos(a)*r,y+h*Math.sin(a)*r,z)
    })
  }
  function stack(layers,color){
    const n=layers[0].length
    for(let j=1;j<layers.length;j++){
      const [a,b]=[layers[j-1],layers[j]]
      for(let i=0;i<n;i++){
        const e=(i+1)%n
        face(a[i],a[e],b[e],b[i],color)
      }
    }
    const top=layers.at(-1)
    for(let i=1;i<n-2;i+=2)face(top[0],top[i],top[i+1],top[i+2],color)
  }
  stack([ring(1,48,48,22,0,0,.34),ring(11,46,46,22,0,0,.34)],stone)
  stack([[10,25],[17,22],[21,20],[23,21],[25,17],[39,13],[41,15],[46,12],[48,12]]
    .map(([z,w])=>ring(z,w,w,4)),trim)
  stack([ring(47,8,7,24,0,0,.21),ring(60,5.7,5.1,24,.9,.4,.19),
    ring(70,5.1,3.4,24,0,0,.2),ring(73,5.9,3.3,24,-.7,.1,.15),
    ring(76,2.37,2.43,24),ring(80,2.7,2.8,24)],patina)
  const arm=(p,q,w,h,col=patina)=>beam(liberty(...p),liberty(...q),w,h,col)
  arm([-4,-2,72],[-6,-4,79],3.8,4)
  arm([-6,-4,78],[-6.3,-4.5,87],2.65,2.5)
  arm([4,1,71],[4,-3,67],4,4)
  arm([6,-4,65],[7,-2,72],2.3,5)
  stack([ring(79,2.65,2.51),ring(80.6,3,2.7),ring(81.67,1.65,1.33)],patina)
  for(let i=0;i<7;i++){
    const a=2*Math.PI*i/7
    arm([2*Math.cos(a),2*Math.sin(a),80],[5.3*Math.cos(a),5.3*Math.sin(a),81.5],.85,.85)
  }
  arm([-6.3,-4.5,86],[-6.3,-4.5,89],4.3,4.3)
  arm([-6.3,-4.5,89],[-6.7,-4.5,93],2.5,2.3,flame)
  const geometry=new T.BufferGeometry()
  geometry.setAttribute('position',new T.Float32BufferAttribute(positions,3))
  geometry.setAttribute('normal',new T.Float32BufferAttribute(normals,3))
  geometry.setAttribute('paint',new T.Uint8BufferAttribute(colors,4,true))
  geometry.setAttribute('lane',new T.Float32BufferAttribute(lanes,2))
  geometry.setIndex(indices)
  return geometry
}

export function landmarks(uniforms){
  const varyings=`
    varying vec3 ray,face,screen;
    varying vec2 km,road;
    varying vec4 pigment;
    uniform vec4 chart;
    uniform vec3 survey;
  `
  const geometry=structures()
  const material=new T.ShaderMaterial({
    uniforms,blending:T.CustomBlending,blendSrc:T.SrcAlphaFactor,blendDst:T.OneMinusSrcAlphaFactor,
    vertexShader:varyings+`
      attribute vec4 paint;
      attribute vec2 lane;
      void main(){
        pigment=paint;
        road=lane;
        km=position.xy*.001;
        mat2 bearing=mat2(chart.z,-chart.w,chart.w,chart.z);
        vec2 delta=bearing*(km-chart.xy);
        face=vec3(bearing*normal.xy,normal.z);
        ray=vec3(delta,position.z*.001-survey.x-dot(delta,delta)/12742.)-.001*cameraPosition;
        gl_Position=projectionMatrix*vec4(mat3(viewMatrix)*ray,1.);
        gl_Position.z=gl_Position.w-.002*max(2.4,survey.z);
        screen=gl_Position.xyw;
      }`,
    fragmentShader:`
      const float tau=6.28318530718;
      uniform sampler2D transport,bankView;
      uniform vec4 solar,climate,bank;
      uniform vec3 sun,skies,structures;
      uniform float time,dusk;
    `+ground+`
      varying vec3 ray,face,screen;
      varying vec2 km,road;
      varying vec4 pigment;
      void main(){
        vec3 d=normalize(ray);
        float mask=climate.x*approachWeight(km,d)*structures.x*(1.-dusk);
        mask*=pow(max(0.,1.-cumulus(d).g),1.79)*(1.-.81*skies.y);
        if(bank.z>.001)mask*=1.-texture2D(bankView,.5+.5*screen.xy/screen.z).a;
        float direct=max(0.,dot(face,sun));
        float light=smoothstep(-.046,.28,sun.z);
        vec3 day=pigment.rgb*(.61+.56*direct+.23*face.z)*(.53+.47*light);
        day*=mix(vec3(1.),vec3(1.09,.667,.536),solar.z);
        float fog=groundFog(length(ray));
        day=mix(day,groundHaze(),.54*fog);
        vec3 lamp=pigment.rgb*pigment.a*(1.34+.48*face.z);
        vec3 night=vec3(.024,.043,.074)+lamp*(1.42-.58*fog);
        vec3 color=mix(day+.42*lamp*(1.-light),night,climate.z);
        vec2 pixel=fwidth(road);
        // Two opposing streams of headlights. Integrate the repeating
        // pulses to their mean as they become smaller than one pixel.
        if(face.z>.87&&abs(road.y)>.001){
          float side=sign(road.y);
          float lane=1.-smoothstep(.07,.17+.5*pixel.y,abs(abs(road.y)-.23));
          float speed=side>0.?17.2:-14.8;
          float t=road.x-speed*time;
          float traffic=.5+.5*sin(t*.169+side+sin(t*.083));
          float dots=mix(pow(traffic,4.),.273,smoothstep(5.,29.,pixel.x));
          vec3 beam=side>0.?vec3(.997,.223,.072):vec3(.782,.854,1.);
          color+=beam*lane*(.094+.67*climate.z)*(.25+.81*dots)*min(1.,.59/max(.01,pixel.y));
        }
        gl_FragColor=vec4(color,mask);
      }`
  })
  const mesh=new T.Mesh(geometry,material)
  mesh.frustumCulled=mesh.visible=false
  mesh.name='East River bridges and Liberty Island'
  mesh.renderOrder=10002
  return mesh
}
