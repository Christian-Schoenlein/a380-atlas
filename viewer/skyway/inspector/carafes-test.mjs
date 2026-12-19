// Run against a local TEST=1 build with FOLDER, OUT and optionally WEBKIT=1
// MOBILE=1 DPR=2. Check both raw stream levels, then visible corridor packets.
import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import {inflateSync} from 'node:zlib'
import {BufferAttribute,BufferGeometry,Vector3} from 'three'
import {unpack,ready} from '../../decode.js'
import {test,home,FOLDER} from '../qa.mjs'
import {carafes} from './carafes.js'

async function verify(mesh,level){
  const [file,start]=mesh[level+'f']
  const bytes=await readFile(FOLDER+'/Atlas/stream/'+file+'.bin')
  const cut=12+bytes.readUInt32LE(0)
  const stream=inflateSync(bytes.subarray(12,cut)),visibility=inflateSync(bytes.subarray(cut))
  let offset=mesh[level+'vis']
  const high=level==='h'
  for(const d of unpack(stream,start,mesh[level])){
    const count=d.finish.length,g=new BufferGeometry()
    const access=new Uint8Array(visibility.subarray(offset,offset+count*2))
    offset+=count*2
    g.userData.prism=high?64:0
    g.setIndex(new BufferAttribute(d.index,1))
    for(const [key,value,size,norm] of [['position',d.position,3],['normal',d.normal,3,true],
        ['finish',d.finish,1],['access',access,2,true]])g.setAttribute(key,new BufferAttribute(value,size,norm))
    carafes(g,d,access)
    if(d.uv||d.alpha){
      assert.equal(g.index.array,d.index,'Artwork changed')
      continue
    }
    const {position,normal,finish}=g.attributes,idx=g.index.array
    assert.ok(g.userData.pretrim&&position.count>count)
    for(const attr of Object.values(g.attributes))assert.equal(attr.count,position.count)
    const a=new Vector3(),b=new Vector3(),c=new Vector3(),n=new Vector3()
    let retained=0,left=0,right=0
    for(let i=0;i<idx.length;i+=3){
      const id=idx[i]
      if(id<count){retained++;continue}
      a.fromBufferAttribute(position,id)
      b.fromBufferAttribute(position,idx[i+1]).sub(a)
      c.fromBufferAttribute(position,idx[i+2]).sub(a)
      const face=b.cross(c)
      assert.ok(face.lengthSq()>1e-14)
      for(let j=i;j<i+3;j++){
        n.fromBufferAttribute(normal,idx[j])
        assert.ok(Math.abs(n.length()-1)<.01&&n.dot(face)>0,'Bad normal')
      }
      assert.ok(Math.abs(a.x)<.184&&a.y>.115&&a.y<.306&&a.z>(high?.2509:.2469)&&a.z<.476,'Brewer clearance')
      if(finish.getX(id)===191)assert.ok(a.x>0,'Red insert on the coffee side')
      if(finish.getX(id)===209)a.x<0?left++:right++
    }
    assert.ok(left&&right)
    assert.equal(d.index.length/3-retained,high?2040:272,'Only the original pair should be removed')
  }
}

await ready
await test(async({page,shot})=>{
  await page.goto(home+'#walk/0')
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA)
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  const settled=()=>frame.waitForFunction(()=>modelQA.plane?.canvas.dataset.stream==='complete'&&
    modelQA.walker&&modelQA.plane.walk?.pose&&!document.body.hasAttribute('aria-busy'))
  await settled()
  const {items,meshes}=await frame.evaluate(()=>{
    const {A}=modelQA
    // Exclude the separate exploded copies sitting above and below the decks.
    const items=A.items.filter(item=>item.mid.z>6&&item.mid.z<10&&item.name.endsWith(' • Beverage'))
      .map(({name,id,mesh})=>({key:name.split(' ')[0],id,mesh}))
    return {items,meshes:[...new Set(items.map(item=>item.mesh))].map(id=>A.meshes[id])}
  })
  assert.equal(items.length,11)
  assert.equal(meshes.length,4)
  for(const mesh of meshes)for(const level of ['l','h'])await verify(mesh,level)
  for(const {id,key} of items){
    await frame.evaluate(async id=>{
      const {plane:s,A,walker}=modelQA,m=A.items[id].xf,{T}=roomPriority
      const eye=new T.Vector3(.044,-.29,.43).applyMatrix4(m)
      const gaze=new T.Vector3(0,.238,.348).applyMatrix4(m).sub(eye).normalize()
      const yaw=Math.atan2(gaze.y,gaze.x),pitch=Math.asin(gaze.z)
      s.walk.jump(eye.z>8?1:0,eye.x,eye.y,yaw,pitch)
      s.walk.pose=[...eye,yaw,pitch]
      s.walk.seekNearest()
      walker.sync(true)
      await new Promise(resolve=>setTimeout(resolve,375))
      await s.refresh()
      s.request()
    },id)
    await settled()
    const pair=await frame.evaluate(id=>{
      const {plane:s,A}=modelQA,m=A.items[id].xf,{T}=roomPriority
      const brewers=s.model.children.filter(o=>o.userData.ids?.includes(id)&&o.visible)
      const ray=new T.Raycaster()
      return [-.093,.093].map(x=>{
        ray.ray.origin.set(x,.10,.34).applyMatrix4(m)
        ray.ray.direction.set(0,1,0).transformDirection(m)
        const hit=ray.intersectObjects(brewers,false)[0]
        return hit?.object.geometry.attributes.finish.getX(hit.face.a)
      })
    },id)
    assert.deepEqual(pair,[209,209],key+' missing or clipped')
    await shot(key)
    console.log(key,pair)
  }
})
