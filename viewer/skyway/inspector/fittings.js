import {seatAftPortal,aftLintel,fitStairReturn} from './aft-stair.js'
import {roses} from './cabin-detail-roses.js'
import {carafes} from './carafes.js'

// Mesh-local corrections shared by Orbit, Walk, the flight deck and
// fixed eyes and the Explore build. The source stream, part IDs and
// animation channels stay intact.
export function fitting(name){
  if(name==='WC M5C • Portal')return 'aftPortal'
  if(name==='WC M5C • Side panels')return 'stairHeader'
  if(name==='M • Ceiling & curved outboard panels')return 'aftLintel'
  if(name.endsWith(' • Beverage'))return 'beverage'
  if(/^WC [MU]\d[CLR] • Vanity$/.test(name))return 'vanity'
  if(name.endsWith(' • Rose vanity'))return {rose:'bouquet'}
  if(/^(Bed • )?[12][ADGK]$/.test(name))return {rose:name}
  if(name.endsWith('Forward pressure shell return'))return 'windshield'
  if(/^[MU] • Window reveals/.test(name))return 'reveal'
  if(/^C[12] • (forward|aft) freight door/.test(name))return 'cargo'
}

// Run topology changes after installing the original attributes and index.
// Explore uses this same hook in the item's local frame during packing.
export function fitHardware(kind,g,data,ao){
  if(kind==='beverage')carafes(g,data,ao)
  if(kind==='stairHeader')fitStairReturn(g,data)
  if(kind?.rose)roses(g,data,kind.rose)
}

// The slender vertical door ribs are narrower than a triangle on the
// moulded lining. A single vertex under a rib used to darken a long wedge
// of otherwise clear panel. Diffuse the closed-door visibility *along the
// lining only*. The ribs themselves, seals, artwork and exterior don't mix.
function cargoLining({index,finish},ao){
  const count=finish.length
  const sums=new Uint16Array(count),degree=new Uint8Array(count)
  const panel=20
  for(let i=0;i<index.length;i+=3){
    const a=index[i],b=index[i+1],c=index[i+2]
    if(finish[a]!==panel)continue
    degree[a]+=2;degree[b]+=2;degree[c]+=2
  }
  for(let pass=0;pass<4;pass++){
    sums.fill(0)
    for(let i=0;i<index.length;i+=3){
      const a=index[i],b=index[i+1],c=index[i+2]
      if(finish[a]!==panel)continue
      const x=ao[2*a+1],y=ao[2*b+1],z=ao[2*c+1]
      sums[a]+=y+z;sums[b]+=x+z;sums[c]+=x+y
    }
    for(let i=0;i<count;i++)if(degree[i]){
      const mean=sums[i]/degree[i],j=i*2+1
      ao[j]=Math.round(ao[j]+(mean-ao[j])*(mean>ao[j]?.78:.42))
    }
  }
}

export function finishFitting(kind,data,ao){
  if(data.alpha||data.uv)return
  if(kind==='aftPortal')seatAftPortal(data)
  if(kind==='aftLintel')aftLintel(data)
  if(kind==='cargo')cargoLining(data,ao)
  if(kind==='vanity'){
    // The pair of lenses below the mirror float 3.5 mm clear of the
    // shaver panel. Seat their rounded backs in the underside of it.
    // The low detail packets shorten both the panel and the diffusers.
    const {position,finish}=data
    for(let i=0;i<finish.length;i++){
      const z=3*i+2
      if(finish[i]===220&&position[z]<1.1)position[z]+=.009
    }
  }
  if(kind==='windshield'){
    // The pressure shell was split by face-centre altitude through the
    // middle of both posts. Carry the same blue liner to the headlining.
    const {finish}=data
    for(let i=0;i<finish.length;i++)if(finish[i]===117)finish[i]=116
  }
}
