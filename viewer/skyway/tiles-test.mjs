// Decode every delivered lighting packet using the browser's own worker
// algorithm, with each eye's actual GPU extent. Check every populated byte
// against the full, independent offline volumes before releasing the set.
import fs from 'node:fs/promises'
import path from 'node:path'
import {inflateSync} from 'node:zlib'
import {createHash} from 'node:crypto'
import {strict as assert} from 'node:assert'
import {stitch,fitLamps} from './stream/tiles.mjs'
const root=path.resolve('build/skyway'),dir=process.argv[2]||path.join(root,'dawn','volumes')
const read=async n=>inflateSync(await fs.readFile(path.join(root,'Atlas','stream',n+'.bin')))
const original=JSON.parse(await read('radiance'))
const index=inflateSync(await fs.readFile(path.join(dir,'index.bin')))
const end=4+index.readUInt32LE(0)
const [version,unit,sets,rows]=JSON.parse(index.subarray(4,end))
assert.equal(version,3)
const [W,H,D]=unit
assert.deepEqual(unit,[6,4,3])
const checked=new Set()
let total=0,bytes=0,gpu=0,available=0,count=0
const decode=(b,n)=>{
  const raw=inflateSync(b)
  assert.equal(raw.length,n)
  return raw
}
const source=new Map()
async function load(file){
  if(source.has(file))return source.get(file)
  const data=await fs.readFile(path.join(dir,file+'.bin'))
  assert.equal(createHash('sha256').update(data).digest('hex').slice(0,16),file)
  source.set(file,data)
  return data
}
// Compare with independent box averages of the original spherical
// coefficients, including edge repetition and ties to an even integer.
function verifyGrid(full,dims,step){
  const [nx,ny,nz]=dims
  const [w,h,d]=dims.map(n=>Math.ceil(n/step))
  const ref=new Uint8Array(12*w*h*d)
  const span=step**3
  for(let bank=0,i=0;bank<12;bank++)
    for(let z=0;z<nz;z+=step)
      for(let y=0;y<ny;y+=step)
        for(let x=0;x<nx;x+=step){
          let sum=0
          for(let l=z;l<z+step;l++)for(let m=y;m<y+step;m++){
            const start=nx*(Math.min(m,ny-1)+ny*(Math.min(l,nz-1)+nz*bank))
            for(let k=x;k<x+step;k++)sum+=full[start+Math.min(k,nx-1)]
          }
          const q=Math.floor(sum/span)
          const r=2*(sum%span)
          ref[i++]=q+(r>span||r===span&&q%2?1:0)
        }
  return ref
}

const shots=Object.keys(sets)
assert.equal(shots.length,122)
let first=0,reused=0,all=0
const byKey=new Map()
for(const shot of shots)for(const strips of [false,true]){
  const id=shot.slice(0,2)
  const key=strips?id==='19'?'boarding':['46','47'].includes(id)?'beds':'cabin':id
  if(!byKey.has(key))byKey.set(key,[])
  byKey.get(key).push(shot)
}
for(const [key,eyes] of byKey){
  const lamps=rows.includes(key),c=lamps?16:12
  const size=original[lamps?'luminaires':'volumes'][key].size
  const [nx,ny,nz]=size,n=nx*ny*nz
  const table=lamps?index.subarray(end+24576*rows.indexOf(key),end+24576*(rows.indexOf(key)+1)):null
  const full=await read('cabin-'+(lamps?'strips-':'')+key)
  const reference=new Uint8Array(full.length)
  if(lamps){
    reference.set(full)
    fitLamps(reference,nx,ny)
    const last=16*n
    for(let i=0;i<48;i++){
      const before=last+4*nx*(i>>1)+512*(i&1)
      const after=last+4*nx*i
      assert.ok(full.subarray(before,before+512).equals(reference.subarray(after,after+512)))
    }
  }
  else{
    for(let i=0;i<12;i++)for(let k=0;k<nz;k++){
      const src=i*n+k*nx*ny
      let dst=4*(3*k+(i>>2))*nx*ny+(i%4)
      for(let j=src;j<src+nx*ny;j++,dst+=4)reference[dst]=full[j]
    }
  }
  const mips={}
  const allowance=lamps?0:(await fs.stat(path.join(root,'dawn',key+'.bin'))).size
  for(const eye of eyes){
    const [names,[x0,z0,x1,z1],sum]=sets[eye][+lamps]
    if(!lamps){
      const [step,hash,n]=sets[eye][2]
      assert.ok(n>0&&n<=allowance)
      all+=allowance;first+=n
      if(step===1){
        assert.equal(hash,null)
        assert.equal(n,sum)
        reused+=n
      }else{
        assert.ok(step===2||step===3)
        const ref=mips[step]??=verifyGrid(full,size,step)
        const packet=await load(hash)
        assert.equal(packet.length,n)
        const raw=decode(packet,ref.length)
        const end=raw.length/12
        for(let i=0;i<end;i++){
          let active=false
          for(let j=i;j<ref.length;j+=end)if(raw[j]){active=true;break}
          if(active)for(let j=i;j<ref.length;j+=end)
            if(ref[j]!==raw[j])throw Error(eye+' early light mismatch '+j)
        }
      }
    }
    const files=await Promise.all(names.map(load))
    const [pixels,[left,top,sx,sy,sz]]=await stitch(files[0],[files.slice(1),size,table,[x0,z0,x1,z1],false,unit],decode)
    assert.equal(sy,ny)
    assert.equal(sum,files.reduce((s,f)=>s+f.length,0))
    assert.ok(left<=x0&&top<=z0&&left+sx>=x1&&top+sz>=z1)
    for(const f of files){
      const raw=inflateSync(f.subarray(4))
      const q=raw.readUInt16LE()
      const cx=Math.ceil(nx/W),cy=Math.ceil(ny/H)
      for(let i=0;i<q;i++){
        const id=raw.readUInt16LE(4+i*2)
        const x=id%cx*W,y=Math.floor(id/cx)%cy*H,z=Math.floor(id/cx/cy)*D
        if(x<x0||x>=x1||z<z0||z>=z1)continue
        const seen=key+'/'+id
        if(checked.has(seen)&&sx===nx&&sz===nz)continue
        checked.add(seen)
        const width=4*Math.min(W,nx-x)
        for(let band=0;band<c/4;band++)for(let k=z;k<Math.min(nz,z+D);k++){
          const a=lamps?band*nz+k:k*3+band
          const b=lamps?band*sz+k-top:(k-top)*3+band
          for(let j=y;j<Math.min(y+H,ny);j++){
            const start=4*((a*ny+j)*nx+x)
            const at=4*((b*ny+j)*sx+x-left)
            for(let u=0;u<width;u++)if(reference[start+u]!==pixels[at+u]){
              throw Error([key,eye,x,y,z,id,start,at,u,reference[start+u],pixels[at+u]].join(' '))
            }
            bytes+=width
          }
        }
      }
    }
    if(lamps){
      const start=pixels.length-4*sx*ny
      for(let y=0;y<48;y++){
        const ref=16*n+4*nx*(y>>1)+512*(y&1),at=start+4*sx*y
        assert.ok(full.subarray(ref,ref+512).equals(pixels.subarray(at,at+512)))
        bytes+=512
      }
    }
    total+=sum
    gpu+=pixels.byteLength
    available+=full.byteLength
    count++
  }
  console.log(key,eyes.length,'views,',checked.size,'unique blocks so far')
}
assert.equal(count,2*shots.length)
console.log({shots:shots.length,bytes,available,gpu,total,files:source.size,first,all,reused})
