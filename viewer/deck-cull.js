// Opaque cross sections inside the finished boards in src/decks.py. The
// width is the inscribed rectangle over each interval, with extra clearance
// around both stairwells, the lower companionway and the tapered end caps.
const upper=[[7.4,2.4],[9,2.75],[11,3.04],[13,3.17],[51,3.1],[53,2.9],[55,2.50],[57.08,0]]
const lower=[[5.5,2.56],[7,2.8],[9,3.0],[12,3.12],[15,3.17],[48,3.05],[50,2.89],[52,2.56],[54,2.14],[56,1.80],[57.08,0]]

// A box is hidden only if the projection of *every* corner lands on
// solid floor. Perspective division is monotone across a box fully behind
// the separating plane, so the four interval bounds suffice.
function blocked(p,box,z,board){
  const a=box.min,b=box.max
  if(p.z>z?b.z>=z-.002:a.z<=z+.002)return false
  const t=(z-p.z)/(a.z-p.z),u=(z-p.z)/(b.z-p.z)
  const left=p.x+Math.min((a.x-p.x)*t,(a.x-p.x)*u)
  const right=p.x+Math.max((b.x-p.x)*t,(b.x-p.x)*u)
  if(left<board[0][0]||right>=57.08)return false
  const lo=p.y+Math.min((a.y-p.y)*t,(a.y-p.y)*u)
  const hi=p.y+Math.max((b.y-p.y)*t,(b.y-p.y)*u)
  if(board===upper){
    if(left<11.01&&hi>-.78&&lo<.78)return false
    if(right>55.20&&hi>-1.73&&lo<1.73)return false
  }else if(left<19.40&&right>18.47&&hi>-.47&&lo<.47)return false
  const extent=Math.max(hi,-lo)
  for(let i=0;board[i][0]<=right;++i)
    if(board[i+1][0]>=left&&extent>board[i][1])return false
  return true
}

export function throughFloor(p,box){
  if(Math.abs(p.z-7.875)>.01&&blocked(p,box,7.875,upper))return true
  return Math.abs(p.z-5.125)>.01&&blocked(p,box,5.125,lower)
}
