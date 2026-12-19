import * as T from 'three'
import {firstFrame} from '../../first-frame.js'
import {airframe,packet} from './air.js'
import {atmosphere} from './sky.js'
import {marker,quarter} from './camera.js'
import {wake,lamps} from './weather.js'
import {loadDecks} from '../decks/index.js'

const base=new URL('./air/',location.href).href
const camera=new T.PerspectiveCamera(42,innerWidth/innerHeight,.1,640)
const signal=new AbortController().signal
const scene=new T.Scene()
const r=new T.WebGLRenderer({antialias:true,canvas:document.querySelector('canvas'),powerPreference:'high-performance',preserveDrawingBuffer:true})
r.setSize(innerWidth,innerHeight)
r.setPixelRatio(devicePixelRatio)
const now=()=>performance.now()
const load=now()
const [air,sky]=await Promise.all([airframe(base,signal),atmosphere(base,signal),firstFrame(r.getContext())])
const loaded=now()
const wind=wake(air.meta.fans,air.surface),bulbs=lamps()
sky.uniforms.vapor.value=wind.cloud
scene.add(sky.sky,air.root,wind.root,bulbs.root)
air.shadows(r,4096)
const scratch=now()
const refs=air.meta.assembly
let inside=null,core=null,turned=false
const mix=T.MathUtils
const motions={}
window.show=async function(id,state={}){
  const {time=0,openness=0,cut=75,side=1,spread=0,hideWing=false,heading,exteriorOnly,cloud=.0,shadows=true}=state
  if(!turned&&(heading||id==='complete')){
    for(const key of air.meta.predict?['bank','far']:['orbit'])air.include(await packet(base,key,signal))
    turned=true
    air.shadows(r,4096)
  }
  if(!exteriorOnly&&(spread||openness)&&!inside){
    inside=await loadDecks({base:new URL('../decks/',base).href,signal})
    Object.values(inside.groups).forEach(o=>scene.add(o))
    core=air.include(await packet(base,air.meta.predict?'ribs':'machinery',signal))
  }
  if(id==='match'||id==='complete')marker(camera,air.meta.camera)
  if(id.startsWith('home'))marker(camera,air.meta.camera,.748,-.126)
  if(heading)quarter(camera,...heading)
  const info={time,openness,cut,side,spread}
  air.update(info)
  if(!shadows)air.surface.shadows.value=0
  if(inside){
    inside.update(info)
    for(const piece of core)piece.visible=spread>0
    for(const {code,start,end,delta} of refs) {
      const o=air.groups[code]||inside.groups[code]
      if(!o)continue
      const mask=code==='nose'||/^[bw][tb][LR]$/.test(code)
      const wing=new RegExp('^(wing|cap)'+(side>0?'R':'L')+'$|^(engine|cowl|pylon)['+(side>0?'34':'12')+']$').test(code)
      o.visible=!(mask&&spread<.24||hideWing&&wing||(!air.groups[code]&&!spread&&!openness))
      o.position.fromArray(delta).multiplyScalar(mix.smoothstep(spread,start,end))
    }
  }
  const quiet=(id==='match'||id==='complete')
  wind.update(time,quiet?0:(1-spread))
  bulbs.update(time,quiet?0:1-spread,r.domElement.height,air)
  sky.uniforms.density.value=quiet?0:1
  sky.update(camera,time,cloud)
  r.render(scene,camera)
  return [r.info.render.calls,r.info.render.triangles]
}
window.debug={air,sky,r,scene,cam:camera}
const stats=await window.show('home')
window.test={load:loaded-load,shadow:scratch-loaded,start:now()-load,stats}
