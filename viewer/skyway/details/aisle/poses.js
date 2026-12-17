// The camera clears seat 69C, crosses the left aisle and slows above
// row 61 in front of the centre bulkhead. Coordinates in aircraft metres.
const ease=(t,a,b)=>{
  const u=Math.min(1,Math.max(0,(t-a)/(b-a)))
  return u*u*u*(10+u*(6*u-15))
}
const ramp=(t,a,b)=>{
  const u=Math.min(1,Math.max(0,(t-a)/(b-a)))
  return (b-a)*u*u*u*(1-.5*u)+Math.max(t-b,0)
}
export function aislePose(aspect,t,x=0,y=0){
  const narrow=Math.min(1,Math.max(0,(1.48-aspect)/1.02))
  const step=ease(t,-.023,.323),lift=ease(t,.047,.45)
  const run=ramp(t,.104,.44)-ramp(t,.721,1.018)
  const bankIn=ease(t,.515,.928),bankOut=ease(t,.657,1.048)
  const eye=[
     27.949+.109*step-11.53*run,
     -1.838+.548*step-.10*ease(t,.235,.545)+1.288*bankOut,
     6.285+.384*lift-.236*ease(t,.39,.682)+.219*ease(t,.61,.889)
  ]
  const offset=-.072-.154*ease(t,.055,.18)+.213*ease(t,.17,.425)-.032*ease(t,.34,.57)+.041*narrow*step
  const yaw=offset*(1-bankIn)+Math.atan2(-eye[1],eye[0]-20.515)*bankIn
  const pitch=-.119-.020*step-.078*lift+.159*ease(t,.376,.7)+.046*ease(t,.665,.939)
  const bank=.027-.15*ease(t,.04,.235)+.179*ease(t,.232,.525)-.164*ease(t,.524,.851)+.128*ease(t,.788,1.034)
  const height=.735+.305*step-.098*ease(t,.335,.68)-.073*ease(t,.731,1.08)+narrow*(1.487-.871*step+.704*bankOut)
  const target=[eye[0]-Math.cos(yaw),eye[1]+Math.sin(yaw),eye[2]+pitch]
  eye[1]+=x*.009;eye[2]+=y*.009
  return {eye,target,bank,height:height*Math.min(1,2.14/aspect)}
}
