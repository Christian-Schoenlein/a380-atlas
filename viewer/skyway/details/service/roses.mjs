// The last camera passes within 70 cm of the roses. Reconstruct the
// 45 separate 6-by-9 petal grids from src/lavatories.py in the Light
// mesh, preserving their colours and the shadows traced on each one.
// Interpolate along each grid independently so folds stay separate.
const centers=[[10.784,1.025,9.143],[10.700,1.018,9.166],[10.729,1.056,9.110]]
const index=(x,y)=>Math.min(5,Math.max(x,0))*9+Math.min(8,Math.max(y,0))
const cubic=t=>[-.5*t*(t-1)**2,1+t*t*(1.5*t-2.5),.5*t*(1+4*t-3*t*t),.5*t*t*(t-1)]
export function roses(a,indices){
 const source=[],output=[],cells=[],mapped=new Set()
 for(let n=0;n<a.length;n+=14)if(a[n+9]===236||a[n+9]===237)source.push(n)
 for(const [i,[cx,cy,cz]] of centers.entries())for(let k=0;k<15;k++){
  const phase=k*2.4+i,u=Math.cos(phase),v=Math.sin(phase),radius=.009+.0013*k
  const grid=[]
  for(let j=0;j<=5;j++)for(let l=-4;l<=4;l++){
   const t=j/5,b=l/4
   const r=radius*(.39+.65*t+.22*Math.sin(t*Math.PI)-.24*b*b)+.007*t**5
   const w=.022*b*(.44+.56*Math.sin(t*2.2))
   const x=cx-u*r+v*w,y=cy-v*r-u*w,z=cz-.019+.058*t-.001*k-.006*t*b*b
   let best=6.4e-9,found=-1
   for(const n of source){
    if(a[n+9]!==((k%4)?236:237))continue
    const err=(a[n]-x)**2+(a[n+1]-y)**2+(a[n+2]-z)**2
    if(err<best){best=err;found=n}
   }
   if(found<0||mapped.has(found))throw Error('Rose control grid changed: '+[i,k,j,l])
   mapped.add(found);grid.push(found)
  }
  for(let j=0;j<=10;j++)for(let h=0;h<=16;h++){
   const t=j/10,s=h/8-1,x=j>>1,y=h>>1,m=cubic(j*.5-x),n=cubic(h*.5-y)
   const sample=new Float32Array(14)
   for(let r=0;r<4;r++)for(let c=0;c<4;c++){
    const src=grid[index(x+r-1,y+c-1)],scale=m[r]*n[c]
    for(let b=0;b<9;b++)sample[b]+=a[src+b]*scale
   }
   // Fit each grid to the radius of its own central vein. The broad
   // edges of the original ruled surfaces can cut through neighbouring
   // petals when viewed side-on this close. Curl only the free rim.
   const edge=t**4,curve=Math.sin(phase+2.7*s)
   const tip=edge*(.0032+.0023*curve)*(.5+k/23)
   const target=radius*(.39+.65*t+.22*Math.sin(t*Math.PI))+.007*t**5+tip
   const dx=sample[0]-cx,dy=sample[1]-cy,scale=target/Math.hypot(dx,dy)
   const twist=.18*t+.083*edge*Math.sin(phase)
   const q=Math.cos(twist)*scale,bend=Math.sin(twist)*scale
   sample[0]=cx+dx*q-dy*bend;sample[1]=cy+dy*q+dx*bend
   sample[2]+=edge*(.0025*curve+.0006*Math.sin(phase+7*s))
   sample[9]=a[grid[0]+9]
   const light=Math.max(0,Math.min(1,sample[6]/178))
   const red=38+light*90+49*edge+18*k/14+16*s*s
   sample[6]=red;sample[7]=3+red*.051+26*edge;sample[8]=red*.169+18*edge
   const b=output.length/14
   output.push(...sample)
   if(j*h)cells.push(b-18,b-17,b-1,b-17,b,b-1)
  }
 }
 // The central buds are separate from the curled surfaces. Bring them
 // just under the folds where the low-resolution source poked through.
 for(const n of source)if(!mapped.has(n)){
  for(const p of centers){
   const rr=Math.hypot((a[n]-p[0])/.021,(a[n+1]-p[1])/.021,(a[n+2]-p[2])/.029)
   if(Math.abs(rr-1)>.006)continue
   for(let i=0;i<3;i++)a[n+i]=p[i]+(a[n+i]-p[i])*(i===2?.889:.742)
   break
  }
 }
 const kept=[]
 for(let i=0;i<indices.length;i+=3)if(!mapped.has(indices[i]*14))kept.push(indices[i],indices[i+1],indices[i+2])
 const petals={vertices:new Float32Array(output),indices:new Uint32Array(cells),m:{v:output.length/14}}
 return {indices:new Uint32Array(kept),petals}
}
