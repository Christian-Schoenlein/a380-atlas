// Shared by the survey and the Explore decoder. The latter ships a
// single-channel twill, while the survey also stores a harness scan.
export function weaveMap(data,stride){
  const rgba=new Uint8Array(256*256*4)
  let seed=1278
  const rand=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)-.5
  const satin=Float32Array.from({length:64*64},rand)
  const threads=Float32Array.from({length:128},rand)
  const rings=Float32Array.from({length:128},rand)
  const byte=v=>Math.min(255,Math.max(0,Math.round(v)))
  // Each yarn spans four texels. Dye varies along the thread as well
  // as between picks. A two-over, two-under repeat gives the diagonal rib.
  const roll=[-.64,.55,.72,-.44]
  for(let y=0;y<256;y++)for(let x=0;x<256;x++){
    const i=x+y*256,u=x>>2,v=y>>2,warp=((u+v)&3)<2
    const thread=warp?threads[u]:threads[64+v]
    const fibre=roll[(warp?x:y)&3]+.58*thread+1.17*satin[u+64*v]+.83*rand()
    rgba[4*i]=data[stride*i]
    rgba[4*i+1]=stride===2?data[2*i+1]:0
    rgba[4*i+2]=byte(127.5+67*fibre)

    // Interleaved bands of earlywood and latewood. Feather the cut with
    // short pores, letting the larger figure come from the source timber.
    const a=2*Math.PI*x/256,b=2*Math.PI*y/256
    const t=.5*y+.85*Math.sin(2*a+3*b)+.52*Math.cos(3*a-5*b)+.16*Math.sin(7*a+4*b)
    const k=Math.floor(t),w=t-k
    const growth=rings[k&127]*(1-w)+rings[(k+1)&127]*w
    rgba[4*i+3]=byte(127.5+154*growth+24*rand())
  }
  return rgba
}
