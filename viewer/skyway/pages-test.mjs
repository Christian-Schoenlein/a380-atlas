// Read the actual illumination texels, including the three pages that
// move between arrays at a stair landing. Reference input is the full
// offline binary payload, independent of the web edition's worker.
import {test,home,out} from './qa.mjs'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import path from 'node:path'
import {inflateSync} from 'node:zlib'
import {createHash} from 'node:crypto'

const dir='build/skyway/Atlas/stream'
const read=async file=>inflateSync(await fs.readFile(path.join(dir,file+'.bin')))
const {surface}=JSON.parse(await read('radiance'))
async function expected(key,bank,id){
  const area=surface[bank],m=area.geometry.cols,n=area[id].count
  const max=Math.max(...Object.values(area).map(c=>c.count||0))
  const half=m+max, end=half+Math.ceil(max/2)
  const data=new Uint16Array(Math.ceil((end+1024)/1024)*4096)
  const raw=await read('cabin-detail-'+bank+'-'+id)
  const light=await read('cabin-detail-'+key+'-'+id)
  let sum=m
  for(let i=0;i<m;i++){
    const a=raw[i],b=raw[i+m]
    data[4*i]=sum&65535;data[4*i+1]=sum>>16
    data[4*i+2]=a;data[4*i+3]=b
    sum+=a+b
  }
  assert.equal(sum,m+n)
  for(let i=0;i<n;++i){
    const j=2*m+i,a=4*(m+i),b=4*half+2*i
    data[a]=raw[j]+256*raw[j+n]
    data[a+1]=raw[j+2*n]+256*raw[j+3*n]
    data[a+2]=light[i]+256*light[i+n]
    data[a+3]=light[i+2*n]+256*raw[j+4*n]
    data[b]=light[i+3*n]+256*light[i+4*n]
    data[b+1]=light[i+5*n]+256*light[i+6*n]
  }
  data.set(area.lights[key],4*end)
  return createHash('sha256').update(data).digest('hex')
}

const steps=[
  ['01','upright',30.5,6.42],['01','upright',30.5,7.35],
  ['01','upright',33.1,7.35],['01','upright',9.4,8.15],
  ['19','portal',15.8,4.23],['47','bed',40,8.3],['24','upright',54,6.54],
  ['25','upright',23.8,9.24],['27','upright',5.3,6.26]
]
await test(async({page})=>{
  if(process.env.LOCAL)await page.addInitScript(()=>window.LIGHT_TUNE={workers:false})
  await page.goto(home+'#model/37-01')
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA)
  const f=page.frames().find(v=>v.url().includes('model.html'))
  await f.waitForFunction(()=>modelQA.plane?.canvas.dataset.stream==='complete',null,{timeout:35000})
  const hashes={}
  let bytes=0,all=0
  for(const [key,bank,x,z] of steps){
    const got=await f.evaluate(async([key,x,z,seated])=>{
      const stage=modelQA.plane,r=stage.renderer,gl=r.getContext()
      const current=stage.radiance.cabin.surface
      const {T}=window.roomPriority
      const stub={renderer:r,seated,live:{position:new T.Vector3()}}
      const s=window.testSurface??=new current.constructor(stub)
      if(seated)s.signal??=new AbortController().signal
      s.stage.live.position.set(x,0,z)
      await s.set(key,stage.radiance.meta.surface)
      const u=s.u,field=u.nearSurface.value
      const {width:w,height:h,depth}=field.image
      if(field.image.data)throw Error('CPU mirror retained')
      const target=r.properties.get(field).__webglTexture
      const f=gl.createFramebuffer()
      const prev=gl.getParameter(gl.READ_FRAMEBUFFER_BINDING)
      const check=[]
      try{
        gl.bindFramebuffer(gl.READ_FRAMEBUFFER,f)
        for(const slot of s.slots){
          if(!slot)continue
          gl.framebufferTextureLayer(gl.READ_FRAMEBUFFER,gl.COLOR_ATTACHMENT0,target,0,slot.index)
          if(gl.checkFramebufferStatus(gl.READ_FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)throw Error('Missing layer')
          const raw=new Uint32Array(4*w*h)
          gl.readPixels(0,0,w,h,gl.RGBA_INTEGER,gl.UNSIGNED_INT,raw)
          const b=new Uint16Array(raw)
          check.push({id:slot.id,data:b})
        }
      }finally{
        gl.bindFramebuffer(gl.READ_FRAMEBUFFER,prev)
        gl.deleteFramebuffer(f)
      }
      const err=gl.getError()
      if(err)throw Error('WebGL '+err)
      const results=[]
      for(const row of check){
        const hash=await crypto.subtle.digest('SHA-256',row.data)
        results.push([row.id,Array.from(new Uint8Array(hash),n=>n.toString(16).padStart(2,'0')).join('')])
      }
      return {layers:results,depth,size:w*h*8}
    },[key,x,z,!!process.env.SEATED])
    assert(got.layers.length>0)
    if(key==='01'&&x===30.5)assert.equal(got.depth,z<7?3:6)
    for(const [id,digest] of got.layers){
      const name=key+'-'+id
      const ref=hashes[name]??=await expected(key,bank,id)
      assert.equal(digest,ref,name+' mismatched GPU layer')
      all++
      bytes+=got.size
    }
    console.log(key,x,z,got.depth,got.layers.map(v=>v[0]))
  }
  console.log(all,'pages;',bytes,'bytes checked')
  await fs.writeFile(path.join(out,'pages.json'),JSON.stringify({hashes,steps,all,bytes},null,2))
})
