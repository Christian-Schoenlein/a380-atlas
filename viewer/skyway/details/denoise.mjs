// Filter only adjacent samples on the same finish and plane. A tiny shadow
// must stay on the side of the crease where it was measured.
export function smooth(mesh,a,ix,cabin){
 const n=mesh.v,acc=new Float32Array(4*n)
 const radius2=cabin?.042**2:.017**2
 for(let iteration=0;iteration<3;iteration++){
  acc.fill(0)
  for(let i=0;i<ix.length;i++){
   const j=ix[i],k=ix[i%3===2?i-2:i+1]
   const u=14*j,v=14*k
   if(a[u+9]!==a[v+9])continue
   const d=(a[u]-a[v])**2+(a[u+1]-a[v+1])**2+(a[u+2]-a[v+2])**2
   if(d>radius2*2)continue
   const cosine=a[u+3]*a[v+3]+a[u+4]*a[v+4]+a[u+5]*a[v+5]
   if(cosine<.94)continue
   const w=Math.min(1,(cosine-.94)*24)/(1+d/radius2)
   for(let h=0;h<3;h++){
    acc[4*j+h]+=a[v+6+h]*w
    acc[4*k+h]+=a[u+6+h]*w
   }
   acc[4*j+3]+=w;acc[4*k+3]+=w
  }
  for(let i=0;i<n;i++)if(acc[i*4+3]){
   const finish=a[14*i+9]
   const strength=cabin?([152,154,176,25,20].includes(finish)?.739:.366):.41
   for(let h=0;h<3;h++){
    const k=14*i+6+h
    a[k]+=(acc[i*4+h]/acc[4*i+3]-a[k])*strength
   }
  }
 }
}
