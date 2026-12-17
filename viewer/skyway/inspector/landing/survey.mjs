// Collect only the eyes and floor cells affected by the forward landing.
// Run against TEST=1, with the original dawn packets present. The normal
// build consumes the small JSON differences, never these raw survey logs.
import {setupSurvey} from '../../bake-id.mjs'
import {test,home,out} from '../../qa.mjs'
import {strict as assert} from 'node:assert'
import fs from 'node:fs/promises'
import path from 'node:path'

// Keep the full turn at each affected eye, even when the initial frame
// looks away from the landing, e.g. the upper washroom or suite 1A.
const entry=['01-15','01-16','01-17','01-18','01-19','01-20','01-46','19-05','27-23','27-24','27-25']
const shots=[...entry,
  '01-21','01-22','01-23','01-24','01-25','24-17','25-17','27-11','27-12','27-13','27-14',
  '46-01','46-02','46-03','46-04','46-05','46-06','46-07',
  '47-01','47-02','47-03','47-04','47-05','47-06','47-07'
]
const columns=[[0,0],[0,1],[0,2],[0,3],[0,4],[0,5],[0,6],
  [1,5],[1,6],[1,7],[1,8],[1,9],[1,10],[1,11],[1,12]]
const floor=!!process.env.FLOOR,hd=!!process.env.HD
const side=floor?(hd?960:576):(hd?2048:1216)
const name=(floor?'floor':'eyes')+(hd?'-hd':'')+'.jsonl'

// Called within the frame. Include the refitted geometry as occluders
// under a reserved part number, but never trim the refitted pieces.
async function measure({key,floor,hd,compare}){
  const {T}=roomPriority
  const {plane:s,A}=modelQA
  const m=s.walk
  const [deck,column]=floor?key:[]
  if(floor){
    m.jump(deck,column+5.5,deck?-1.31:-1.43)
    s.walkTo(m.pose)
    await s.refresh()
  }
  function markLanding(){
    for(const src of s.model.children){
      const g=src.geometry
      if(g.userData.prism===undefined&&A.meshes[A.items[src.userData.ids?.[0]]?.mesh]?.landing){
        g.userData.prism=127
        if(!g.boundingSphere)g.computeBoundingSphere()
      }
    }
  }
  markLanding()
  const base=new T.Vector3(0,0,-1),vec=new T.Vector3(),q=new T.Quaternion(),r=new T.Quaternion()
  const cube=[[1,0,0],[-1,0,0],[0,1,0],[0,-1,0],[0,0,1],[0,0,-1]]
  const survey=points=>measureSurface((cam,draw)=>{
    if(!floor){
      cam.near=s.live.near
      cam.far=s.live.far
      cam.updateProjectionMatrix()
    }
    for(const [j,point] of points.entries()){
      cam.position.fromArray(point)
      r.setFromEuler(new T.Euler(.221*j,.587*j,.421*j))
      for(const d of cube){
        q.setFromUnitVectors(base,vec.fromArray(d))
        cam.quaternion.multiplyQuaternions(r,q)
        draw()
      }
    }
  }).filter(([tag,,hits])=>hits.length&&tag%128!==127)
  if(!floor){
    if(!s.eyeline?.active||s.activeShot.id!==key)throw Error('Incorrect eye '+key)
    const points=[]
    for(let i=0;i<(hd?5:3);i++){
      const target=s.live.position.clone()
      if(i>=2)target.addScaledVector(vec.set(.0032,-.0046,.0023),i%2===0?1:-1)
      points.push(target.toArray())
    }
    let rows=survey(points)
    if(compare){
      // These additional eyes already have full surveys of the First
      // cabin. Only send triangles actually uncovered by the refit.
      // Include sightlines down to the doors between the new stair cheeks.
      // Reusing the same camera rays excludes unrelated sampling noise.
      const saved=[],extra=[]
      for(const src of s.model.children){
        const g=src.geometry
        if(!g.originalLanding){
          if(g.userData.prism===127&&src.visible){
            extra.push(src)
            src.visible=false
          }
          continue
        }
        const original=new T.BufferGeometry()
        original.setAttribute('position',new T.BufferAttribute(g.originalLanding,3))
        original.setIndex(g.index)
        original.userData.prism=127
        original.computeBoundingSphere()
        saved.push([src,g])
        src.geometry=original
      }
      if(!saved.length)throw Error('Missing landing at '+key)
      const before=new Map(survey(points).map(([id,,hits])=>[id,new Set(hits)]))
      for(const src of extra)src.visible=true
      for(const [src,g] of saved){
        src.geometry.dispose()
        src.geometry=g
      }
      rows=rows.map(([id,n,hits])=>[id,n,hits.filter(k=>!before.get(id)?.has(k))])
        .filter(([,,hits])=>hits.length)
    }
    return [[key,points.length,rows]]
  }
  // Raster every reachable part of a 1.0 × .9 m cell. Sample at the
  // nearest clear point in each 20 or 14 cm square, including borders.
  // Densify the turn and the first stretch of both aisles. A few cm of
  // parallax at the cabinet can expose distant window returns or drapery.
  const stair=deck===1&&(column===6||column===7)
  const result=[],step=hd?(stair?3:7):10,margin=hd?3:2
  for(let row=0;row<8;row++){
    const points=[]
    const x0=column*50,y0=row*45
    for(let l=y0-margin;l<y0+45+margin;l+=step)for(let k=x0-margin;k<x0+50+margin;k+=step){
      let best=null,score=Infinity
      for(let j=Math.max(0,l);j<Math.min(m.height,l+step,y0+45+margin);j++){
        for(let i=Math.max(0,k);i<Math.min(k+step,x0+50+margin);i++){
          if(!m.grids[deck][j*m.width+i])continue
          const d=(j-l-step*.5)**2+(i-k-step*.5)**2
          if(d<score){score=d;best=[5+.02*(i+.5),-3.6+.02*(j+.5),m.eyes[deck]]}
        }
      }
      if(best)points.push(best)
    }
    if(points.length)result.push([8+(deck*8+row)*53+column,points.length,survey(points)])
  }
  if(hd&&stair){
    // Crossing the centreline switches the detail of the opposite windows.
    // Probe again with the other bank loaded. Keep both sides of the thin
    // joint between each stair cheek and the washroom wall in the survey.
    m.jump(deck,column+5.5,1.31)
    s.walkTo(m.pose)
    await s.refresh()
    markLanding()
    for(const row of [2,3,4,5]){
      const points=[]
      const side=row<4?-1:1
      const offsets=row===2||row===5?[.92,1.13,1.22,1.31]:
        [.01,.23,.47,.69,.79,.832,.836,.84,.844,.848,.852,.856,.868,.895]
      const stations=column===6?[11.46,11.67,11.74,11.82,11.90,11.98,12.02]:
        [11.98,12.02,12.08,12.22,12.37,12.61,12.88]
      for(const x of stations)for(const d of offsets){
        const y=side*d
        if(m.clear(deck,x,y))points.push([x,y,m.eyes[deck]])
      }
      if(points.length)result.push([8+(deck*8+row)*53+column,points.length,survey(points)])
    }
  }
  return result
}

await test(async({page})=>{
  await page.addInitScript(floor=>{
    window.LIGHT_TUNE=floor?{progressive:false,walkView:false,packAisle:false,stroll:false}
      :{progressive:false,around:'audit',packLook:false,primeLook:false,surveyLanding:true}
  },floor)
  await page.goto(home+(floor?'#walk/m6.72,-1.80,1.5708':'#model/02-01'))
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA)
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  await frame.waitForFunction(()=>document.getElementById('aircraft').dataset.stream==='complete',null,{timeout:135000})
  await frame.evaluate(setupSurvey,{orbital:true,batch:floor?32:48,w:side,h:side})
  const log=path.join(out,name)
  await fs.writeFile(log,'')
  for(const key of floor?columns:shots){
    if(!floor){
      await page.evaluate(id=>flightQA.bookmark.to('model/'+id),key)
      await frame.waitForFunction(k=>{
        const s=modelQA.plane
        return s.activeShot?.id===k&&s.canvas.dataset.stream==='complete'
      },key,{timeout:105000})
    }
    const compare=!floor&&!entry.includes(key)
    const cells=await frame.evaluate(measure,{key,floor,hd,compare})
    assert.ok(cells.length&&(compare||cells.every(c=>c[2].length)))
    for(const cell of cells)await fs.appendFile(log,JSON.stringify(cell)+'\n')
    console.log(name,key,cells.length,'cells',cells.reduce((n,[,k])=>n+k,0),'eyes')
  }
})
