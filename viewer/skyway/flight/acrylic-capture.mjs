// Sample the rendered cabins for the two weak acrylic reflections.
// Use a local TEST=1 build and SIZE=448x448. OUT receives cabin-glass.webp.
// The four panoramas contain only soft light and colour. They are never
// shown directly and do not replace the view outside.
import assert from 'node:assert/strict'
import {writeFile} from 'node:fs/promises'
import path from 'node:path'
import {test,home,out} from '../qa.mjs'

const cabins=[
  ['71A',[28.66,-3.04,6.31]],
  ['55A',[12.88,-3.01,6.31]],
  ['11A',[26.48,-2.682,9.023]],
  ['1A',[13.62,-2.688,9.023]]
]
const faces=[[0,1,0],[1,0,0],[0,-1,0],[-1,0,0],[0,0,1],[0,0,-1]]
function ready(){
  const s=modelQA.plane
  return s.canvas.dataset.stream==='complete'&&!document.body.hasAttribute('aria-busy')&&s.enabled&&!s.initial&&s.live
}
await test(async ({page,width,height})=>{
  assert.equal(width,height)
  await page.emulateMedia({reducedMotion:'reduce'})
  const samples=[]
  for(const [seat,eye] of cabins){
    const tiles=[]
    await page.goto(home+'?capture='+seat+'#sit/'+seat,{waitUntil:'domcontentloaded'})
    await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA)
    const frame=page.frames().find(f=>f.url().includes('model.html'))
    await frame.waitForFunction(ready,null,{timeout:35000})
    await page.waitForTimeout(300)
    for(const [index,dir] of faces.entries()){
      await frame.evaluate(async({eye,dir})=>{
        const s=modelQA.plane,c=s.live,o=s.orbit
        if(s.eyeline?.active)s.eyeline.set(false)
        c.position.fromArray(eye)
        c.up.set(0,dir[2]?-dir[2]:0,dir[2]?0:1)
        o.target.copy(c.position).add(o.target.clone().fromArray(dir).multiplyScalar(.001))
        c.clearViewOffset()
        c.fov=93;c.filmOffset=0;c.aspect=1;c.zoom=1;c.near=.012
        c.lookAt(o.target);c.updateProjectionMatrix();c.updateMatrixWorld(true)
        s.request()
        await s.refresh()
        s.request()
      },{eye,dir})
      await frame.waitForFunction(ready,null,{timeout:20000})
      await frame.waitForTimeout(260)
      const [data,meta]=await frame.evaluate(()=>{
        const s=modelQA.plane,c=s.live
        return [s.canvas.toDataURL(),{matrix:c.matrixWorld.elements,fov:c.fov}]
      })
      tiles.push({data,...meta})
    }
    const result=await page.evaluate(async tiles=>{
      const w=384,h=w/2
      const pixels=document.createElement('canvas')
      const ctx=pixels.getContext('2d',{willReadFrequently:true})
      for(const f of tiles){
        const bmp=new Image()
        bmp.src=f.data
        await bmp.decode()
        f.size=pixels.width=pixels.height=bmp.width
        f.focal=.5*f.size/Math.tan(f.fov*Math.PI/360)
        ctx.drawImage(bmp,0,0)
        f.rgb=ctx.getImageData(0,0,f.size,f.size).data
      }
      pixels.width=w;pixels.height=h
      const out=ctx.createImageData(w,h)
      for(let j=0;j<h;j++)for(let i=0;i<w;i++){
        const a=((i+.5)/w-.5)*Math.PI*2,b=(j+.5)/h*Math.PI
        const x=Math.sin(a)*Math.sin(b),y=Math.cos(a)*Math.sin(b),z=Math.cos(b)
        let face,depth=0
        for(const f of tiles){
          const m=f.matrix,d=-x*m[8]-y*m[9]-z*m[10]
          if(d>depth){face=f;depth=d}
        }
        const {matrix:m,size:n,focal,rgb}=face
        const u=Math.floor(n/2+focal*(x*m[0]+y*m[1]+z*m[2])/depth)
        const v=Math.floor(n/2-focal*(x*m[4]+y*m[5]+z*m[6])/depth)
        const target=4*(i+w*j),source=4*(u+n*v)
        if(u<0||u>=n||v<0||v>=n)throw Error('Missing reflection face')
        out.data.set(rgb.subarray(source,source+3),target)
        out.data[target+3]=255
      }
      ctx.putImageData(out,0,0)
      return pixels.toDataURL()
    },tiles)
    samples.push(result)
  }
  const data=await page.evaluate(async samples=>{
    const canvas=document.createElement('canvas')
    canvas.width=384;canvas.height=192*samples.length
    const c=canvas.getContext('2d')
    for(const [i,url] of samples.entries()){
      const bmp=new Image()
      bmp.src=url
      await bmp.decode()
      const band=document.createElement('canvas')
      band.width=384;band.height=192
      const b=band.getContext('2d')
      b.filter='blur(1.7px)'
      for(const x of [-384,0,384])b.drawImage(bmp,x,0)
      c.drawImage(band,0,i*192)
    }
    return canvas.toDataURL('image/webp',.93)
  },samples)
  assert.ok(data.startsWith('data:image/webp'))
  const image=Buffer.from(data.split(',')[1],'base64')
  await writeFile(path.join(out,'cabin-glass.webp'),image)
  console.log(samples.length,'cabin fields,',image.length,'bytes')
})
