import fs from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import assert from 'node:assert/strict'
import { ready, inflate, unpack } from './decode.js'
await ready
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../build/web')
const expected=JSON.parse(await fs.readFile(path.join(root,'../../assets/measurements.json')))
const {items,scenes,meshes,blocks,finishes,textures,extra,motion,flight,night,rotor,anatomy,travel,assembly,beds,workshop,departure} = JSON.parse(await fs.readFile(path.join(root,'manifest.json')))
const tri=[];let total=0, unique=0, maximum=0
for(const key of blocks) {
  const block=inflate(await fs.readFile(path.join(root,key+'.bin')))
  const level=key[2]
  let end=0
  for(const [id,m] of meshes.entries()){
    if(m[level+'f']?.[0]!==key)continue
    const off=m[level+'f'][1]
    assert.equal(off,end)
    let count=0
    const lo=[Infinity,Infinity,Infinity], hi=[-Infinity,-Infinity,-Infinity]
    for(const {position, normal, uv, finish, index, tex, targets} of unpack(block,off,m[level])) {
      assert.equal(index.length%3,0);count+=index.length/3
      assert(uv===null || (tex>=0 && tex<textures.length))
      for(const i of index)assert(i<finish.length)
      for(const t of targets){
        assert(t.delta.length===position.length&&t.normal.length===normal.length)
        for(const v of t.delta)assert(Number.isFinite(v))
        for(const v of t.normal)assert(Number.isFinite(v))
      }
      for(let i=0; i<finish.length; i++) {
        assert(finish[i]<finishes.length)
        if(uv)assert(Number.isFinite(uv[i*2])&&Number.isFinite(uv[i*2+1]))
        let d=0
        for(let a=0;a<3;a++) {
          const n=normal[3*i+a], x=position[3*i+a]
          d+=n*n
          lo[a]=Math.min(lo[a],x);hi[a]=Math.max(hi[a],x)
        }
        assert(Math.abs(d-127*127)<243)
      }
    }
    end+=m[level].reduce((s,p)=>s+p[5]+p[6]+(p[8]||[]).reduce((a,v)=>a+v[0],0),0)
    if(level==='h'||m.same) {
      const delta=Math.max(...lo.concat(hi).map((x,i)=>Math.abs(x-m.b[i])))
      maximum=Math.max(maximum,delta)
      assert(delta<.00075,[id,delta].join(', '))
      tri[id]=count;unique+=count
    }
    total+=count
  }
  assert.equal(end,block.length)
}
assert.equal(tri.length,expected.unique_meshes+extra.meshes+(motion?.meshes||0)+(flight?.meshes||0)+(night?.meshes||0)+(rotor?.meshes||0)+(anatomy?.meshes||0)+(travel?.meshes||0)+(beds?.meshes||0)+(workshop?.meshes||0)+(departure?.meshes||0))
assert.equal(unique,expected.unique_triangles+extra.triangles+(motion?.triangles||0)+(flight?.triangles||0)+(night?.triangles||0)+(rotor?.triangles||0)+(anatomy?.triangles||0)+(travel?.triangles||0)+(beds?.triangles||0)+(workshop?.triangles||0)+(departure?.triangles||0))
if(departure){
  const scene=scenes['50']
  assert.equal(scene.cameras.length,14)
  assert.equal(new Set(scene.items).size,scene.items.length)
  assert.equal(scene.items.filter(i=>items[i].props?.seat_id).length,509)
  assert.equal(scene.items.filter(i=>items[i].props?.travel!=null).length,329)
  assert.equal(scene.items.reduce((s,i)=>s+tri[items[i].mesh],0),scene.placed)
  assert.equal(departure.meshes,meshes.length-departure.firstMesh)
  assert.equal(tri.slice(departure.firstMesh).reduce((a,b)=>a+b),departure.triangles)
  assert.equal(departure.rails.length,16)
  assert.equal(Object.keys(departure.drives).length,950)
  assert(departure.rails.every(t=>t.length===10*departure.frames&&t.every(Number.isFinite)))
  assert.equal(Buffer.from(departure.values,'base64').length,4*departure.width*departure.frames)
  for(const i of scene.items){
    const it=items[i],m=meshes[it.mesh],range=it.props?.shapes
    if(!range)continue
    assert(range[0]+range[1]<=departure.width)
    for(const part of [...(m.h||[]),...m.l])assert.equal(part[8]?.length,range[1])
  }
}
if(workshop){
  const s=scenes['48'], {groups,channels,nodes}=workshop
  assert.equal(s.items.length,workshop.placed)
  assert.equal(new Set(s.items).size,s.items.length)
  assert.equal(s.items.filter(id=>items[id].props?.seat_id).length,509)
  assert.equal((departure?.firstMesh??meshes.length)-workshop.firstMesh,workshop.meshes)
  assert.equal(tri.slice(workshop.firstMesh,departure?.firstMesh).reduce((a,b)=>a+b),workshop.triangles)
  assert.equal(Object.keys(groups).length,4)
  assert.deepEqual(channels,Object.values(groups).flatMap(g=>g.props))
  assert.equal(new Set(channels).size,16)
  const ids=new Set(s.items)
  for(const [j,n] of nodes.entries()){
    assert(n.parent>=-1&&n.parent<j)
    if(n.local)assert(n.local.length===16&&n.local.every(Number.isFinite))
    else{
      assert(n.key>=0&&n.key<channels.length)
      const t=n.track
      assert(t.length%11===0&&t.length>=22&&t.every(Number.isFinite))
      assert(t[0]===0&&t.at(-11)===1)
      for(let i=11;i<t.length;i+=11)assert(t[i]>t[i-11])
    }
  }
  for(let i=workshop.start;i<(departure?.start??items.length);i++){
    const {node,service,swing}=items[i].props
    assert(ids.has(i)&&groups[service]&&nodes[node])
    assert.equal(!!swing,!!nodes[node].move)
  }
  for(const key of Object.keys(groups))assert(s.cameras.some(c=>c.system===key))
  assert(s.items.reduce((q,i)=>q+tri[items[i].mesh],0)>50000000)
}
if(beds){
  assert.equal(Object.keys(beds.eyes).length,86)
  assert.equal((workshop?.start??items.length)-beds.start,88)
  assert.equal((workshop?.firstMesh??meshes.length)-beds.firstMesh,beds.meshes)
  assert.equal(tri.slice(beds.firstMesh,workshop?.firstMesh).reduce((a,b)=>a+b),beds.triangles)
  assert.equal(flight.skies['47'],'night')
  for(const list of [scenes['46'].items,scenes['47'].items,beds.flight]){
    const props=list.map(i=>items[i].props)
    assert.equal(new Set(list).size,list.length)
    assert.equal(props.filter(p=>p?.restFor).length,86)
    assert.equal(props.filter(p=>p?.seat_id).length,423)
    assert.equal(new Set(props.map(p=>p?.restFor||p?.seat_id).filter(Boolean)).size,509)
    assert.equal(props.filter(p=>p?.pair==='First'&&p.length===2.07).length,8)
    assert.equal(props.filter(p=>p?.pair==='H'&&p.length===1.98).length,52)
    assert.equal(props.filter(p=>p?.pair==='V'&&p.length===1.98).length,26)
    for(const [code,e] of Object.entries(beds.eyes)){
      assert(list.includes(e.index))
      assert.equal(items[e.index].props.restFor,code)
      assert(e.frame>=17&&e.frame<=102&&Math.abs(1-Math.hypot(...e.direction))<.00001)
    }
  }
}
if(assembly){
  assert.deepEqual(scenes['45'].items,scenes['42'].items)
  assert.equal(assembly.membership.length,4250)
  assert.equal(assembly.groups.length,60)
  assert.equal(new Set(assembly.groups.map(g=>g.code)).size,assembly.groups.length)
  for(const [i,g] of assembly.groups.entries()){
    assert.equal(g.size,assembly.membership.filter(k=>i===k).length)
    assert(g.delta.length===3&&g.delta.every(Number.isFinite))
    assert(g.start>=0&&g.start<g.end&&g.end<=1&&assembly.families[g.family])
  }
}
if(travel){
  assert.deepEqual(travel.scenes,['43','44'])
  assert.deepEqual(travel.systems,['B','N','W'])
  assert.equal(travel.frames,241)
  assert.equal(flight.skies['43'],'cruise')
  for(const s of travel.scenes.map(k=>scenes[k])){
    assert.equal(new Set(s.items).size,s.items.length)
    assert.equal(s.items.reduce((n,id)=>n+tri[items[id].mesh],0),s.placed)
    assert.equal(s.cameras.length,11)
    assert.equal(s.items.filter(id=>items[id].props?.tyre).length,22)
    for(const id of s.items){
      const p=items[id].props
      if(p?.tyre)assert(p.travel!=null)
      if(p?.travel!=null)assert(travel.tracks[p.travel])
    }
  }
  for(const q of travel.tracks){
    assert([1,2,4,8].includes((q.length/10-1)/(travel.frames-1)))
    assert(q.every(Number.isFinite))
    for(let i=0;i<q.length;i+=10){
      assert(Math.abs(Math.hypot(...q.slice(i+3,i+7))-1)<.00001)
      assert(Math.min(...q.slice(i+7,i+10))>0)
      if(i)assert(q.slice(i+3,i+7).reduce((s,v,j)=>s+v*q[i+j-7],0)>=0)
    }
  }
}
if(anatomy){
  assert.equal(Object.keys(anatomy.axes).length,4)
  for(const key of ['41','42']){
    const s=scenes[key]
    assert.equal(new Set(s.items).size,s.items.length)
    assert.equal(s.items.reduce((n,id)=>n+tri[items[id].mesh],0),s.placed)
    assert.equal(s.items.filter(id=>items[id].props?.seat_id).length,509)
    for(const j of [1,2,3,4]){
      const group=s.items.filter(id=>items[id].props?.installation===j)
      assert.equal(group.filter(id=>items[id].props.layer==='Blades'&&items[id].props.half!=='Near').length,21)
    }
  }
  assert(scenes['42'].placed>49000000)
}
if(rotor){
  assert.deepEqual(rotor.scenes,['37','38','39','40'])
  assert.deepEqual(rotor.rates,{LP:3,IP:5,HP:-7})
  for(const key of rotor.scenes){
    const s=scenes[key]
    assert.equal(new Set(s.items).size,s.items.length)
    assert.equal(s.items.reduce((n,id)=>n+tri[items[id].mesh],0),s.placed)
    assert.equal(s.items.filter(id=>items[id].props.layer==='Blades').length,key==='38'?21:42)
    if(key==='40')assert.equal(s.items.filter(id=>items[id].props.shaft==='Fixed').length,0)
    if(key!=='38')assert.equal(s.items.filter(id=>items[id].props.layer==='Fan'&&items[id].props.count===24).length,1)
  }
}
if(night){
  const scene=scenes['27']
  assert.equal(scene.cameras.length,26)
  assert.equal(scene.items.reduce((s,id)=>s+tri[items[id].mesh],0),night.placed)
  assert.equal(scene.items.filter(i=>!!items[i].props?.seat_id).length,509)
  assert.equal(scene.items.filter(i=>items[i].name.startsWith('Lens • ')).length,525)
  assert.deepEqual(scene.items.filter(i=>items[i].name.endsWith(' • Services 52')).map(i=>items[i].name.slice(0,3)).sort(),['MLC','MLO','MRC','MRO'])
  assert.equal(flight.skies['27'],'night')
  assert(night.summit.every(i=>textures[i].name.startsWith('summit.png')))
}
if(flight){
  assert.deepEqual(scenes['24'].items,scenes['25'].items)
  const ids=scenes['24'].items
  assert.equal(new Set(ids).size,flight.counts.placed)
  assert.equal(ids.reduce((s,id)=>s+tri[items[id].mesh],0),flight.counts.triangles)
  assert.equal(ids.filter(i=>!!items[i].props?.seat_id).length,509)
  assert.equal(ids.filter(i=>items[i].props?.['Tyre station']||/NU • .*Radial tyre/.test(items[i].name)).length,22)
  assert(scenes['26'].items.every(id=>ids.includes(id)))
  assert(ids.length>scenes['26'].items.length)
}
if(motion){
  if(motion.knots){
    assert.equal(motion.knots.length,motion.steps+1)
    assert.equal(motion.knots[0],0)
    assert.equal(motion.knots.at(-1),1)
    assert(motion.knots.every((t,i,k)=>!i||t>k[i-1]))
  }
  if(motion.complete){
    assert.equal(motion.active.length,7072)
    assert.equal(motion.active.reduce((sum,id)=>sum+tri[items[id].mesh],0),56117432)
    assert.equal(motion.items.length,3372)
    assert.equal(motion.frames,1800)
    assert.equal(motion.shots.length,39)
    assert.equal(motion.complete.shafts.length,408)
    assert.equal(motion.active.filter(id=>items[id].props?.service).length,407)
    assert(Object.values(motion.animation).every(v=>v.length===motion.frames))
  }
  assert(motion.active.every(id=>tri[items[id].mesh]>0))
  assert.equal(new Set(motion.active).size,motion.active.length)
  assert.equal(motion.active.filter(id=>items[id].props?.seat_id).length,509)
  for(const entry of motion.items){
    assert(motion.active.includes(entry.index))
    if(entry.drivers){
      const m=meshes[items[entry.index].mesh]
      for(const sub of (m.h||m.l))assert.equal(sub[8].length,entry.drivers.length)
      assert(entry.drivers.every(k=>k in motion.keys))
    }
    for(const k of ['weights','samples'])if(k in entry){
      const track=motion.tracks[entry[k]]
      assert.equal(track.length,motion.steps+1)
      assert(track.every(sample=>sample.every(Number.isFinite)))
    }
  }
  console.log('Motion',motion.active.length,'placements,',motion.items.length,'driven or replaced nodes,',motion.tracks.length,'shared tracks')
}
if(anatomy){
  for(const k of ['01','02']){
    assert.deepEqual(scenes[k].items,scenes['42'].items)
    assert.equal(scenes[k].placed,scenes['42'].placed)
  }
}
const ids=anatomy?.reference||scenes['01'].items
assert.equal(ids.length,expected.instances)
assert.equal(ids.reduce((s,i)=>s+tri[items[i].mesh],0),expected.triangles)
assert.equal(new Set(ids.map(i=>items[i].props?.seat_id).filter(Boolean)).size,509)
for(const [id,scene] of Object.entries(scenes)) {
  assert(scene.items.every(i=>tri[items[i].mesh]>0))
  assert(scene.cameras.every(c=>c.focus?.length===3 && c.world.length===16))
  const n=scene.items.reduce((s,i)=>s+tri[items[i].mesh],0)
  const l=scene.items.reduce((s,i)=>s+meshes[items[i].mesh].l.reduce((q,x)=>q+x[3]/3,0),0)
  console.log(id,scene.title,n,l)
}
console.log({unique,total,maximum,blocks:blocks.length,textures:textures.length})
