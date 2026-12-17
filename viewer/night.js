// The same physical cabin path is used by day and night. Only actual
// emissive surfaces, the reading lights and screen artwork change here.
import * as T from 'three'
import {A} from './library.js'
import {entertainment,screenFinish} from './entertainment.js'

const sensors=new Set([1,7,9,10,11,12,13,14,15,16,17,18,19,27])
export function lightingGroup(p) {
  if(!A.night)return null
  const n=A.night,interior=sensors.has(p.group)||p.id>=n.start
  const changes=n.overrides[p.name]||(p.on===undefined?null:{[n.lens]:p.on?[6,4.52,2.38]:[0,0,0]})
  const panel=window.LIGHT_TUNE?.nightDisplays===false?null:entertainment(p.name,n)
  const key=(changes?JSON.stringify(changes):'')+(panel?.key??'')
  const screen=panel?.pigment?-1:n.maps[n.screens[p.name]]
  return {key:(interior?'c':'x')+key+(screen??''),slot:key,interior,changes,screen,panel}
}

export function paint(lib,style) {
  if(!style)return lib.table
  if(!lib.layers)lib.layers=new Map()
  if(lib.layers.has(style.slot))return lib.layers.get(style.slot)
  const data=new Float32Array(lib.table.image.data)
  for(const [id,rgb] of Object.entries({...A.night.lamps,...style.changes}))data.set(rgb,Number(id)*12+8)
  if(style.panel){
    const row=screenFinish(A.finishes)
    if(row<0)throw new Error('Missing display coating')
    const {pigment,roughness,metal,level}=style.panel
    if(pigment){
      data.set(pigment,12*row)
      data.set([roughness,metal],12*row+4)
    }
    data.set([level,level,level],12*row+8)
  }
  const tex=new T.DataTexture(data,3,A.finishes.length,T.RGBAFormat,T.FloatType)
  tex.needsUpdate=true
  lib.layers.set(style.slot,tex)
  return tex
}


export function illuminate(shader,style){
  if(!style||style.interior)return
  shader.fragmentShader=shader.fragmentShader.replace('#include <opaque_fragment>',`
    // Red spill from the dorsal beacon. The actual logo spots are in the rig.
    vec3 a=vec3(vSurface.x,abs(vSurface.y),vSurface.z);
    float flash=exp2(-1.6*distance(a,vec3(24.8,.21,10.94)));
    outgoingLight+=diffuseColor.rgb*vec3(.34,.0,.001)*flash;
    #include <opaque_fragment>
  `)
}
