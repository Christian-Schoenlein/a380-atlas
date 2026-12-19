import * as T from 'three'
import common from './alps.glsl'
import lamps from './arve.glsl'

// A lamp uses 6 bytes. Route samples need only signed east/north metres.
// Both sit on the same triangles as the chalet foundations.
function circuits(buffer){
  const words=new Int16Array(buffer),[fixed,routes]=words
  const invalid=()=>{throw Error('Invalid valley lighting survey')}
  if(!(fixed>0&&routes>0&&fixed*3+2<words.length)||words.length>150000)invalid()
  const tracks=[],sites=[]
  function append(i){
    const x=words[i],y=words[i+1]
    if(Math.abs(x+7000)>14000||Math.abs(y-10000)>14000)invalid()
    sites.push(x,y,0,0)
  }
  let seed=8464
  function random(){
    seed^=seed<<13;seed^=seed>>>17;seed^=seed<<5
    return (seed>>>0)/4294967296
  }
  let i=2
  for(let n=0;n<fixed;n++,i+=3)append(i)
  for(let r=0;r<routes;r++){
    const n=words[i++],both=words[i++],start=sites.length/4
    if(!(n>1&&i+n*2<=words.length&&(both===1||both===0)))invalid()
    for(let j=0;j<n;j++,i+=2)append(i)
    for(const direction of both?[1,-1]:[1]){
      const slots=Math.max(1,Math.round(n/(both?17:12)))
      const speed=(both?1.57+random()*.72:2.31+random()*.93)*direction
      for(let j=0;j<slots;j++){
        if(random()>.57)continue
        tracks.push({start,n:n-1,speed,offset:(j+.74*random())*(n-1)/slots,
          intensity:.62+.38*random(),lane:both?1.92:0})
      }
    }
  }
  if(i!==words.length)invalid()
  const lots=new Int16Array(sites)
  const floors=new Float32Array(3*lots.length/4)
  const position=new T.BufferAttribute(new Float32Array((fixed+tracks.length)*3),3).setUsage(T.DynamicDrawUsage)
  const beam=new T.BufferAttribute(new Float32Array((fixed+tracks.length)*4),4).setUsage(T.DynamicDrawUsage)
  for(let k=0;k<fixed;k++){
    const code=words[3*k+4]
    beam.setXYZW(k,(code&255)/255,((code>>8)&255)/255,0,0)
  }
  const geometry=new T.BufferGeometry()
  geometry.setAttribute('position',position)
  geometry.setAttribute('beam',beam)
  let previous,instant
  function move(chart,map,time){
    if(previous===chart&&time===instant)return
    const dirty=previous!==chart
    if(dirty){
      chart.fit(map,lots,floors)
      for(let k=0;k<fixed;k++)position.setXYZ(k,lots[4*k],lots[4*k+1],floors[k*3]+6.5)
      previous=chart
    }
    instant=time
    for(let k=0;k<tracks.length;k++){
      const {start,n,speed,offset,intensity,lane}=tracks[k]
      const x=offset+speed*time,t=x-n*Math.floor(x/n)
      const j=start+Math.floor(t),u=t-Math.floor(t)
      const dx=lots[4*j+4]-lots[4*j],dy=lots[4*j+5]-lots[4*j+1]
      const scale=Math.sign(speed)/Math.max(1,Math.hypot(dx,dy))
      const a=dx*scale,b=dy*scale
      const z=floors[3*j]*(1-u)+floors[3*j+3]*u
      const height=z+2.35+lane*(b*floors[3*j+1]-a*floors[3*j+2])
      position.setXYZ(fixed+k,lots[4*j]+dx*u+b*lane,lots[4*j+1]+dy*u-a*lane,height)
      beam.setXYZW(fixed+k,intensity*Math.min(1,.27*t,.27*(n-t)),-1,a,b)
    }
    for(const attr of [beam,position]){
      const first=dirty?0:fixed*attr.itemSize
      attr.clearUpdateRanges()
      attr.addUpdateRange(first,attr.array.length-first)
      attr.needsUpdate=true
    }
  }
  return {geometry,move}
}

export async function arve({base,signal,uniforms,link,scene,renderer}){
  const limit=AbortSignal.any?AbortSignal.any([signal,AbortSignal.timeout(24000)]):signal
  const response=await fetch(base+'arve.bin',{signal:limit})
  if(!response.ok)throw Error('Missing valley lighting survey')
  const bytes=await response.arrayBuffer()
  signal.throwIfAborted()
  const {geometry,move}=circuits(bytes)
  const resolution=new T.Vector2()
  const material=new T.ShaderMaterial({
    uniforms:{...uniforms,resolution:{value:resolution}},
    depthWrite:false,blending:T.CustomBlending,blendSrc:T.OneFactor,blendDst:T.OneFactor,
    vertexShader:'#define BEAMS\n'+common+lamps,
    fragmentShader:lamps
  })
  const lights=new T.Points(geometry,material)
  lights.frustumCulled=lights.visible=false
  lights.name='Arve valley roads'
  lights.renderOrder=10004
  function dispose(){
    scene.remove(lights)
    geometry.dispose()
    material.dispose()
  }
  try{
    const scratch=new T.Scene()
    scratch.children=[lights]
    await link(scratch)
    signal.throwIfAborted()
    scene.add(lights)
  }catch(error){dispose();throw error}
  return {dispose,update(chart){
    lights.visible=!!chart&&uniforms.illuminated.value>0&&uniforms.day.value<1
    if(!lights.visible)return
    renderer.getDrawingBufferSize(resolution)
    move(chart,uniforms.terrain.value.image.data,uniforms.snowTime.value)
  }}
}
