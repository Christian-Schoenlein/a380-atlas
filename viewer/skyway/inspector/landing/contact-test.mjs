// Run against a TEST=1 build. The 16:10 pose looks across the left
// boarding door at a shallow angle, where one dark probe used to cast a
// 10–20 pixel stain. Measure local contrast, not an absolute wall colour.
import assert from 'node:assert/strict'
import {test,home} from '../../qa.mjs'

await test(async({page,shot})=>{
  await page.goto(home+'#model/01-16',{waitUntil:'domcontentloaded'})
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA)
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  const settled=()=>frame.waitForFunction(()=>{
    const s=modelQA.plane
    return s?.canvas.dataset.stream==='complete'&&!document.body.hasAttribute('aria-busy')&&s.live
  })
  await settled()
  await frame.evaluate(async()=>{
    const s=modelQA.plane,c=s.live
    if(s.eyeline?.active)s.eyeline.set(false)
    c.position.set(6.73,-1.59,6.696)
    s.orbit.target.set(6.65,-3.39,7.17)
    c.fov=360/Math.PI*Math.atan(18/(23*c.aspect))
    c.zoom=1
    c.setViewOffset(innerWidth,innerHeight,0,0,innerWidth,innerHeight)
    c.filmOffset=0
    c.lookAt(s.orbit.target)
    c.updateProjectionMatrix()
    c.updateMatrixWorld(true)
    await s.refresh()
    s.request()
  })
  await settled()
  await page.waitForTimeout(320)
  await shot('boarding-door')
  const crop={x:748,y:0,width:503,height:108}
  const png=await page.screenshot({clip:crop,scale:'css'})
  const result=await page.evaluate(async({data,crop})=>{
    const image=new Image()
    image.src='data:image/png;base64,'+data
    await image.decode()
    const {width:w,height:h}=crop
    const c=document.createElement('canvas')
    c.width=w;c.height=h
    const ctx=c.getContext('2d')
    ctx.drawImage(image,0,0)
    const p=ctx.getImageData(0,0,w,h).data
    const seam=[]
    for(let i=0;i<w;i++){
      const y=Math.round(202.35-.152*(i+crop.x))
      let light=255
      for(let j=y-8;j<y+8;j++){
        const k=(j*w+i)*4
        light=Math.min(light,.299*p[k]+.587*p[k+1]+.114*p[k+2])
      }
      seam.push(light)
    }
    let peak=0
    for(let i=15;i<w-15;i++){
      const average=seam.slice(i-15,i+16).reduce((a,b)=>a+b)/31
      peak=Math.max(peak,average-seam[i])
    }
    return {peak,min:Math.min(...seam),max:Math.max(...seam)}
  },{data:png.toString('base64'),crop})
  console.log('Boarding door',result)
  assert.ok(result.min>50&&result.max<200&&result.max-result.min>4,'No illuminated frame to sample')
  assert.ok(result.peak<6,'Isolated dark contact above the boarding door')

  await page.evaluate(()=>flightQA.bookmark.to('model/01-17'))
  await frame.waitForFunction(()=>modelQA.plane.activeShot.id==='01-17')
  await settled()
  const rails=await frame.evaluate(()=>{
    const {plane,A}=modelQA
    const entry=plane.model.children.filter(o=>o.userData.ids?.some(
      i=>A.meshes[A.items[i].mesh].landing==='entry')&&!o.geometry.attributes.uv)
    const ends=new Set()
    let duplicate=false,max=0,min=Infinity
    for(const {geometry:g} of entry){
      const {position:p,finish:f}=g.attributes
      for(const i of g.index.array)if(f.getX(i)===166){
        if(g!==plane.portal)duplicate=true
        const x=p.getX(i),y=p.getY(i),z=p.getZ(i)
        const a=Math.abs(y)
        min=Math.min(min,a)
        max=Math.max(max,a)
        if(a>.515&&Math.hypot(x-5.619,z-6.498)<.036)ends.add('top'+Math.sign(y))
        if(a>.515&&Math.hypot(x-6.254,z-5.747)<.036)ends.add('bottom'+Math.sign(y))
      }
    }
    return {ends:ends.size,duplicate,max,min}
  })
  console.log('Approach rails',rails)
  assert.equal(rails.ends,4)
  assert.ok(!rails.duplicate&&rails.min>.42&&rails.max<.528,'Rail penetrates lining or old grab bar still visible')
},{viewport:{width:1520,height:950},deviceScaleFactor:1})
