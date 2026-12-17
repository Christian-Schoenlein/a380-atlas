// Collect the true silhouettes of the three opening poses. Save just
// the vertices supporting an extreme. A few coordinates per camera then
// suffice to frame the model above the controls, at any viewport ratio.
import {test,home,out} from './qa.mjs'
import {flying,pose} from './flight/director.js'
import {PerspectiveCamera,Matrix4} from 'three'
import fs from 'node:fs/promises'
import path from 'node:path'

const samples=Number(process.env.SAMPLES||96)
const camera=new PerspectiveCamera()
camera.aspect=1
const variants={}
for(const kind of ['flight','cutaway','assembly']){
  variants[kind]=Array.from({length:samples+1},(_,i)=>{
    const view=flying(.63+.71*i/samples,kind)
    pose(camera,{...view,sx:0,sy:0,width:1})
    return new Matrix4().multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse).toArray()
  })
}
await test(async({page})=>{
  await page.goto(home)
  await page.waitForFunction(()=>window.flightQA?.player?.isReady)
  const result=await page.evaluate(async views=>{
    const p=flightQA.player
    p.freeze(true)
    const s=p.stage
    for(const k of ['bank','decks','far','ribs'])await s.prepare(k)
    const result={}
    for(const [kind,cameras] of Object.entries(views)){
      s.draw({view:p.view.view,spread:kind==='assembly'?1:0,side:1,
        openness:kind==='cutaway'?1:0,cut:kind==='cutaway'?-2:76},0)
      const xs=[],ys=[],zs=[]
      // A side opening has the same maximum extent as the closed aircraft.
      // Rotors are inside the intake at all angles. Every assembly endpoint
      // is checked, including the axles, wingtips and individual deck instances.
      s.subject.traverseVisible(o=>{
        if(!o.isMesh)return
        const attr=o.geometry.getAttribute('position')
        const point=o.position.clone(),local=o.matrix.clone()
        const used=new Set(o.geometry.index?.array||Array.from({length:attr.count},(_,i)=>i))
        for(let i=0;i<(o.isInstancedMesh?o.count:1);i++){
          if(o.isInstancedMesh)o.getMatrixAt(i,local)
          for(const j of used){
            point.fromBufferAttribute(attr,j)
            if(o.isInstancedMesh)point.applyMatrix4(local)
            point.applyMatrix4(o.matrixWorld)
            xs.push(point.x);ys.push(point.y);zs.push(point.z)
          }
        }
      })
      const points=new Set()
      for(const m of cameras){
        let left=Infinity,top=Infinity,right=-Infinity,bottom=-Infinity
        let l,r,t,b
        for(let i=0;i<xs.length;i++){
          const x=xs[i],y=ys[i],z=zs[i]
          const w=.5/(m[3]*x+m[7]*y+m[11]*z+m[15])
          const X=(m[0]*x+m[4]*y+m[8]*z+m[12])*w
          const Y=(m[1]*x+m[5]*y+m[9]*z+m[13])*w
          if(X<left){left=X;l=i}
          if(X>right){right=X;r=i}
          if(Y<top){top=Y;t=i}
          if(Y>bottom){bottom=Y;b=i}
        }
        for(const i of [l,r,t,b])points.add([xs[i],ys[i],zs[i]].map(q=>Math.round(q*100)/100).join(','))
      }
      result[kind]=[...points].map(row=>row.split(',').map(Number))
    }
    return result
  },variants)
  for(const [k,v] of Object.entries(result))console.log(k,v.length)
  await fs.writeFile(path.join(out,'extent.json'),JSON.stringify(result))
})
