import {seatAftPortal} from './aft-stair.js'

// Mesh-local corrections shared by Orbit, Walk, the flight deck and
// fixed eyes. The source stream, part IDs and animation channels stay intact.
export function fitting(name){
  if(name==='WC M5C • Portal')return 'aftPortal'
  if(name.endsWith(' • Beverage'))return 'beverage'
  if(name.endsWith('Forward pressure shell return'))return 'windshield'
  if(/^[MU] • Window reveals/.test(name))return 'reveal'
  if(/^C[12] • (forward|aft) freight door/.test(name))return 'cargo'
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
  if(kind==='cargo')cargoLining(data,ao)
  if(kind==='windshield'){
    // The pressure shell was split by face-centre altitude through the
    // middle of both posts. Carry the same blue liner to the headlining.
    const {finish}=data
    for(let i=0;i<finish.length;i++)if(finish[i]===117)finish[i]=116
  }
}
