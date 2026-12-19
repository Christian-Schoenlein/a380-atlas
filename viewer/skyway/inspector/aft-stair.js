// The aft lavatory's two 35 mm deep jambs ended flush with the outside
// of its side panels. Both surfaces are double sided, so their different
// finishes fought for the same depth as the camera turned. Terminate each
// jamb 10 mm inside the 30 mm wall, including the adjoining corner vertices.
export function seatAftPortal({position}){
  const width=.98,inset=.01
  for(let i=0;i<position.length;i+=3){
    const x=position[i],depth=position[i+1]
    if(depth<.0188||depth>.0542)continue
    if(Math.abs(x)<.0002)position[i]=inset
    else if(Math.abs(x-width)<.0002)position[i]=width-inset
  }
}
