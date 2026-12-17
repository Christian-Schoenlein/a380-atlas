import * as T from 'three'

const {sin,cos,PI}=Math
const TAU=2*PI
// Cubic cross-sections of a blow-moulded toy. Use a single continuous
// wall from the rounded foot, up the breast and neck, to the crown.
const mould=[
 [0,.001,.001,0],[.005,.577,.725,0],[.035,.728,.916,.02],
 [.135,.828,1.04,.02],[.293,.879,1.10,.018],[.503,.876,1.114,.01],
 [.72,.817,1.045,.003],[.89,.717,.937,.022],[1.016,.587,.76,.101],
 [1.106,.478,.54,.245],[1.166,.444,.446,.379],
 [1.239,.491,.493,.425],[1.367,.559,.565,.438],
 [1.53,.601,.608,.436],[1.691,.59,.594,.427],
 [1.842,.555,.548,.403],[1.995,.498,.487,.374],
 [2.128,.374,.389,.353],[2.219,.237,.246,.349],
 [2.26,.105,.111,.345],[2.268,0,0,.343]
]
function blend(rows,u){
 const j=Math.min(rows.length-2,Math.floor(u)),v=u-j
 const a=rows[Math.max(0,j-1)],b=rows[j],c=rows[j+1],d=rows[Math.min(j+2,rows.length-1)]
 return b.map((val,i)=>val+.5*v*(c[i]-a[i]+v*(2*a[i]-5*val+4*c[i]-d[i]+v*(3*(val-c[i])+d[i]-a[i]))))
}

export function sculpt(){
 const positions=[],indices=[],finish=[]
 // Close the seam with shared indices to keep the highlights continuous.
 function loft(material,rows,point,sides=48,substeps=4){
  const first=finish.length,last=(rows.length-1)*substeps
  for(let i=0;i<=last;i++){
   const section=blend(rows,i/substeps)
   for(let j=0;j<sides;j++){
    const angle=TAU*j/sides
    positions.push(...point(section,sin(angle),cos(angle),i/last))
    finish.push(material)
    if(i===last)continue
    const a=first+i*sides+j,b=first+i*sides+(j+1)%sides
    indices.push(a,b,a+sides,b,b+sides,a+sides)
   }
  }
 }
 loft(0,mould,([y,w,r,z],s,c)=>{
  const tail=Math.max(0,-c)**5*Math.exp(-((y-.908)**2)/.047)
  const belly=1+.088*Math.max(0,-c)*Math.max(0,1-y)
  return [s*w*belly,y+.27*tail,z+r*c-.356*tail]
 },96,5)
 // Carved wings follow the bulge of the body before narrowing to a tip.
 for(const side of [-1,1]){
  const wing=[
   [-1.017,.371,.929,.001,.001],[-.936,.456,.883,.063,.071],
   [-.789,.568,.791,.115,.121],[-.618,.661,.719,.147,.165],
   [-.396,.762,.646,.144,.219],[-.148,.798,.586,.143,.255],
   [.06,.806,.564,.128,.249],[.26,.785,.541,.102,.193],
   [.433,.727,.546,.064,.109],[.508,.679,.554,.001,.001]
  ]
  loft(1,wing,([z,x,y,w,r],s,c)=>{
   const roll=c*r
   return [side*(x+.238*roll-.66*roll*roll)+s*w,y-roll,z]
  })
 }
 // A softly pinched smile. Two closed gold lobes share a thin dark return.
 const beak=[
 // depth, width, centre, upper lip, lower lip, swept corners
  [.823,.144,1.452,.059,.074,.006],[.881,.322,1.443,.145,.096,.016],
  [.948,.39,1.441,.183,.118,.008],[1.018,.359,1.442,.159,.119,.003],
  [1.104,.314,1.456,.121,.113,-.012],[1.207,.287,1.477,.11,.105,-.023],
  [1.296,.265,1.51,.115,.105,-.03],[1.359,.208,1.527,.097,.083,-.022],
  [1.406,.12,1.534,.06,.053,-.011],[1.424,.003,1.535,.002,.001,0]
 ]
 for(const lobe of [1,-1,0])loft(lobe===0?3:2,beak,([z,w,y,top,bot,sweep],s,c,u)=>{
  const f=lobe>0?top*1.234:bot*1.16
  const gap=lobe===0?.010*Math.sin(u*PI):0
  const height=lobe===0?-c*gap:lobe*(f*Math.max(0,-lobe*c)+.003)
  const smile=.036*s*s-.028*u-.02*Math.sin(PI*u)
  return [w*s*(lobe===0?.982:lobe<0?.966:1),y+height+.18*sweep*s*s+smile*(1-u*u),.85+(z-.85)*.879-(lobe===-1?.012:lobe===0?.005:0)]
 },56,4)
 // Eyes and pearl surrounds are seated directly on the curved head.
 for(const side of [-1,1]){
  for(const [code,w,h,depth] of [[4,.101,.132,.007],[5,.057,.073,.015]]){
   const rings=Array.from({length:10},(_,i)=>[Math.cos(i*PI/18),Math.sin(i*PI/18)])
   loft(code,rings,([radius,bulge],s,c)=>{
    const y=1.741+radius*h*c+(code===4?.014:0)
    const u=14+(y-1.691)/.151
    const [,width,r,z]=blend(mould,u)
    const azimuth=side*.49+s*w*radius/width
    const d=depth*bulge+(code===5?.009:.0002)
    return [(width+d)*sin(azimuth),y,(r+d)*cos(azimuth)+z]
   },40,1)
  }
 }
 // Three little crown feathers pressed into the same pearl rubber.
 for(const i of [-1,0,1])loft(1,[
  [.30,.001,.002],[.395,.031,.019],[.494,.052,.026],[.568,.05,.024],[.634,.001,.001]
 ],([z,w,h],s,c,u)=>{
  const x=i*(.114-.052*u)+.038*sin(PI*u)+s*w
  return [x,2.264-1.06*(x*x+(z-.333)**2)-h*c*1.52+.013*sin(PI*u),z-.025*i]
 },24,3)
 const g=new T.BufferGeometry()
 g.setAttribute('position',new T.Float32BufferAttribute(positions,3))
 g.setAttribute('finish',new T.Float32BufferAttribute(finish,1))
 g.setIndex(indices);g.computeVertexNormals()
 return g
}
