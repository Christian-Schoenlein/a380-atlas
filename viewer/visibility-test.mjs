import {gpuFlags} from './qa-gpu.mjs'
import {chromium} from 'playwright'
import {inspectPage} from './qa-page.mjs'
import {pathToFileURL} from 'node:url'
import fs from 'node:fs/promises'
const {EXPLORER='build/Light lab',TUNE='',DETAIL=''}=process.env
const {pageFile,html}=await inspectPage(EXPLORER,'cull')
await fs.writeFile(pageFile,html)
const b=await chromium.launch({channel:'chromium',headless:true,args:gpuFlags})
const page=await b.newPage({offline:true,viewport:{width:1440,height:960}})
page.on('pageerror',e=>console.log(e))
if(TUNE)await page.addInitScript(s=>window.LIGHT_TUNE=JSON.parse(s),TUNE)
try{
  for(const key of process.argv.slice(2)){
    await page.goto(pathToFileURL(pageFile).href+'#'+key,{waitUntil:'domcontentloaded'})
    await page.waitForFunction(k=>window.airframe?.canvas.dataset.view===k&&Number(airframe.canvas.dataset.samples)>3,key)
    const r=await page.evaluate(()=>{
      const s=airframe,c=s.live,A=window.catalogue,T=window.Three
      const f=new T.Frustum().setFromProjectionMatrix(new T.Matrix4().multiplyMatrices(c.projectionMatrix,c.matrixWorldInverse))
      const q={},a={}
      let nt=0,ny=0
      for(const obj of s.model.children){
        if(!obj.visible||obj.frustumCulled&&!f.intersectsObject(obj))continue
        const seen=obj.layers.test(c.layers)
        const n=obj.geometry.index.count*obj.userData.ids.length/3000
        nt+=n
        ny+=seen?n:0
        if(!A)continue
        const p=A.items[obj.userData.ids[0]],group=p.group,tag=group+' '+p.name
        const v=q[group]??=[0,0,0,0]
        v[0]+=n;v[1]+=seen?n:0;v[2]++;v[3]+=seen?1:0
        if(seen)a[tag]=(a[tag]||0)+n
      }
      return {p:c.position.toArray().map(x=>x.toFixed(2)),n:[nt,ny].map(Math.round),hidden:s.hidden?.length,angle:s.sceneWidth,cast:s.sun.castShadow,clip:!!s.clip,pick:!!s.pickInfo,motion:!!s.motion,departure:!!s.departure,current:s.radiance.cabin.current,layers:c.layers.mask,
        g:Object.entries(q).sort((a,b)=>b[1][0]-a[1][0]).map(([k,v])=>[k,...v.map(Math.round)]),
        top:Object.entries(a).sort((a,b)=>b[1]-a[1]).slice(0,20).map(([k,v])=>[k,Math.round(v)])}
    })
    const {g,top,...info}=r
    console.log(key,JSON.stringify(info))
    if(DETAIL)console.log(g.slice(0,18).map(x=>x.join(' ')).join(' / '),'\n',top.map(x=>x.join(' ')).join(' / '))
  }
}finally{await b.close();await fs.unlink(pageFile)}
