import {tile} from './airfield-mesh.js'

// An original short-haul twin, modelled in metres from the tip of its nose.
// Use the same local coordinate frame to populate all four stands.
export function airliner(m,x,y,yaw,size,livery){
  const co=Math.cos(yaw),si=Math.sin(yaw),tau=2*Math.PI
  const rotate=(a,b,h)=>[a*co-b*si,a*si+b*co,h]
  const local=(u,v,h)=>[x+size*(u*co-v*si),y+size*(u*si+v*co),h*size]
  const panel=(a,b,c,d,hex,k=1,uv,gloss=.35,normals)=>
    m.quad(local(...a),local(...b),local(...c),local(...d),hex,k,1,uv,gloss,normals)
  const rod=(a,b,w,hex,n)=>m.rod(local(...a),local(...b),w*size,hex,n)

  // Analytic smooth normals keep a soft reflected horizon all the way
  // around the pressure shell, even where the tailcone rises and tapers.
  function loft(y0,profile,segments,map){
    let prev
    for(const [j,[a,z,r,tint=0xffffff]] of profile.entries()){
      const first=profile[Math.max(0,j-1)],last=profile[Math.min(j+1,profile.length-1)]
      const row=[]
      for(let i=0;i<=segments;i++){
        const t=i*tau/segments,c=Math.cos(t),s=Math.sin(t)
        const slope=(first[2]-last[2]+s*(first[1]-last[1]))/Math.max(.01,last[0]-first[0])
        const n=1/Math.hypot(slope,1)
        const pt={at:[a,y0+r*c,z+r*s],normal:rotate(slope*n,c*n,s*n),uv:map?.(a,Math.asin(s))}
        row.push(pt)
        if(i&&prev){
          const q=[prev[i-1],row[i-1],pt,prev[i]]
          panel(...q.map(v=>v.at),tint,1,map?q.map(v=>v.uv):undefined,.59,q.map(v=>v.normal))
        }
      }
      prev=row
    }
  }
  loft(0,[
    [0,3.01,.003],[.06,3.015,.29],[.21,3.025,.58],[.44,3.06,.87],[.88,3.12,1.14],
    [1.32,3.19,1.36],[1.68,3.24,1.43],[2.5,3.48,1.65],[3.3,3.61,1.81],[4.3,3.69,1.914],
    [5.8,3.72,1.96],[23,3.72,1.96],[26.2,3.728,1.947],[28.1,3.79,1.87],
    [30.5,4.027,1.53],[32.5,4.23,1.12],[34.54,4.38,.66],[35.8,4.43,.39],[36.3,4.44,.27]
  ],32,(u,t)=>[u*56,176-104*t])
  loft(0,[[36.21,4.44,.31],[36.37,4.44,.25,0x959ea7],[36.4,4.44,.19,0x4c5260],[36.41,4.44,0,0x1c2736]],16)
  for(const u of [7.23,22.15,26.61])
    panel([u,0,5.51],[u+.31,0,5.5],[u+.28,0,5.86],[u+.18,0,5.86],0xa8b5bd)
  loft(0,[[11,5.45,.02],[11.68,5.45,.28],[12.35,5.45,.31],[13.17,5.45,.01]],8)
  for(const s of [-1,1]){
    const f=(a,b,c,d,hex,k,uv,gloss)=>panel(...[a,b,c,d].map(([u,v,z])=>[u,s*v,z]),hex,k,uv,gloss)
    // An airfoil section sweeps through the inboard fairing, aileron
    // and upturned tip. The trailing edge is a distinct, darker material.
    function wing(sections){
      let prev
      for(const [y,x,z,chord,thick] of sections){
        const edge=[[0,0],[.04,.35],[.27,.55],[.73,.19],[.77,.17],[1,-.09],[1,-.17],[.17,-.41],[.03,-.21],[0,0]]
        const finish=[0xbac7cc,0xd3dadf,0xafbcc9,0x637386,0xa1adba,0x707787,0x949eac,0x8996a3,0xb7bdc2]
        const row=edge.map(([a,b])=>[x+a*chord,y,z+b*thick])
        if(prev)for(let i=0;i<finish.length;i++)
          f(prev[i],row[i],row[i+1],prev[i+1],finish[i],1,undefined,.4)
        prev=row
      }
    }
    wing([[1.1,11,2.52,8.15,.85],[5.8,13.55,2.81,5.73,.62],[12,17.1,3.45,3.09,.39],
      [16.4,19.84,4.02,1.71,.19],[16.98,20.36,4.11,1.42,.13]])
    f([20.34,16.98,4.08],[21.8,16.98,4.08],[22.19,17.48,5.92],[21.75,17.48,5.92],livery)
    f([20.33,16.96,4.07],[20.41,16.97,4.07],[21.8,17.47,5.92],[21.74,17.47,5.92],0xdde2df)
    for(const [a,b,z] of [[17.1,4.96,2.43],[18.38,8.48,2.85],[19.4,12.41,3.27]])
      loft(b*s,[[a-.9,z+.17,.04],[a,z,.21],[a+.98,z,.15],[a+1.71,z+.042,.01]],8)
    wing([[.46,28.27,4.59,4.52,.42],[3.87,31.16,5.17,2.47,.28],[6.62,33.18,5.6,1.23,.11]])
    f([23.55,.18,5.51],[28.8,.26,5.38],[28.5,.21,6.12],[26.31,.2,5.67],0x293f5d)
    f([26.64,.27,5.62],[33.03,.22,4.84],[34.13,.087,11.87],[31.78,.089,11.88],0xffffff,1,tile(6,676,306,806),.5)
    if(s===1){
      panel([26.63,.27,5.62],[26.63,-.27,5.62],[31.78,-.089,11.88],[31.78,.089,11.88],0x416182)
      panel([33.03,.22,4.84],[33.03,-.22,4.84],[34.13,-.087,11.87],[34.13,.087,11.87],0x193454)
    }

    // Pylon, spun intake, recessed fan, acoustic liner and exhaust lip.
    const ey=5.94*s
    for(const r of [-.21,.21])
      f([10.95,5.94+r,2.42],[15.81,5.94+r,2.58],[14.93,5.94+r,3.26],[11.55,5.94+r,3.07],0x8795a7)
    f([11.55,5.73,3.07],[14.93,5.73,3.26],[14.93,6.15,3.26],[11.55,6.15,3.07],0xc6cece)
    loft(ey,[[10.63,1.68,0],[10.63,1.68,1.07,0x111924],[10.67,1.68,1.09,0x474f56]],20)
    for(let i=0;i<18;i++){
      const blade=(a,r)=>[10.57,ey+r*Math.cos(a*tau/18),1.68+r*Math.sin(a*tau/18)]
      panel(blade(i,.11),blade(i+.35,.11),blade(i+1,1.06),blade(i+.6,1.06),0x445363)
    }
    loft(ey,[[10.06,1.68,.005],[10.23,1.68,.15,0x363941],[10.57,1.68,.24,0x242934]],12)
    loft(ey,[[10.18,1.68,1],[10.22,1.68,.99,0x87939c],[10.7,1.68,1.04,0x38414f]],24)
    loft(ey,[[10.115,1.68,1.078],[10.17,1.68,1.164,0xcbd6dc],[10.33,1.68,1.21,0xc7d4da]],24)
    loft(ey,[[10.32,1.68,1.21],[10.91,1.68,1.26],[12.46,1.68,1.19],[13.3,1.68,1.048],[13.71,1.68,.99]],
      24,(u,t)=>[322+(u-10.32)*73,742-42*t])
    loft(ey,[[13.71,1.68,.99],[13.75,1.68,.94,0x86909b],[13.77,1.68,.68,0x172230],
      [14.2,1.68,.676,0x666873],[14.71,1.68,.583,0x6d696a],[14.8,1.68,.59,0x888990],
      [14.84,1.68,.385,0x1e222b],[15.4,1.68,.18,0x4a4b52],[15.5,1.68,.02,0x33343b]],20)
  }
  // Twin tyres, brake recesses, polished struts and angled side braces.
  for(const [u,v,r] of [[4.83,0,.37],[16.48,3.55,.575],[16.48,-3.55,.575]]){
    const base=2.57
    rod([u,v,r],[u,v,base],.175,0x6b737a,6)
    rod([u,v,r+.35],[u,v,base],.269,0x969da4,6)
    rod([u,v,.92],[u-.87,v*.66,base],.126,0x505664)
    rod([u,v,.92],[u+.82,v,base],.11,0x747982)
    for(const s of [-1,1]){
      const wheel=(i,t,b)=>[u+r*t*Math.cos(i*tau/12),v+s*r*b,r+r*t*Math.sin(i*tau/12)]
      for(let i=0;i<12;i++){
        panel(wheel(i,1,.12),wheel(i+1,1,.12),wheel(i+1,1,.61),wheel(i,1,.61),0x161b23)
        panel(wheel(i,1,.61),wheel(i+1,1,.61),wheel(i+1,.49,.69),wheel(i,.49,.69),0x252932)
        panel(wheel(i,.49,.69),wheel(i+1,.49,.69),wheel(i+1,.20,.64),wheel(i,.20,.64),0x9ca5aa)
      }
    }
  }
}
