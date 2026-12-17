// Aircraft coordinates in metres, looking aft along +x. The galleys face
// each other across a narrow service aisle. Turn through it as we track
// from the ovens to First Class coffee at the port side.
export function servicePose(name,aspect,t,x=0,y=0){
  const u=t*(.63+.37*t*(3.-2.*t)),a=1-u
  const p=Math.min(1,Math.max(0,(1.48-aspect)/.84))
  const track=(w,x,y,z)=>a**3*w+3*a*u*(a*x+u*y)+u**3*z
  let eye,target,height,bank
  if(name==='galley'){
    const focus=Math.max(0,1-((u-.669)/.352)**2)
    const dolly=focus*focus*(1-p)
    eye=[track(18.957,18.565,18.219,18.871)+.163*dolly,track(.708,-.147,-.528,-1.032)-.172*dolly,track(9.334,9.53,9.29,9.422)]
    const f=Math.max(0,Math.min(1,(u-.354)/.267))
    const yaw=track(.491,1.129,1.214,1.034)+.760*f*f*(3.-2.*f)-.089*dolly
    target=[eye[0]-Math.cos(yaw),eye[1]-Math.sin(yaw),track(9.461,9.517,9.179,9.371)]
    bank=track(-.024,.169,-.15,.016)
    height=track(.883,1.078,1.142,.675)+p*(.634-.102*u)-.185*dolly
  }else{
    // Begin under the dome by the entry and arc along the dressing bench.
    // The final push brings the flowers and the mirror into the same plane.
    eye=[track(11.335,11.176,10.887,10.308),track(1.494,2.225,2.181,1.605),track(9.318,9.202,9.475,9.247)]
    target=[track(9.19,9.532,10.48,10.695),track(1.567,1.333,.996,1.036),track(8.756,8.697,8.971,9.101)]
    bank=track(.023,-.082,.054,-.021)
    height=track(1.386,1.185,1.003,.586)+p*(.711-.118*u)
  }
  eye[1]+=x*.016;eye[2]+=y*.016
  return {eye,target,bank,height:height*Math.min(1,2.14/aspect)}
}
