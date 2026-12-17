// Exercise the real asynchronous script loader, decoding, and pose selection
// with the production assets. Run from the repository root after baking.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import {deflateSync} from 'node:zlib'
const assets='build/exhibit-light/Atlas/'
const pending=new Map()
globalThis.window={
  aircraftManifest:deflateSync(fs.readFileSync('build/web/manifest.json'),{level:1}).toString('base64'),
  aircraftPhotos:{}
}
globalThis.document={
  createElement(type){
    assert.equal(type,'script')
    return {remove(){pending.delete(this.src)}}
  },
  head:{append(script){
    assert(!pending.has(script.src))
    pending.set(script.src,script)
  }}
}
function deliver(key,error=false){
  const name='exhibit-'+key
  const script=pending.get('Atlas/'+name+'.js')
  assert(script,name)
  if(error)return script.onerror()
  const src=fs.readFileSync(assets+name+'.js','utf8')
  const prefix='window.aircraftBlock("'+name+'","'
  assert(src.startsWith(prefix)&&src.endsWith('")'))
  window.aircraftBlock(name,src.slice(prefix.length,-2))
  script.onload()
}
const {ExhibitLight}=await import('./exhibit-light.js')
const stage={activeShot:{native:1},travel:{frame:1}}
const light=new ExhibitLight(stage)
const tex=()=>light.u.exhibitVolume.value
const pose=()=>light.u.exhibitPose.value.toArray()
const first=light.set('12')
assert.equal(light.set('12'),first)
const second=light.set('38')
const off=light.set(null)
assert.equal(off,light.set('01'))
deliver('38')
deliver('12',true)
await Promise.all([first,second,off])
assert.equal(tex(),null)
const retry=light.set('38')
deliver('38',true)
await assert.rejects(retry)
assert.equal(tex(),null)
const stale=light.set('12')
const next=light.set('44')
const current=light.set('12')
deliver('12')
await current
const t=tex()
deliver('44-up')
deliver('44')
await Promise.all([stale,next])
assert.equal(tex(),t)
let disposed=0,loaded=0,bytes=0,maxActive=0
await light.set(null)
const rooms=['03','04','05','06','07','08','09','10','11','12','13','14','15','16','17','18',
             '20','21','23','26','37','38','39','39-open','40','41','44','45']
for(const room of rooms){
  stage.activeShot.native=room==='39-open'?4:1
  const key=room.slice(0,2)
  const task=light.set(key)
  assert.equal(loaded,disposed)
  assert.equal(tex(),null)
  assert.equal(task,light.set(key))
  deliver(room)
  if(room==='44')deliver('44-up')
  await task
  assert(tex()?.isData3DTexture)
  assert.equal(task,light.set(key))
  assert.equal(light.key,room)
  let active=0
  for(const field of light.fields){
    loaded++
    field.texture.addEventListener('dispose',()=>disposed++)
    const {width:w,height:h,depth:d,data}=field.texture.image
    const [nx,ny,nz]=field.bounds.toArray()
    assert(field.start.toArray().every(Number.isFinite)&&field.start.w>0)
    assert(w<=256&&h<=256&&d<=256&&nx<=w&&ny<=h&&nz<d)
    assert.equal(data.length,w*h*d*4)
    bytes+=data.length
    active+=data.length
    const indices=new Set()
    for(let z=0;z<nz;z++)for(let y=0;y<ny;y++)for(let x=0;x<nx;x++){
      const i=4*((z*h+y)*w+x)
      if(!data[i+3])continue
      const u=data[i],v=data[i+1],s=data[i+2]
      assert((u+1)*5<=w&&(v+1)*5<=h&&(s+1)*35+nz<=d)
      const id=(s*256+v)*256+u
      assert.equal(data[i+3],255)
      assert(!indices.has(id))
      indices.add(id)
    }
    assert(indices.size>0)
    if(['03','16','37','45'].includes(room)){
      assert.equal(field.mode,Number(room))
      const plane=w*h,rgba=new Uint32Array(data.buffer)
      const address=i=>5*(data[4*i]+w*data[4*i+1])+plane*(nz+35*data[4*i+2])
      function edge(i,j,axis,u,v){
        if(!data[4*j+3])return
        for(let l=0;l<7;l++)for(let a=0;a<5;a++)for(let b=0;b<5;b++){
          const off=a*u+b*v+5*l*plane
          assert.equal(rgba[address(i)+off+4*axis],rgba[address(j)+off])
        }
      }
      for(let z=0;z<nz;z++)for(let y=0;y<ny;y++)for(let x=0;x<nx;x++){
        const i=x+y*w+z*plane
        if(!data[4*i+3])continue
        if(x<nx-1)edge(i,i+1,1,w,plane)
        if(y<ny-1)edge(i,i+w,w,1,plane)
        if(z<nz-1)edge(i,i+plane,plane,1,w)
      }
      if(room==='37'){
        const ids=new Set()
        assert(d>=186&&h>=180)
        for(let i=0;i<4096;i++){
          const j=4*(w-64+i%64+w*(176+(i>>6)%4)+plane*(i>>8))
          if(!data[j])continue
          assert(data[j]<=21&&data[j+2]<data[j+3])
          ids.add(data[j])
        }
        assert.equal(ids.size,21)
      }
    }
  }
  maxActive=Math.max(maxActive,active)
  assert.deepEqual(pose(),[1,1,1])
  if(room==='44'){
    const down=tex()
    stage.travel.frame=121
    assert.deepEqual(pose(),[0,0,0])
    stage.travel.frame=241
    assert.deepEqual(pose(),[1,1,1])
    assert.notEqual(tex(),down)
    stage.travel.frame=1
    assert.equal(tex(),down)
  }
}
await light.set(null)
assert.equal(pending.size,0)
assert.equal(tex(),null)
assert.equal(loaded,29)
assert.equal(loaded,disposed)
console.log('PASS 27 exhibits, interruption, retries, pose changes, tile indices', {loaded,disposed,bytes,maxActive})
