// FOLDER points at a local TEST=1 build. Exercise the two visibility levels
// of every distinct suite and both vanities, then the live streamed views.
import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import {inflateSync} from 'node:zlib'
import {BufferAttribute,BufferGeometry,Matrix4,Vector3 as V} from 'three'
import {unpack,ready} from '../../decode.js'
import {test,home,FOLDER,aircraftFrame} from '../qa.mjs'
import {roses} from './cabin-detail-roses.js'
import {fitting,finishFitting} from './fittings.js'

async function packet(mesh,level){
  const [file,start]=mesh[level+'f']
  const bytes=await readFile(FOLDER+'/Atlas/stream/'+file+'.bin')
  const cut=12+bytes.readUInt32LE(0)
  const stream=inflateSync(bytes.subarray(12,cut)),visibility=inflateSync(bytes.subarray(cut))
  return {parts:unpack(stream,start,mesh[level]),visibility}
}

async function verify({name,transform,mesh},level){
  const {parts,visibility}=await packet(mesh,level)
  const {rose}=fitting(name),bouquet=rose==='bouquet'
  const xf=new Matrix4().fromArray(transform)
  let offset=mesh[level+'vis'],replaced=0
  for(const d of parts){
    const count=d.finish.length,g=new BufferGeometry()
    const access=new Uint8Array(visibility.subarray(offset,offset+count*2))
    offset+=count*2
    g.userData.prism=level==='h'?64:0
    g.setIndex(new BufferAttribute(d.index,1))
    for(const [key,value,size,norm] of [['position',d.position,3],['normal',d.normal,3,true],
        ['finish',d.finish,1],['access',access,2,true]])g.setAttribute(key,new BufferAttribute(value,size,norm))
    roses(g,d,rose)
    const idx=g.index.array
    if(d.uv||d.alpha){
      assert.equal(idx,d.index,'Artwork changed')
      continue
    }
    const {position,normal,finish}=g.attributes
    assert.ok(g.userData.pretrim&&position.count>count&&idx instanceof Uint16Array,name)
    assert.equal(d.targets.length,0,'Unexpected morph target')
    for(const attr of Object.values(g.attributes))assert.equal(attr.count,position.count)
    let kept=0
    for(let i=0;i<d.index.length;i+=3){
      const k=d.finish[d.index[i]]
      if(bouquet?k>=235&&k<=237:k===147||k===155)continue
      for(let j=0;j<3;j++)assert.equal(idx[kept++],d.index[i+j],'Lost a non-floral triangle')
    }
    const a=new V(),b=new V(),c=new V(),n=new V()
    assert.ok(idx.length>kept)
    for(let i=kept;i<idx.length;i+=3){
      a.fromBufferAttribute(position,idx[i])
      b.fromBufferAttribute(position,idx[i+1]).sub(a)
      c.fromBufferAttribute(position,idx[i+2]).sub(a)
      const face=b.cross(c)
      assert.ok(face.lengthSq()>1e-16,'Degenerate petal')
      for(let j=i;j<i+3;j++){
        n.fromBufferAttribute(normal,idx[j])
        assert.ok(Math.abs(n.length()-1)<.01&&n.dot(face)>0,'Bad normal')
        assert.ok(idx[j]>=count&&[235,236,237].includes(finish.getX(idx[j])))
      }
    }
    for(let i=count;i<position.count;i++){
      a.fromBufferAttribute(position,i)
      if(bouquet){
        assert.ok(a.y<-.112&&a.y>-.26&&a.x>-.51&&a.x<-.28&&a.z>=1.039&&a.z<1.31,'Mirror or basin')
      }else{
        a.applyMatrix4(xf)
        const x=name.at(-2)==='1'?12.779:14.859,y={A:-2.521,D:-.099,G:.099,K:2.521}[name.at(-1)]
        assert.ok(Math.abs(a.x-x)<.06&&Math.abs(a.y-y)<.06&&a.z>8.67&&a.z<8.82,'Suite clearance')
        if(i===count)assert.ok(Math.hypot(a.x-x,a.y-y)<.003,'Stem moved off vase')
      }
    }
    replaced++
  }
  assert.equal(replaced,1)
}

// Both basin lights should sit inside the underside of the panel,
// with enough lens left below it to illuminate the lettering and basin.
async function vanityLights({name,mesh},level){
  const {parts}=await packet(mesh,level)
  const d=parts.find(d=>!d.alpha&&!d.uv)
  finishFitting(fitting(name),d)
  const lips=[[],[]]
  let panel=Infinity
  for(let i=0;i<d.finish.length;i++){
    const [x,,z]=d.position.subarray(3*i,3*i+3)
    if(d.finish[i]===212&&z>1.08)panel=Math.min(z,panel)
    if(d.finish[i]===220&&z<1.17)lips[+(x>0)].push(z)
  }
  for(const heights of lips)assert(Math.min(...heights)<panel-.003&&
    Math.max(...heights)>panel+.001,'Detached diffuser in '+name+' '+level)
}

// The aft well shares one strip channel with the upper aisle. Check the
// complete interpolation footprint, including the 75 mm normal bias. Only
// a pair of fixture IDs can be treated as a linearly filtered binary mask.
async function stairLights(){
  const packet=async name=>inflateSync(await readFile(FOLDER+'/Atlas/stream/'+name+'.bin'))
  const {luminaires}=JSON.parse(await packet('radiance'))
  for(const bank of ['cabin','boarding']){
    const {size:[w,h,d],origin,step}=luminaires[bank]
    const b=await packet('cabin-strips-'+bank)
    const range=(a,c,k)=>[Math.floor((a-.075-origin[k])/step),Math.ceil((c+.075-origin[k])/step)]
    const [x0,x1]=range(55.01,57.18,0),[y0,y1]=range(-2,.54,1),[z0,z1]=range(7.5,8.66,2)
    const slice=4*w*h*d,seen=new Set()
    let blends=0
    for(let z=z0;z<z1;z++)for(let y=y0;y<y1;y++)for(let x=x0;x<x1;x++){
      const origin=4*((z*h+y)*w+x)+2
      let any=false,mask=0
      for(let k=0;k<8;k++){
        const i=origin+4*((k&1)+w*((k>>1&1)+h*(k>>2)))
        if(b[i+slice]){seen.add(b[i]);any=true}
        mask|=b[i]===90?1:b[i]===140?2:4
      }
      if(any)assert.equal(mask&4,0,'Unexpected light in '+bank+' stair volume')
      if(any&&mask===3)blends++
    }
    assert.deepEqual([...seen].sort((a,b)=>a-b),[90,140])
    assert.ok(blends>0)
    console.log(bank,blends,'mixed stair cells')
  }
}

async function stairSurfaces(frame){
  const rays=await frame.evaluate(async()=>{
    const {plane,A}=modelQA,{T}=roomPriority
    const cast=new T.Raycaster(),p=new T.Vector3(53.742,-1.34,6.66)
    const points=[]
    // Check the catalogue bounds that guide streaming in a close view.
    const ref=A.scenes['01'].items.find(k=>A.items[k].name==='WC M5C • Side panels')
    const item=A.items[ref]
    const boxes=plane.model.children.filter(o=>o.userData.ids?.includes(ref))
    for(const obj of boxes){
      obj.geometry.computeBoundingBox()
      const box=obj.geometry.boundingBox.clone().applyMatrix4(item.xf)
      if(!item.box.clone().expandByScalar(.001).containsBox(box))throw Error('Stale stair dimensions')
    }
    // Both sides of the well, the narrow top corners and the first tread.
    for(const s of [-1,1])for(const point of [[55.895,s*.13,7.61],[55.906,s*.2,7.448],
        [55.59,s*1.877,7.73],[55.42,s*1.169,5.334]]){
      p.y=s*1.34
      // In portrait, the starboard door is outside the preset frustum.
      // Let the streamer see each probe before checking the front surface.
      plane.live.position.copy(p)
      plane.orbit.target.fromArray(point)
      plane.live.lookAt(plane.orbit.target)
      plane.live.updateMatrixWorld(true)
      await plane.refresh()
      plane.draw()
      cast.set(p,new T.Vector3(...point).sub(p).normalize())
      const hit=cast.intersectObjects(plane.model.children,false)[0]
      const obj=hit?.object,id=obj?.userData.ids?.[hit.instanceId??0]
      points.push([point,A.items[id]?.name,hit?.point.toArray()])
    }
    return points
  })
  for(const [[,y,z],name] of rays){
    // The starboard room stands in front of one jamb and the lower landing.
    const expected=z===7.73?'M • Ceiling & curved outboard panels':
      z===7.61?'WC M5C • Side panels':
      z===7.448?(y>0?'WC M5R • Side panels':'WC M5C • Side panels'):
      y>0?'WC M5R • Door':'R01 • Radiused stair & handrails'
    assert.equal(name,expected,JSON.stringify(rays))
  }
  console.log(rays.length,'rays to the aft partitions and treads')
}

await ready
await stairLights()
await test(async({page})=>{
  await page.goto(home+'#model/01-25')
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA)
  const frame=aircraftFrame(page)
  const settle=()=>frame.waitForFunction(()=>modelQA.plane.canvas.dataset.stream==='complete'&&
    !modelQA.plane.initial&&!document.body.hasAttribute('aria-busy'))
  await settle()
  const lights=await frame.evaluate(()=>{
    const {A}=modelQA
    return A.scenes['01'].items.map(k=>A.items[k]).filter(x=>x.props?.component==='Vanity')
      .map(x=>({name:x.name,mesh:A.meshes[x.mesh]}))
  })
  assert.equal(lights.length,15)
  for(const item of lights)for(const level of ['l','h'])await vanityLights(item,level)
  console.log('Checked both levels of',lights.length*2,'vanity diffusers')
  const items=await frame.evaluate(()=>modelQA.A.items.filter(x=>x.xf.elements[14]<9&&
    (x.props?.component==='Rose vanity'||/^(Bed • )?[12][ADGK]$/.test(x.name)))
    .map(x=>({name:x.name,transform:x.xf.toArray(),mesh:modelQA.A.meshes[x.mesh]})))
  assert.equal(items.length,26)
  for(const item of items)for(const level of ['l','h'])await verify(item,level)
  console.log('Checked seats, reclining versions, beds and vanities',items.length*2)
  for(const [key,mark] of [['model/01-25','Rose vanity'],['model/01-23','1A'],
      ['sit/1A/01-01','1A'],['bed/1A/27-01','Bed • 1A'],['model/01-35','stair']]){
    if(key!=='model/01-25'){
      const rev=await frame.evaluate(()=>modelQA.plane.revision)
      await page.evaluate(k=>flightQA.bookmark.to(k),key)
      await frame.waitForFunction(r=>modelQA.plane.revision>r,rev)
      await settle()
    }
    if(mark==='stair'){await stairSurfaces(frame);continue}
    const petals=await frame.evaluate(mark=>{
      const {plane,A}=modelQA
      let n=0
      for(const obj of plane.model.children){
        if(!obj.visible||!obj.userData.ids?.some(i=>A.items[i].name.endsWith(mark)))continue
        const {attributes,index}=obj.geometry
        if(!index||!attributes.finish)continue
        for(let i=0;i<index.count;i+=3)if(attributes.finish.getX(index.getX(i))===236)n++
      }
      return n
    },mark)
    console.log(key,petals,'petal faces')
    assert.ok(petals>4000,key+' missing or clipped rose')
  }
})
