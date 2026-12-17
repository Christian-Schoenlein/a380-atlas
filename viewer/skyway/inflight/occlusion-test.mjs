// Compare taps on actual seat screens with Three's unmodified whole-model
// picker. FULL visits every eye point, including seats with no visible glass.
import {test,home,out} from '../qa.mjs'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import path from 'node:path'

const {FULL,LIST,RECORD}=process.env
await test(async({page,shot,width,height})=>{
  const log=path.join(out,'panels.jsonl')
  await fs.writeFile(log,'')
  await page.goto(home+'#bed/1A/27-01')
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA)
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  const routes=await frame.evaluate(()=>{
    const {A}=modelQA
    const order=(x,y)=>parseInt(x)-parseInt(y)||x.localeCompare(y)
    return [...Object.keys(A.eyes).sort(order).map(s=>'sit/'+s+'/25-01'),
      ...Object.keys(A.beds.eyes).sort(order).map(s=>'bed/'+s+'/27-01')]
  })
  assert.equal(routes.length,595)
  const subset=['bed/1A/27-01','sit/1A/25-01','sit/10A/25-01','sit/10C/25-01',
    'sit/11A/25-01','bed/11A/27-01','sit/12D/25-01','sit/14D/25-01',
    'sit/21C/25-01','sit/22C/25-01','sit/12C/25-01','sit/50A/25-01','sit/50K/25-01',
    'sit/51A/25-01','sit/60B/25-01','sit/60J/25-01','sit/71A/25-01','sit/71A/27-01',
    'sit/75J/25-01','sit/83G/25-01','sit/88B/25-01','sit/88J/25-01',
    'sit/97A/25-01','sit/99D/25-01','model/01-43','row/83G']
  const all=LIST?LIST.split(','):FULL?routes:subset
  let passed=0,count=0,probes=0
  const costs=[]
  const failures=[]
  for(const view of all){
    if(new URL(page.url()).hash!=='#'+view)await page.evaluate(v=>{location.hash=v},view)
    await frame.waitForFunction(view=>{
      const s=modelQA.plane,item=modelQA.focus
      if(location.hash!=='#'+view||s?.canvas.dataset.stream!=='complete'||document.body.hasAttribute('aria-busy'))return false
      if(!/^(sit|bed)\//.test(view))return true
      const [,code,shot]=view.split('/')
      return s.activeShot.id===shot&&modelQA.A.items[item?.id]?.props?.seat_id===code&&!!item?.lying===view.startsWith('bed/')
    },view,{timeout:35000})
    const result=await frame.evaluate(async full=>{
      const {plane,A,seatDisplay}=modelQA
      const checks=[]
      const t=performance.now()
      const seen=seatDisplay.hit()
      const time=performance.now()-t
      const tools=seatDisplay.forSeat()
      if(!seen)return {time,tool:tools?.key}
      const {key,seat,corners,night,asleep}=seen
      const center=corners.reduce(([u,v],[x,y])=>[u+x/4,v+y/4],[0,0])
      const state=()=>plane.scene.children.filter(c=>c.name==='Passenger display '+key).length
      for(const [x,y] of [center,...(full?[]:corners.map(([x,y])=>[center[0]*.45+x*.55,center[1]*.45+y*.55]))]){
        if(x<0||y<0||x>=1||y>=1)continue
        const u=x*innerWidth,v=y*innerHeight
        const before=performance.now()
        const actual=seatDisplay.hit(u,v)?.key
        const ms=performance.now()-before
        const reference=plane.pick(u,v)
        const item=A.items[reference?.id]
        if(!reference){checks.push({ms,actual,error:'No reference'});continue}
        const pos=reference.point.clone().project(plane.live)
        const props=item.props||{}
        const owner=props['Facing seat']||props.restFor||props.seat_id||
          (item.name.endsWith('Bulkhead monitors')&&'wall/'+Math.round(reference.point.x)+(reference.point.y<0?'L':'R'))
        const expected=owner&&(props.travel_class!=='Business'||props.restFor||props['Facing seat'])?owner:undefined
        checks.push({actual,expected,owner,id:reference.id,name:item.name,ms,
          px:Math.hypot((pos.x+1)*innerWidth/2-u,(1-pos.y)*innerHeight/2-v)})
      }
      if(!full){
        seatDisplay.apply({key})
        await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))
      }
      return {key,seat,time,center,night,asleep,checks,active:full?undefined:state(),tool:tools?.key}
    },!!FULL)
    count++
    if(/^(sit|bed)\//.test(view)&&!result.tool)failures.push({view,reason:'No access through Tools'})
    if(/^bed\//.test(view)&&result.tool!==view.split('/')[1])failures.push({view,tool:result.tool})
    if(view==='sit/75J/25-01'&&result.tool!=='console/75J')failures.push({view,tool:result.tool})
    if(result.key){
      const {key,seat,checks,active}=result
      passed++
      probes+=checks.length
      if(!FULL&&active!==1)failures.push({view,key,active})
      for(const check of checks){
        costs.push(check.ms)
        // Corners may be occluded. Never report a screen through a headrest.
        if(!check.actual&&check!==checks[0])continue
        if(!check.actual||check.error||!check.owner||check.px>.01||check.actual!==(check.expected??key))
          failures.push({view,key,check})
      }
      if(!FULL&&['10A','11A','12C','21C','22C'].includes(seat)&&key!==seat)failures.push({view,key,seat})
    }else if(!FULL&&/^(bed|sit)\/(1A|10A|11A|51A|71A)\//.test(view)&&width/height>1.3){
      failures.push({view,reason:'Missing panel'})
    }
    if(RECORD)await shot(view.replaceAll('/','-'))
    await fs.appendFile(log,JSON.stringify({view,...result})+'\n')
    if(!FULL||count%50===0)console.log(count,view,result.key,passed,probes,failures.length)
  }
  costs.sort((a,b)=>a-b)
  console.log({width,height,count,passed,probes,msP95:costs[Math.floor(costs.length*.95)],errors:failures.length})
  assert.deepEqual(failures,[])
  if(FULL&&!LIST||process.env.CAPACITY)await checkCapacity(page,frame)
})

// Fill the cabin with distinct stills, change the streamed section and come
// back. A seat can lose its texture under pressure but must keep its image.
async function checkCapacity(page,frame){
  let firstImage
  for(const [seat,display] of [['10A','10A'],['99E','98F'],['10A','10A']]){
    const view='sit/'+seat+'/25-01'
    await page.evaluate(v=>{location.hash=v},view)
    await frame.waitForFunction(({view,seat})=>{
      const {plane,A,focus}=modelQA
      return location.hash==='#'+view&&plane?.canvas.dataset.stream==='complete'&&
        !document.body.hasAttribute('aria-busy')&&A.items[focus?.id]?.props?.seat_id===seat
    },{view,seat},{timeout:35000})
    if(!firstImage){
      firstImage=await frame.evaluate(()=>{
        const {seatDisplay,A}=modelQA
        seatDisplay.forSeat()
        const c=document.createElement('canvas'),ctx=c.getContext('2d')
        c.width=16;c.height=9
        let first
        for(const [i,key] of Object.keys(A.eyes).entries()){
          ctx.fillStyle='rgb('+i%256+','+Math.floor(i/256)+',183)'
          ctx.fillRect(0,0,16,9)
          const image=c.toDataURL()
          seatDisplay.apply({key,image})
          if(key==='10A')first=image
        }
        return first
      })
      assert(firstImage)
    }
    await frame.waitForFunction(id=>modelQA.plane.scene.children.some(m=>
      m.name==='Passenger display '+id&&m.material.map?.image?.complete),display,{timeout:10000})
    const result=await frame.evaluate(id=>{
      const screens=modelQA.plane.scene.children.filter(m=>m.name.startsWith('Passenger display '))
      const found=screens.find(m=>m.name==='Passenger display '+id)
      return {textures:new Set(screens.map(m=>m.material.map).filter(Boolean)).size,image:found?.material.map?.image.src}
    },display)
    assert(result.textures>0&&result.textures<=10,'Unexpected display texture count '+result.textures)
    if(display==='10A')assert.equal(result.image,firstImage)
    else assert.notEqual(result.image,firstImage)
    console.log('Seat memory',seat,display,result.textures,'live textures')
  }
}
