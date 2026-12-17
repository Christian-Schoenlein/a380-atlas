// Render diagnostic views from the exact focal length and camera-to-world
// matrix that generated the 4K plate. This is only built by PROOF=1.
import {test,home,out} from './qa.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'

const passes={
  plate:null,
  unblocked:'display(diffuse+specularSky(n,eye,f0,r,nv,vec4(0.))*specAO+direct*ggx(f0,r,max(0.,nl),nv,nh,vh)*sqrt(sunAO)+emissive)',
  obstacle:'display(hit.rgb*.25)',
  relit:'display(ambient*skylight*base)',
  limited:'display(diffuse+specularSky(n,eye,f0,r,nv,vec4(hit.rgb,.2*hit.w))*specAO+direct*ggx(f0,r,max(0.,nl),nv,nh,vh)*sqrt(sunAO)+emissive)',
  ids:'vec3(mod(rawSurface,256.),floor(rawSurface/256.),255.)/255.',
  normal:'.5+.5*n',
  direction:'.5+.5*reflect(-eye,n)',
  position:'(assembled+vec3(0.,40.,1.))/vec3(74.,80.,25.)',
  fresnel:'vec3(nv)',
  normals:'vec3(.5)+vec3(3.,4.,3.)*(n-vec3(-.052,.124,.97))',
  rough:'vec3(r,coating.gb)',
  ao:'vec3(occ)',
  irradiance:'display(fill)',
  diffuse:'display(diffuse)',
  gloss:'display(spec)',
  shadow:'vec3(facing)',
  coverage:'frame.z>.5&&printUV.z==0.?vec3(texture2D(seams,frame.xy+vec2(0.,frame.w>.5&&ourNormal.z<0.?640./3072.:0.)).r*5.):vec3(0.)',
  indirect:'display(measured)',
  strength:'vec3(transfer,1.-covered,frame.w*.5)',
  reflect:'display(skySpec)',
  field:'vec3(hit.a)',
  sky:'display(sky(n))',
  direct:'display(direct*ggx(f0,r,max(0.,nl),nv,nh,vh)*sqrt(sunAO))',
  window:'printUV.z<-.5?display(windowLight(-eye,sign(assembled.y))):vec3(0.)',
  ink:'display(base*.2)'
}
await test(async({page})=>{
  if(process.env.AIR){
    const folder=path.resolve(process.env.AIR)
    const files=new Set(await fs.readdir(folder))
    await page.route('**/air/*',async route=>{
      const name=path.basename(new URL(route.request().url()).pathname)
      if(!files.has(name))return route.fallback()
      await route.fulfill({path:path.join(folder,name)})
    })
  }
  await page.goto(home+'proof.html')
  await page.waitForFunction(()=>window.test,null,{timeout:15000})
  if(process.env.STRATUS)await page.evaluate(async()=>{
    const {r,sky}=window.debug
    for(let i=1;i<=3;i++)await sky.segment(i,r)
    const gl=r.getContext()
    if(gl.getError()!==gl.NO_ERROR)throw new Error('Sky texture upload failed')
  })
  const frames=process.argv.slice(2)
  const requested=frames.length?frames:Object.keys(passes)
  const records=process.env.FRAMES
    ? JSON.parse(await fs.readFile('build/web/manifest.json')).scenes['25'].cameras
        .filter(c=>process.env.FRAMES.split(',').includes(String(c.frame)))
    : [null]
  if(!records.length)throw Error('Missing comparison frame')
  for(const record of records)for(const name of requested){
    if(!(name in passes))throw new Error(name)
    const capture=await page.evaluate(async({expr,complete,dim,x,y,z,record})=>{
      const {air,r,cam,scene}=window.debug
      if(record)air.meta.camera=record
      await show(complete||record?'complete':'match')
      if(record){
        const distance=Math.hypot(...record.focus.map((x,i)=>x-record.world[i+12]))
        cam.near=Math.max(.032,distance*.085)
        cam.far=Math.max(560,distance*3.1)
        cam.updateProjectionMatrix()
      }
      if(dim)air.shadows(r,dim)
      const mats=new Set()
      air.root.traverse(m=>{if(m.material)[m.material].flat().forEach(mat=>mats.add(mat))})
      for(const mat of mats){
        mat.userData.base||=[mat.vertexShader,mat.fragmentShader]
        const [vert,frag]=mat.userData.base
        mat.vertexShader=expr?'varying float rawSurface;\n'+vert.replace('int code=', 'rawSurface=finish; int code='):vert
        mat.fragmentShader=expr?'varying float rawSurface;\n'+frag.replace(/gl_FragColor=.*;/,'gl_FragColor=vec4('+expr+',1.);'):frag
        mat.needsUpdate=true
      }
      if(z){
        const {fullWidth:w,fullHeight:h,offsetX:a,offsetY:b}=cam.view
        cam.setViewOffset(w,h,a+w*(x-.5/z),b+h*(y-.5/z),w/z,h/z)
      }
      r.render(scene,cam)
      return r.domElement.toDataURL('image/png').split(',')[1]
    },{record,expr:passes[name],complete:!!process.env.FULL,dim:+process.env.DIM,
       z:+process.env.ZOOM,x:+process.env.CX,y:+process.env.CY})
    const key=(record?String(record.frame)+'-':'')+name
    await fs.writeFile(path.join(out,key+'.png'),Buffer.from(capture,'base64'))
    console.log(key)
  }
})
