import {BufferAttribute,Vector3} from 'three'

// Dimensions in the brewer's own millimetres. Both stations use the same
// stainless shell, a recessed fill port under the nozzle and a captive foot.
const steel=209,polish=192,resin=199,rubber=189,hot=191,aluminium=183
const axis=238
const profiles=[]
function flask(detail){
  const position=[],normal=[],finish=[],access=[],index=[]
  const sides=detail?64:16
  const p=new Vector3(),q=new Vector3(),n=new Vector3()
  function vertex(v,n,mat,light){
    const value=light*Math.min(1,Math.max(.13,.5+(axis-v.y)*.009))
    position.push(.001*v.x,.001*v.y,.001*v.z)
    normal.push(Math.round(127*n.x),Math.round(127*n.y),Math.round(127*n.z))
    access.push(Math.round(value*255),Math.round(value*211))
    return finish.push(mat)-1
  }
  // Section tangents are averaged at equal weight, even across a narrow
  // rolled edge. Share the vertices at the seam, including the end caps.
  function skin(mat,light,count,profile,point){
    const rows=profile.map(row=>Array.from({length:count},(_,i)=>point(row,i*2*Math.PI/count)))
    let last
    for(const [j,row] of rows.entries()){
      const cap=row[0].equals(row[count>>1]),adjacent=rows[j?j-1:1]
      const ring=[]
      for(let i=0;i<count;i++){
        if(cap&&i){ring.push(ring[0]);continue}
        const v=row[i],around=cap?adjacent:row
        p.subVectors(around[(i+1)%count],around[(i+count-1)%count])
        q.set(0,0,0)
        if(j)q.subVectors(v,adjacent[i]).normalize()
        if(j+1<rows.length)q.add(n.subVectors(rows[j+1][i],v).normalize())
        n.crossVectors(p,q).normalize()
        ring.push(vertex(v,n,mat,light))
      }
      if(last)for(let i=0;i<count;i++){
        const k=(i+1)%count
        if(last[i]!==last[k])index.push(last[i],last[k],ring[k])
        if(ring[i]!==ring[k])index.push(last[i],ring[k],ring[i])
      }
      last=ring
    }
  }
  const turn=(mat,light,full,small)=>skin(mat,light,sides,detail?full:small,
    ([z,r],a)=>new Vector3(Math.cos(a)*r,axis+Math.sin(a)*r,z))

  // Non-slip foot and the polished rolled joint beneath the vacuum jacket.
  turn(rubber,.49,[[251,0],[251,57],[251.6,60],[253,62.2],[255,63.4],[258,63.8],
    [264,63.8],[266,63.3],[267,62],[267,59]],[[247,0],[247,59],[254,63.6],[267,63.6],[267,59]])
  if(detail)turn(polish,.53,[[264.8,63.5],[265,63.9],[266.3,63.9],[266.7,63.4]])
  turn(steel,.91,[[264,60],[267,61.2],[270,61.5],[283,61.9],[311,61.9],[340,61.45],
    [361,60.9],[373,60.3],[380,59.55],[386,58.4],[391,56.9],[395,55.25],[399,53.05],
    [403,50.4],[407,47.15],[411,43.2],[415,38.5],[417,37.6],[422,37.6]],
    [[264,61],[299,62],[367,60.8],[384,59],[398,54],[416,38],[422,37]])
  turn(resin,.83,[[415.8,37],[416.2,39.7],[417.4,41],[419.4,41.45],[430,41.45],
    [431.4,41],[432,39.3],[432,36]],[[416,37],[418,41],[432,41],[432,36]])
  if(detail)turn(polish,.85,[[417.8,41],[418.1,41.7],[420.1,41.7],[420.5,41.2]])
  turn(rubber,.92,[[431,38],[432.75,38],[433.2,41],[434,42.4],[435.5,43],[440.5,43],
    [443,42.6],[445,41.4],[447,39],[450,33.6],[452.9,26],[453.5,23],[453.5,19],
    [452,17.2],[449,16],[442,16]],[[430,38],[435,43],[444,42],[453,26],[453,16],[442,16]])
  turn(resin,.18,[[443,16],[442,0]],[[443,16],[442,0]])
  if(detail)turn(resin,1,[[436,42.9],[436.5,43.3],[438,43.3],[438.4,42.8]])

  // Elliptical sections normal to a bent centreline. Each section gives
  // reach, height, two radii and the pitch of the outlet or grip.
  function sweep(mat,light,bearing,sections,steps=20,offset=0){
    const c=Math.cos(bearing),s=Math.sin(bearing)
    skin(mat,light,detail?steps:8,sections,([u,z,r,w,tilt],a)=>{
      const b=tilt*Math.PI/180
      const x=u+Math.cos(b)*r*Math.cos(a),y=offset+w*Math.sin(a)
      return new Vector3(c*x-s*y,axis+s*x+c*y,z-Math.sin(b)*r*Math.cos(a))
    })
  }
  const spout=-2.73
  sweep(steel,.92,spout,detail?[
    [31,417,15,16,70],[43,421,14.4,15,67],[50,424,13,14,60],[56,428,12,13,51],
    [61,433,11,12.5,40],[65,439,10,12,30],[68,445,9.3,11.8,22],[70,452,9.7,12.8,18]
  ]:[[31,416,15,16,65],[56,428,12,13,51],[66,441,10,12,28],[70,452,10,13,18]],24)
  sweep(polish,1,spout,detail?[
    [69.8,451.4,9.6,12.6,18],[70,452,10,13,18],[70.3,453,10.4,13.4,18],
    [70.5,453.6,10.1,13.1,18],[70.6,453.8,9.4,12.4,18],[70.5,453.6,8.75,11.75,18],
    [70,452,8.4,11.4,18],[67,444,8,10.5,24]
  ]:[[70,452,10,13,18],[70.5,453.6,8.4,11.4,18],[67,444,8,10.5,24]],24)
  sweep(rubber,.20,spout,[[67.2,444.4,8.1,10.6,24],[63,437,7.7,10,32],[63,437,0,0,32]],24)

  const grip=-.71
  sweep(resin,.89,grip,detail?[
    [30,423,10,17,90],[45,423,10.5,16,90],[60,423,11,15,90],[71,422.3,11.6,14,97],
    [78,420.9,11.9,13.6,106],[84,418.4,12.2,13.3,119],[89,414.7,12.4,13,134],
    [92.8,409.8,12.35,12.9,150],[95,403.8,12.1,12.8,165],[96.1,398.2,11.8,12.6,175],
    [96.4,393.6,11.6,12.6,179],[96,386,11,12.4,183],
    [94.5,373,10.5,12,185],[93.5,352,10.35,12,180],[94.4,329,10.5,12,177],
    [94.8,314,10.8,12.5,180],[94.3,307.5,11.2,12.8,189],[93,302.8,11.5,13,202],
    [90.5,298,11.6,13,216],[87,294.5,11.6,13,231],[82.4,291.5,11.2,13.2,245],
    [77.8,289.9,10.9,13.4,258],[72,289,10.6,13.7,265],[59,288,10.5,14,270]
  ]:[[30,423,10,17,90],[78,422,12,14,98],[94,410,12.5,13,155],[96,395,12,12.6,180],
    [94,349,10,12,180],[94,305,11,13,192],[85,292,11,13,234],[59,288,10,14,270]])
  sweep(rubber,.95,grip,[[39,430,5,12,85],[61,434,6,12,76],[79,440,5,11.3,74],
    [84,441,4,10,82],[87,441,2,7,90],[88,441,0,0,90]])
  if(detail){
    sweep(hot,.99,grip,[[76.3,440.5,8,7,-15],[75.15,444.8,8,7,-15],
      [74.9,445.7,7.7,6.7,-15],[74.7,446.4,6.85,5.9,-15],[74.6,446.7,5.8,4.95,-15],
      [74.56,446.93,0,0,-15]])
    // Pivot and the flared lower socket that spreads load into the jacket.
    sweep(rubber,.75,grip,[[56,288,14,19,90],[61,288,14,18,90],[63,288,13.5,17,90],
      [65,288,12,15,90],[68,288.6,10,13.5,90]])
    const across=grip-Math.PI/2
    sweep(rubber,.72,across,[[13,423,6.6,6.6,90],[15.9,423,6.6,6.6,90],
      [16.4,423,6,6,90],[16.4,423,0,0,90]],20,54)
    sweep(steel,.83,across,[[16,423,4.4,4.4,90],[16.6,423,4.4,4.4,90],
      [17,423,4,4,90],[17.4,423,2.5,2.5,90],[17.4,423,0,0,90]],20,54)
  }
  return {position,normal,finish,access,index}
}

// Opaque brewer geometry only. The art layer, trays, filler nozzles, locks
// and housing keep their source indices, finishes and baked visibility.
export function carafes(g,d,ao){
  if(d.alpha||d.uv)return
  const detail=(g.userData.prism??64)>=64
  const {position,finish,index}=d
  const remove=new Uint8Array(finish.length)
  for(let i=0;i<finish.length;i++){
    const x=Math.abs(position[i*3]),y=position[i*3+1],z=position[i*3+2]
    if(Math.abs(x-.093)<.078&&y>.145&&y<.316&&z>.2509&&z<.460&&
        (finish[i]===resin||finish[i]===polish||finish[i]===aluminium))remove[i]=position[i*3]<0?1:2
  }
  let mask=0
  const triangles=[]
  for(let i=0;i<index.length;i+=3){
    const k=remove[index[i]]
    if(k)mask|=k
    else triangles.push(index[i],index[i+1],index[i+2])
  }
  if(!mask)return
  const shape=profiles[Number(detail)]??=flask(detail)
  const shifts=[]
  if(mask&1)shifts.push(-.093)
  if(mask&2)shifts.push(.093)
  let count=finish.length
  for(let i=0;i<shifts.length;i++){
    for(const i of shape.index)triangles.push(i+count)
    count+=shape.finish.length
  }
  for(const [name,attr] of Object.entries(g.attributes)){
    const size=attr.itemSize,src=name==='access'?ao:attr.array
    const values=new src.constructor(count*size)
    values.set(src)
    if(name==='position'){
      // Recess just the splash guards' inner faces. The original guards
      // intersected the back third of the flasks. Keep their 9 mm fillet.
      for(let i=0;i<finish.length;i++){
        const j=i*3,y=src[j+1],z=src[j+2]
        if(finish[i]===resin&&Math.abs(Math.abs(src[j])-.093)>.07&&
           y>.264&&y<.274&&z>.223&&z<.477)values[j+1]+=.042
      }
    }
    let at=src.length
    for(const x of shifts){
      values.set(shape[name],at)
      if(name==='position')for(let j=at;j<at+shape[name].length;j+=3)values[j]+=x
      // Only the hot-water paddle has a red insert.
      if(name==='finish'&&x<0)for(let j=at;j<at+shape.finish.length;j++)if(values[j]===hot)values[j]=steel
      at+=shape[name].length
    }
    g.setAttribute(name,new BufferAttribute(values,size,attr.normalized))
  }
  g.setIndex(new BufferAttribute(new Uint16Array(triangles),1))
  // Triangle pages are numbered for the old topology. Keep the stream's
  // per-appliance frustum masks but don't clip partway through a new shell.
  g.userData.pretrim=true
}
