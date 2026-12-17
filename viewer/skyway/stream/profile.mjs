// Run the original culling code against saved cameras and seats without
// a canvas, render loop or GPU. This is only a build-time packing hint.
import * as T from 'three'
import {chooseFirst} from './priority.mjs'
import {deflateSync} from 'node:zlib'
export async function profile(data,photos,panos,meta,{touch=false,rooms}={}){
  globalThis.window={aircraftManifest:deflateSync(JSON.stringify(data),{level:1}).toString('base64'),aircraftPhotos:photos,aircraftPanoramas:panos}
  globalThis.document={getElementById:()=>({getBoundingClientRect:()=>({top:0,bottom:0})})}
  globalThis.matchMedia=()=>({matches:touch})
  const {Aircraft}=await import('../../plane.js')
  const {A,all,seats}=await import('../../library.js')
  // Only selection is sampled. No animation, samples or textures needed.
  A.departure.rails=[]
  A.departure.samples=true
  const canvas={style:{},clientWidth:touch?440:1440,clientHeight:touch?796:900,addEventListener(){},removeEventListener(){},getRootNode(){return this},dataset:{}}
  const stage=Object.assign(Object.create(Aircraft.prototype),{
    canvas,pin:{},renderer:{},radiance:{meta},ticket:0,
    perspective:new T.PerspectiveCamera(),ortho:new T.OrthographicCamera(),
    resize(){this.project()},refresh:async()=>{}
  })
  const views=new Map()
  function record(key,shot,focus){
    stage.setShot(shot,focus)
    const state=stage.selection()
    const keys=()=>new Set(Array.from(state.selections.values(),b=>b.key))
    const initial=state.selections
    views.set(key,keys())
    if(rooms){
      chooseFirst(stage,state,A,rooms)
      if(state.selections!==initial)views.set('first/'+key,keys())
    }
  }
  for(const key of all)record(key,key)
  for(const [code,id] of seats)record(code,'01-01',{id,seated:true})
  for(const code of Object.keys(A.beds.eyes))record('bed/'+code,'01-01',{id:seats.get(code),seated:true,lying:true})
  if(rooms){
    for(const [key,p] of Object.entries(rooms.poses)){
      if(!key.startsWith('01_w'))continue
      stage.walk={pose:[...p,0,0]}
      record('walk/'+key,'01-15')
    }
    stage.walk=null
  }
  stage.orbit.dispose()
  return views
}
