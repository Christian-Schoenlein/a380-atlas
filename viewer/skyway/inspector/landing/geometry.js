// Detailed, interactive aircraft only. Preserve the hatch, upper stair,
// cockpit threshold, inscriptions and row 52 bulkhead at their exact datums.
import * as T from 'three'
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js'
import surround from './surround.json'
import cabinet from './cabinet.json'

export function landingPart(name){
  if(name===cabinet.name)return 'cabinet'
  if(name.startsWith('Flight deck approach •'))return 'entry'
  return /^(?:[MU] stairs • )?(F0[124]) • /.exec(name)?.[1]
}

// Match blender.py/remap on both levels of detail. Transform normals by
// the inverse transpose of each run's affine map, retaining bevel normals.
export function refit(kind,g,{position:p,normal:n}){
  delete g.userData.prism
  if(globalThis.__FLIGHT_DEBUG__&&window.LIGHT_TUNE?.surveyLanding)g.originalLanding=p.slice()
  const [front,trim,face,back]=cabinet.x,[rack,crest]=cabinet.depth
  for(let i=0;i<p.length;i+=3){
    const x=p[i],y=p[i+1],z=p[i+2],a=Math.abs(y)
    let scale=6/7,width=1,slope=0
    if(kind==='cabinet'){
      // Recess the literature shelf, keeping all six covers and the crane
      // rigid. Taper only the outer cheeks, outside the printed artwork.
      scale=1
      if(x<front)p[i]+=rack
      else if(x<trim){
        scale+=(crest-rack)/(trim-front)
        p[i]=front+rack+(x-front)*scale
      }else if(x<face)p[i]+=crest
      else{
        scale-=crest/(back-face)
        p[i]=back+(x-back)*scale
      }
      if(a>cabinet.flat){
        const edge=Math.sign(y)*(a-cabinet.flat),d=back-trim-crest
        const t=Math.max(0,Math.min(1,(back-p[i])/d))
        width=1-cabinet.taper*t
        p[i+1]=y-edge*cabinet.taper*t
        if(t>0&&t<1)slope=edge*cabinet.taper/d
      }
    }else if(kind==='entry'){
      if(a<.575&&z<6.61&&x>5.56){
        scale=1-.21/.955
        p[i]=5.56+(x-5.56)*scale
      }else{
        if(x>5.53&&x<5.61){
          if(y>-1.46&&y<-.88&&z>6.63&&z<6.99){
            p[i]+=.747;p[i+1]+=.322
          }else if(y>.635&&y<.969&&z>6.7&&z<6.85){
            p[i]+=.754;p[i+1]+=.047
          }
        }
        continue
      }
    }else{
      if(x>=10.946)continue
      if(kind==='F04'&&(z>7.68||x>9.72&&x<9.76&&z<5.5))continue
      if(kind==='F02'){
        if(a>.72)continue
        if(a>.698&&z>7.72){
          const t=Math.max(0,Math.min(1,(x-6.78)/4.24))
          if(z>7.55+2.503*t*t*(3-2*t))continue
        }
        if(x<9.687&&Math.abs(z-5.15)<.001&&(Math.abs(a-.655)<.0004||Math.abs(a-.714)<.0004)){
          p[i]=7.586+(x-7.026)*(2.099/2.659)
          continue
        }
        if(x>9.63&&x<9.78&&z<6.9&&!(x>9.75&&z>6.7)){
          if(z>6.7)p[i+2]-=.15
          continue
        }
      }
      p[i]=10.946+(x-10.946)*scale
    }
    const ny=n[i+1]/width,nx=n[i]/scale-slope*ny,nz=n[i+2]
    const len=Math.hypot(nx,ny,nz)
    if(len){
      n[i]=Math.round(127*nx/len)
      n[i+1]=Math.round(127*ny/len)
      n[i+2]=Math.round(127*nz/len)
    }
  }
}

function portal(){
  const p=[],n=[],f=[],ao=[],index=[]
  for(const [x,y,z,dx,dy,dz,finish,r] of surround){
    const box=new RoundedBoxGeometry(dx,dy,dz,1,r)
    const v=box.attributes.position.array,m=box.attributes.normal.array
    for(const s of [-1,1]){
      const seen=new Map()
      for(let i=0;i<v.length;i+=3){
        const vx=x+v[i],vy=s*y+v[i+1],vz=z+v[i+2]
        const nx=Math.round(m[i]*127),ny=Math.round(m[i+1]*127),nz=Math.round(m[i+2]*127)
        const key=[vx,vy,vz,nx,ny,nz].join('/')
        if(!seen.has(key)){
          seen.set(key,f.length)
          p.push(vx,vy,vz);n.push(nx,ny,nz);f.push(finish)
          const light=205+21*m[i]-28*Math.max(0,-s*m[i+1])-32*Math.max(0,-m[i+2])
          ao.push(Math.round(light),Math.round(light*.53))
        }
        index.push(seen.get(key))
      }
    }
    box.dispose()
  }
  const g=new T.BufferGeometry()
  g.setAttribute('position',new T.Float32BufferAttribute(p,3))
  g.setAttribute('normal',new T.Int8BufferAttribute(n,3,true))
  g.setAttribute('finish',new T.Uint16BufferAttribute(f,1))
  g.setAttribute('access',new T.Uint8BufferAttribute(ao,2,true))
  g.setIndex(index)
  return g
}

// Link the portal to the original object for picking, exploded displays,
// lighting and section clipping. Reuse its geometry across refreshes.
export function fitLanding(stage,model,A){
  const front=model.children.find(obj=>{
    const ids=obj.userData.ids
    return ids?.length===1&&A.meshes[A.items[ids[0]].mesh].landing==='entry'&&!obj.geometry.attributes.uv
  })
  if(!front)return 0
  const mesh=new T.Mesh(stage.portal??=portal(),front.material)
  mesh.matrix.copy(front.matrix)
  mesh.matrixAutoUpdate=false
  mesh.matrixWorldNeedsUpdate=true
  mesh.userData.ids=front.userData.ids
  mesh.castShadow=front.castShadow
  mesh.receiveShadow=front.receiveShadow
  model.add(mesh)
  return mesh.geometry.index.count/3
}
