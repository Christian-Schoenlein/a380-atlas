import {inflate,unbase64} from '../../../decode.js'
import footprint from './footprint.json'

const ease=n=>{const t=Math.min(1,Math.max(0,n));return t*t*(3-2*t)}
const climb=x=>x+Math.min(.56,Math.max(0,(10.946-x)/7))

// Same zero-based poses as route.py. The new foot of the stairs is
// reached along a shallow curve. Keep later chapters exactly in sync.
function pose(p,i){
  if(i>=256)return p
  let [x,y,z,yaw,pitch]=p,bend
  if(i<97){
    const t=Math.min(1,Math.max(0,(y+2.324)/2.324))
    bend=Math.max(0,1+y/.33)**2
    x+=.56*t*(.5+.5*t)
  }else{
    bend=Math.max(0,1-(x-6.781)/.33)**2
    x=climb(x)
  }
  x+=.032*bend
  y-=.083*bend
  yaw-=.186*ease((i-24)/46)*ease((115-i)/25)
  pitch+=.036*ease((i-81)/48)*ease((256-i)/27)
  return [x,y,z,yaw,pitch]
}

export function fitPassage(m){
  // The catalogue is shared with every future walk. Only the unpacked
  // grid arrays and private copies of the changed paths can be edited.
  for(const [deck,channel,x,y,w,h,encoded] of footprint){
    const patch=inflate(unbase64(encoded))
    const target=(channel?m.plans:m.grids)[deck]
    for(let i=0;i<h;i++)target.set(patch.subarray(i*w,(i+1)*w),(y+i)*m.width+x)
  }
  m.stairs=[m.stairs[0].map(([x,...rest])=>[climb(x),...rest]),m.stairs[1]]
  m.route={...m.route,positions:m.route.positions.map(pose)}
}
