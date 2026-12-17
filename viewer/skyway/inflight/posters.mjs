// Render poster art with exactly the same geometry used by the two live
// on-board views. No additional mapping or camera data is needed at runtime.
import {fixture,root} from './feeds/fixture.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'

const folder=path.join(root,'build/skyway/entertainment')
await fs.mkdir(folder,{recursive:true})
await fixture(`
  import * as T from 'three'
  import {makeView} from './scene.js'
  import {terrain,chart,words} from '../map/chart.js'
  import {camera} from '../map/globe.js'
  import {flightData} from '../map/index.js'
  Object.assign(window,{T,makeView,terrain,chart,words,camera,flightData})
`,async page=>{
  await page.exposeFunction('poster',(file,data)=>fs.writeFile(path.join(folder,file+'.webp'),Buffer.from(data,'base64')))
  await page.evaluate(async()=>{
    const canvas=document.querySelector('canvas'),renderer=new T.WebGLRenderer({canvas,antialias:true,preserveDrawingBuffer:true})
    const view=await makeView(new AbortController().signal,false)
    const save=(file,target)=>poster(file,target.toDataURL('image/webp',.91).split(',')[1])
    renderer.outputColorSpace=T.LinearSRGBColorSpace
    renderer.setSize(768,432)
    for(const key of ['tail','forward','down']){
      view.draw(renderer,key,2)
      await save(key,canvas)
    }
    view.dispose()
    renderer.dispose()
    const map=document.createElement('canvas'),ctx=map.getContext('2d')
    const w=384,h=216
    map.width=2*w;map.height=2*h;ctx.scale(2,2)
    const globe=camera({lon:-15,lat:53,zoom:1.75},w,h)
    terrain(ctx,globe,w,h)
    chart(ctx,globe,w,h,flightData(0),words('en'),true,'en')
    await save('globe',map)
  })
})
