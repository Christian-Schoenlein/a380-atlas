// Each seat label is a separate, uniquely textured part. Combine the two
// printed surfaces by material and nearby rows in the static cabin. Keep
// triangle ranges so a click still resolves to its exact seat and transform.
import * as T from 'three'
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js'

export class Placards {
  constructor(stage){
    this.rows=new Map()
    this.static=!(stage.assembly||stage.motion||stage.departure||stage.travel||stage.workshop||stage.rotor)
      &&window.LIGHT_TUNE?.placards!==false
  }
  collect(item,id,geometry,material){
    const key=material.id+' '+item.group+' '+Math.floor(item.mid.x/5)
    let group=this.rows.get(key)
    if(!group){
      group={ids:[],parts:[],ends:[],count:0,material}
      this.rows.set(key,group)
    }
    group.parts.push(geometry.clone().applyMatrix4(item.xf))
    group.count+=geometry.index.count/3
    group.ends.push(group.count)
    group.ids.push(id)
  }
  append(model){
    for(const {ids,parts,ends,material} of this.rows.values()){
      const combined=parts.length===1?parts[0]:mergeGeometries(parts)
      const mesh=new T.Mesh(combined,material)
      mesh.userData={ids,placards:ends}
      mesh.receiveShadow=true
      mesh.castShadow=true
      mesh.matrixAutoUpdate=false
      model.add(mesh)
    }
  }
}

export function pickedPart(hit){
  const {ids,placards}=hit.object.userData
  if(placards)return ids[placards.findIndex(end=>hit.faceIndex<end)]
  return ids[hit.instanceId||0]
}
