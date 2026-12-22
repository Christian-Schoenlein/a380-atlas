import {arrangement} from '../details/cabin-roses.js'
import {Quaternion,Vector3 as V} from 'three'
import {fitDetail} from './cabin-detail-mesh.js'

// All measurements are millimetres from the foot of the original vase.
// The upright and turned-down suites move the local origin, but the
// stem always emerges through the same silver collar in aircraft space.
const leaf=235,red=236,ruby=237
const cache=new Map()

export function roses(g,d,station){
  if(d.alpha||d.uv)return
  const bouquet=station==='bouquet'
  const {index,finish}=d
  // Keep contiguous runs of the original index. A bed can have 347,000
  // indices and a view packet may have no flower in it at all.
  const ranges=[]
  let start=0,kept=0
  for(let i=0;i<index.length;i+=3){
    const k=finish[index[i]]
    if(bouquet?k===leaf||k===red||k===ruby:k===147||k===155){
      if(start<i){ranges.push([start,i]);kept+=i-start}
      start=i+3
    }
  }
  if(!start)return
  if(start<index.length){ranges.push([start,index.length]);kept+=index.length-start}
  const high=g.userData.prism>=64
  const key=2*Number(bouquet)+Number(high)
  if(!cache.has(key))cache.set(key,arrangement(bouquet,high,V,Quaternion))
  const shape=cache.get(key)
  const bed=station.startsWith('Bed')
  const side=/[AG]$/.test(station)?-1:1
  const offset=bouquet?[-.39,-.146,.885]:[
    bed?(station.at(-2)==='1'?.241:.188):-1.151,side*(bed?.478:.411),.714]
  fitDetail(g,d,shape,offset,ranges,kept)
}

// Light falls off faster in the folds of a petal than at the rolled
// edge. Encode openness per vertex in the existing visibility stream.
// Use the original finish table, with a much softer cuticle on the petals.
export const roseTone=`
  if(p>=${leaf}&&p<=${ruby}){
    float open=smoothstep(.12,1.,access.r);
    vPigment.rgb*=p==${leaf}
      ?mix(vec3(.12,.28,.15),vec3(.85,.96,.62),open)
      :mix(vec3(.09,.04,.16),vec3(1.32,.81,.97),open);
    vFinish.x=.63;
    if(p!=${leaf})vLobes.w=.008+.006*open;
  }
`
