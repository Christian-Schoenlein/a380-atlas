import * as T from 'three'

// Light marabou collar. Curve each little plume individually in space,
// then resolve its paired barbs in the fragment shader.
export function boa(){
 let seed=3814
 const rand=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)
 const verts=[],st=[],shade=[],tri=[]
 const {cos,sin,PI}=Math
 const v=(x,y,z)=>new T.Vector3(x,y,z)
 for(let i=0;i<368;i++){
  const theta=rand()*2*PI,s=sin(theta),c=cos(theta)
  const out=v(s,0,c),right=v(c,0,-s)
  const long=i<48
  const side=Math.abs(s)
  const radius=.528+.117*rand()
  const origin=v(s*radius,1.108+.172*rand(),.384+c*radius)
  const rise=(rand()-.49)*1.92-.259*c+.18*side
  const length=(long?.413+.172*rand():.218+.291*rand())*(.694+.427*side)
  const width=length*(long?.121+.161*rand():.254+.149*rand())
  const dir=out.clone().multiplyScalar(.69+.26*rand()).addScaledVector(right,(rand()-.5)*1.33)
  dir.y=rise
  dir.normalize()
  const curve=v(0,(rand()-.57)*.57-.27*c,0).addScaledVector(right,.6*(rand()-.5))
  const across=v().crossVectors(dir,right).normalize()
  const angle=rand()*PI,twist=(rand()-.5)*1.86
  const base=shade.length,light=.823+rand()*.176
  const n=14
  for(let j=0;j<=n;j++){
   const t=j/n
   const middle=origin.clone().addScaledVector(dir,t*length).addScaledVector(curve,t*t*length)
   const w=right.clone().multiplyScalar(cos(angle+t*twist)).addScaledVector(across,sin(angle+t*twist)).normalize()
   for(const k of [-1,1]){
    verts.push(...middle.clone().addScaledVector(w,k*width).toArray())
    shade.push(light)
    st.push(k,t)
   }
   if(j<n){
    const l=base+2*j
    tri.push(l,l+1,l+2,l+1,l+3,l+2)
   }
  }
 }
 const g=new T.BufferGeometry()
 g.setAttribute('position',new T.Float32BufferAttribute(verts,3))
 g.setAttribute('uv',new T.Float32BufferAttribute(st,2))
 g.setAttribute('shade',new T.Float32BufferAttribute(shade,1))
 g.setIndex(tri)
 const material=new T.ShaderMaterial({transparent:true,side:T.DoubleSide,depthWrite:false,
  vertexShader:`
   attribute float shade;
   varying vec2 plume;
   varying float light;
   flat varying float seed;
   void main(){
    plume=uv;seed=shade;
    vec3 n=normalize(normalMatrix*vec3(position.x,position.y-1.11,position.z-.35));
    light=shade*(.902+.117*dot(n,normalize(vec3(-.72,.81,.21))));
    gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
   }`,
  fragmentShader:`
   varying vec2 plume;
   varying float light;
   flat varying float seed;
   float random(float v){return fract(sin(v*31.49)*17327.12);}
   void main(){
    float x=abs(plume.x),t=plume.y;
    float start=t-.418*pow(x,1.23);
    float unit=start*57.+.18*sin(14.*t+seed*31.);
    float k=random(floor(unit)+seed*7.);
    float width=(.66+.34*k)*smoothstep(-.051,.15,start)*(1.-smoothstep(.41,1.14,t));
    float barb=1.-smoothstep(width*.36,width+.001,x);
    float haze=1.-smoothstep(.04,.319,abs(fract(unit)-.5));
    float fibre=mix(haze,.39,smoothstep(.08,.38,fwidth(unit)));
    float shaft=(1.-smoothstep(.0,.049,x))*(1.-smoothstep(.6,1.,t));
    float alpha=(barb*(.31+.64*fibre)*(.66+.34*k)+.47*shaft)*smoothstep(.0,.17,t);
    vec3 c=mix(vec3(.631,.621,.636),vec3(1.,.996,.98),smoothstep(.03,.61,t));
    gl_FragColor=vec4(c*(light+.11),alpha*(1.-smoothstep(.88,1.,t)));
   }`
 })
 material.forceSinglePass=true
 return new T.Mesh(g,material)
}
