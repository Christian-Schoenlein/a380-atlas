// A cropped set of real reflections. Only probe IDs change. Preserve the
// source projection, capture coordinates, parallax depths and all five mips.
export async function shine(raw,[w,cols,count,limit],expand,image){
  const u=new DataView(raw.buffer,raw.byteOffset,16)
  const n=u.getUint16(4,true),first=u.getUint16(6,true)
  const size=u.getUint32(8,true),length=u.getUint32(12,true)
  const h=114*Math.ceil(n/cols),table=h+1+Math.ceil(count/w)
  const rows=table+(first?Math.ceil(count/(4*w)):0)
  if(u.getUint32(0,true)!==0x47383341||!n||n>1024||first>=n||
     cols*172!==w||Math.max(w,rows)>limit||size+32>raw.length||
     n*3368+count*(first?5:4)!==length)throw Error('Invalid reflection window')
  const [field,[rgb,dims]]=await Promise.all([
    expand(raw.subarray(16,16+size),length),
    image(raw.subarray(16+size))
  ])
  if(field.length!==length||dims[0]!==w||dims[1]!==h)throw Error('Missing reflection plane')
  const texture=new Uint8Array(4*w*rows)
  texture.set(rgb)
  texture.set(field.subarray(0,4*n),4*w*h)
  let k=4*n
  for(let i=0;i<n;i++){
    const start=172*(i%cols)+114+114*Math.floor(i/cols)*w
    for(let j=0;j<58;j++){
      let m=4*(start+w*j)+3
      for(let x=0;x<58;x++,m+=4)texture[m]=field[k++]
    }
  }
  let m=4*(h+1)*w
  for(let i=k;i<k+count;i++){
    texture[m++]=field[i]
    texture[m++]=field[i+count]
    texture[m++]=field[i+2*count]
    texture[m++]=field[i+3*count]
  }
  if(first)texture.set(field.subarray(k+count*4),4*w*table)
  return [texture,new Uint32Array([w,rows,h,first,table])]
}

// The full volume covers long aisles, walking and unrestricted exploration.
// Decode one strip at a time to avoid a second full-size RGBA canvas and
// perform the 3D lookup + depth channel work away from the render thread.
async function plates(texture,raw,info,start,count,expand){
  const n=info.n,w=info.w,h=info.h
  const size=new DataView(raw.buffer,raw.byteOffset,4).getUint32(0,true)
  if(size+20>raw.length)throw Error('Missing reflection image')
  const [field,source]=await Promise.all([
    expand(raw.subarray(4,size+4),3368*n+count*4),
    createImageBitmap(new Blob([raw.subarray(4+size)],{type:'image/webp'}),{
      imageOrientation:'none',premultiplyAlpha:'none',colorSpaceConversion:'none'
    })
  ])
  const rows=Math.min(456,h)
  const canvas=new OffscreenCanvas(w,rows)
  try{
    if(source.width!==w||source.height!==h||3368*n+count*4!==field.length)
      throw Error('Cabin reflection dimensions')
    const ctx=canvas.getContext('2d',{willReadFrequently:true})
    for(let y=0;y<h;y+=rows){
      const lines=Math.min(rows,h-y)
      ctx.drawImage(source,0,y,w,lines,0,0,w,lines)
      texture.set(ctx.getImageData(0,0,w,lines).data,4*w*(y+start))
    }
  }finally{
    source.close()
    canvas.width=canvas.height=0
  }
  let k=(n+count)*4
  for(let i=0;i<n;i++){
    const corner=172*(i%info.tiles)+114+(start+114*Math.floor(i/info.tiles))*w
    for(let j=0;j<58;j++){
      let m=4*(corner+j*w)+3
      for(let x=0;x<58;x++,m+=4)texture[m]=field[k++]
    }
  }
  return field
}

function hardware(texture,field,n,{shape,origin,step},table){
  const [nx,ny,nz]=shape
  for(let i=0;i<n;i++){
    const a=4*i
    const site=[(field[a]+field[a+1]*256)/1024,(field[a+2]-128)/35,field[a+3]/22]
    const [x,y,z]=site.map((s,j)=>Math.round((s-origin[j])/step))
    for(let k=Math.max(0,z-3);k<=Math.min(z+3,nz-1);k++){
      for(let j=Math.max(0,y-3);j<=Math.min(y+3,ny-1);j++){
        for(let l=Math.max(0,x-3);l<=Math.min(x+3,nx-1);l++){
          if((origin[2]+k*step-site[2])**2+(origin[1]+j*step-site[1])**2+
              (origin[0]+l*step-site[0])**2<=.25)
            texture[table+l+nx*(j+ny*k)]=1+(i>>1)
        }
      }
    }
  }
}

export async function reflections(raw,[cfg,extra,more,limit],expand){
  const {w,n,shape}=cfg
  const count=shape[0]*shape[1]*shape[2]
  const h=cfg.h+(extra?.h??0)
  const first=extra?cfg.h*cfg.tiles/114:0
  const table=h+1+Math.ceil(count/w)
  const rows=table+(extra?Math.ceil(count/(4*w)):0)
  if(Math.max(rows,w)>limit||extra&&(extra.w!==w||extra.n%2||first+extra.n>=1024))
    throw Error('Unsupported reflection field')
  const texture=new Uint8Array(4*w*rows)
  const field=await plates(texture,raw,cfg,0,count,expand)
  texture.set(field.subarray(0,n*4),4*h*w)
  let m=4*(h+1)*w
  for(let i=4*n;i<4*n+count;i++){
    texture[m++]=field[i]
    texture[m++]=field[i+count]
    texture[m++]=field[i+count*2]
    texture[m++]=field[i+count*3]
  }
  if(extra){
    const fittings=await plates(texture,more,extra,cfg.h,0,expand)
    texture.set(fittings.subarray(0,extra.n*4),4*(h*w+first))
    hardware(texture,fittings,extra.n,cfg,4*table*w)
  }
  return [texture,new Uint32Array([w,rows,h,first,table])]
}
