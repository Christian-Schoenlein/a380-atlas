// The loaded upper cover, in metres. Apply airborne.lift to the
// src/wings.py marking stations: wpoint(.325, y, true, .009) for the
// caps and the change in span between .22 and .68 chord for each seam.
// Store the nearest members in the unused lanes of the rail texture.
// This leaves the sampler budget and the shared wing draws alone.
const caps=[
  [26.6551,6.1600,.108],[28.7138,9.2903,.108],[30.7503,12.3871,.108],
  [33.0680,15.8663,.108],[35.1498,19.1633,.108],[37.2875,22.5477,.083],
  [39.0134,25.2753,.083],[41.0958,28.4953,.083],[43.2257,31.7908,.083],[45.4238,35.2017,.083]
]
const seams=[
  [4.52,0],[6.42,0],[8.3435,.0049],[10.3061,.0078],[11.4812,.0084],[13.4018,.0094],
  [15.8763,.0108],[17.8627,.012],[19.7693,.0124],[21.8339,.0126],[23.9275,.0122],
  [26.1388,.0114],[28.1799,.0104],[30.2689,.0092],[32.3466,.0081],[34.4033,.0071],
  [36.4586,.0064],[37.7029,.0061]
]
export function upperCover(table,rails){
  let j=0,k=0
  for(let i=0;i<512;i++){
    const y=4.4+i*32.96/511,offset=(1226+i)*12
    if(j+1<caps.length&&2*y>caps[j][1]+caps[j+1][1])j++
    if(k+1<seams.length&&2*y>seams[k][0]+seams[k+1][0])k++
    for(let n=0;n<5;n++)table[offset+n]=rails[i*5+n]/1024
    table.set(caps[j],offset+5)
    table.set(seams[k],offset+8)
  }
}
