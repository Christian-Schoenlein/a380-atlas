import * as T from 'three'
import {landBlend} from './land-blend.js'
import trees from './groves.glsl'

// A square is 384 m on each side. Submit only squares in the current
// view. Keep the candidate lattice and seed independent of resolution.
export function groves(common,uniforms,inside,touch){
  const n=touch?22:30,side=384
  const cells=new T.InstancedBufferAttribute(new Int16Array(54*54*2),2).setUsage(T.DynamicDrawUsage)
  const roots=new Float32Array(n*n*3)
  for(let i=0;i<n*n;i++){
    roots[3*i]=((i%n+.5)/n-.5)*side
    roots[3*i+1]=((Math.floor(i/n)+.5)/n-.5)*side
  }
  const geo=new T.InstancedBufferGeometry()
  geo.setAttribute('position',new T.BufferAttribute(roots,3))
  geo.setAttribute('square',cells)
  geo.instanceCount=0
  const material=new T.ShaderMaterial({uniforms,vertexShader:'#define SAPLINGS\n'+common+trees,
    fragmentShader:trees,depthWrite:false,...landBlend})
  const wood=new T.Points(geo,material)
  wood.visible=wood.frustumCulled=false
  wood.name='Garden canopy'
  wood.renderOrder=10006
  function update(active){
    wood.visible=false
    if(!active)return
    let k=0,dirty=false
    for(let i=-25;i<=25;i++)for(let j=-25;j<=25;j++){
      if(i*i+j*j>26*26)continue
      if(!inside(.384*i,.384*j,.392,11.5))continue
      if(cells.array[k]!==i*side||cells.array[k+1]!==j*side)dirty=true
      cells.array[k++]=i*side
      cells.array[k++]=j*side
    }
    if(k&&dirty){
      cells.clearUpdateRanges()
      cells.addUpdateRange(0,k)
      cells.needsUpdate=true
    }
    geo.instanceCount=k/2
    wood.visible=k>0
  }
  return {wood,update,dispose(){material.dispose();geo.dispose()}}
}
