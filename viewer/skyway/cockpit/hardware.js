import * as T from 'three'
import {controls,controlValue,glare,overhead,main,pedestal,radians} from './layout.js'
import {ranges,dimmers} from './systems.js'
import {windshield} from './windshield.js'

// The station names and corrections apply to both the individually
// selectable panels and their camera-visible quads in the Explore bake.
export function fitLegends(name,pos,matrix,write){
  const masters=name.includes('FD · Masters • engine start')
  const standby=name.includes('FD · Independent standby instrument')
  const checks=name.includes('FD · ECAM • system selection')
  if(!masters&&!standby&&!checks)return
  const local=(standby?main:pedestal).matrix.clone().invert().multiply(matrix)
  const offset=new T.Matrix3().setFromMatrix4(local.clone().invert())
  const pt=new T.Vector3(),normal=new T.Vector3()
  for(let i=0;i+3<pos.count;i+=4){
    pt.set(0,0,0)
    for(let j=i;j<i+4;j++)pt.add(normal.fromBufferAttribute(pos,j))
    pt.multiplyScalar(.25).applyMatrix4(local).multiplyScalar(1000)
    const x=Math.round(pt.x),y=Math.round(pt.y)
    if(masters&&(y===-6||y===-27)){
      const centre=x+18
      pt.set(centre-Math.sign(centre)*16.2-x,y===-6?30:6,2.52)
    }else if(standby&&x===-256&&y>=70&&y<=94)pt.set(0,4+(94-y)/8,0)
    else if(checks&&Math.abs(x)<20&&y===-86)pt.set(0,0,-1)
    else continue
    pt.multiplyScalar(.001).applyMatrix3(offset)
    const out=write()
    for(let j=i;j<i+4;j++)out.setXYZ(j,pos.getX(j)+pt.x,pos.getY(j)+pt.y,pos.getZ(j)+pt.z)
  }
}

// The exporter batches a complete panel (including knobs) by material. Cache
// just the moving vertices in pivot space and leave the shared source intact.
export function hardware(stage,items,reduced){
  const originals=new Map(),moving=[],presses=new Map()
  const parts=stage.model.children.map(mesh=>({mesh,name:items[mesh.userData.ids[0]].name}))
  const local=new T.Matrix4(),pt=new T.Vector3(),normal=new T.Vector3()
  const transform=new T.Matrix4(),rotation=new T.Matrix4(),inverse=new T.Matrix4()
  function localCopy(mesh){
    if(!originals.has(mesh)){
      const source=mesh.geometry
      originals.set(mesh,source)
      mesh.geometry=source.clone()
      // The small rotating parts can move outside their rest-pose bounds.
      mesh.geometry.computeBoundingSphere()
      mesh.geometry.boundingSphere.radius+=.19
      mesh.geometry.attributes.position.setUsage(T.DynamicDrawUsage)
      mesh.geometry.attributes.normal?.setUsage(T.DynamicDrawUsage)
    }
    return mesh.geometry
  }
  // The park model bakes green light into the gear arrows, RTO, RMP
  // and transponder lamps. A cold bus should leave dark lenses instead.
  for(const {mesh,name} of parts){
    if(!/^FD · (Gear lever|Surveillance|.*RMP •)/.test(name))continue
    const source=mesh.geometry.attributes.finish
    const indices=[]
    for(let i=0;i<source?.count;i++)if(source.getX(i)===99)indices.push(i)
    if(!indices.length)continue
    const finish=localCopy(mesh).attributes.finish
    let active=true
    moving.push(s=>{
      if(active===s.power)return false
      active=s.power
      for(const i of indices)finish.setX(i,active?99:96)
      finish.needsUpdate=true
      return true
    })
  }
  // The labels are individual atlas quads. Lift the buried ON/OFF legends
  // onto the faces of the engine gates, clear ATT/HDG of the speed placard
  // and recess the two unsupported font glyphs behind the new check marks.
  for(const {mesh,name} of parts){
    const fields=mesh.geometry.attributes
    if(!fields.uv||fields.finish?.getX(0)!==95)continue
    fitLegends(name,fields.position,mesh.matrixWorld,()=>localCopy(mesh).attributes.position)
  }
  function joint(item,part,origin,select,axis,read){
    const {p,id}=item
    const base=p.matrix.clone().setPosition(p(...origin))
    const groups=[]
    for(const {mesh,name} of parts){
      if(!name.includes('FD · '+part))continue
      const geometry=originals.get(mesh)||mesh.geometry
      const {position,normal:attr}=geometry.attributes
      local.copy(base).invert().multiply(mesh.matrixWorld)
      const indices=[]
      for(let i=0;i<position.count;i++){
        pt.fromBufferAttribute(position,i).applyMatrix4(local).multiplyScalar(1000)
        if(select(pt))indices.push(i)
      }
      if(!indices.length)continue
      localCopy(mesh)
      groups.push({mesh,indices,position,attr,toLocal:local.clone(),fromLocal:local.clone().invert()})
    }
    inverse.copy(base).invert()
    const anchors=[item,item.label].filter(Boolean).map(({at})=>({at,rest:at.clone().applyMatrix4(inverse)}))
    let last
    moving.push((state,k)=>{
      const end=read(controlValue(state,id))
      if(last===end)return false
      const delta=last==null?0:end-last
      // A heading crossing north travels through zero. Interpolate the
      // shorter path for rotary encoders, even on a large slider change.
      const arc=axis==='roll'&&item.view==='fcu'?Math.atan2(Math.sin(delta),Math.cos(delta)):delta
      last=k===1||axis==='push'||Math.abs(arc)<(axis==='slide'?.0001:.001)?end:last+arc*k
      if(axis==='slide')rotation.makeTranslation(0,last,0)
      else if(axis==='push')rotation.makeTranslation(0,0,last)
      else if(axis==='roll')rotation.makeRotationZ(last)
      else rotation.makeRotationX(last)
      for(const {at,rest} of anchors)at.copy(rest).applyMatrix4(rotation).applyMatrix4(base)
      for(const {mesh,indices,position,attr,toLocal,fromLocal} of groups){
        const g=mesh.geometry.attributes
        transform.multiplyMatrices(fromLocal,rotation).multiply(toLocal)
        for(const i of indices){
          pt.fromBufferAttribute(position,i).applyMatrix4(transform)
          g.position.setXYZ(i,pt.x,pt.y,pt.z)
          if(attr&&axis!=='slide'&&axis!=='push'){
            normal.fromBufferAttribute(attr,i).transformDirection(transform)
            g.normal.setXYZ(i,normal.x,normal.y,normal.z)
          }
        }
        g.position.needsUpdate=true
        if(attr&&axis!=='slide'&&axis!=='push')g.normal.needsUpdate=true
      }
      return true
    })
  }
  const sq=v=>v*v
  for(const item of controls){
    const {id,x,y,p,kind}=item
    item.at.copy(p(x,y+(kind==='toggle'?item.reverse?-9:9:0),item.z))
    item.stroke=0
    if(/^eng[1-4]$/.test(id)){
      // The gate is fixed. The chromed shaft, handle and numeral move as one.
      joint(item,'Masters • engine start',[x,-14,9],v=>Math.abs(v.x)<15&&v.z>.18,'pitch',on=>on?0:.74)
    }else if(kind==='thrust'){
      item.label.at.copy(item.label.rest)
      joint(item,'Thrust lever '+id.slice(-1),[x,148,19],()=>true,'pitch',t=>.36-.73*t)
    }else if(id==='park'){
      joint(item,'Parking brake',[x,y,4],v=>sq(v.x)+sq(v.y)<880&&v.z>-.7,'roll',on=>on?0:-1.22)
    }else if(id==='flaps'||id==='spoilers'){
      joint(item,id==='flaps'?'Flap gate':'Speedbrake gate',[x,-274,0],v=>v.z>4.65||v.z>2.42&&Math.abs(v.x)<6.6&&Math.abs(v.y-23)<7,
        'slide',n=>(21-n*21)*.001)
    }else if(kind==='toggle'){
      joint(item,x>210?'OVHD • INT LT':'OVHD • EXT   LT',[x,y,4],
        v=>Math.abs(v.x)<4.5&&Math.abs(v.y)<15&&v.z>1.08,'pitch',
        on=>item.reverse?(on?-.93:0):(on?0:.93))
    }else if(kind==='key'){
      const radio=id.startsWith('radio:')
      const bank={electric:'ELEC',air:'AIR',fuel:'FUEL',apu:'APU   /'}
      const panel=item.view==='efis'?'L • electronic':p===glare?'FCU • speed':
        p===overhead?'OVHD • '+bank[item.view]:radio?'Left RMP':'ECAM • system selection'
      const halfWidth=item.view==='efis'?item.size*.5+.1:radio?8.6:p===overhead?10.7:12.1
      const halfHeight=(item.height||16)/2+.15
      const threshold=radio&&x>-300&&x<-135?1:1.9
      joint(item,panel,[x,y,0],v=>Math.abs(v.x)<=halfWidth&&Math.abs(v.y)<=halfHeight&&v.z>threshold,
        'push',()=>-item.stroke)
    }else if(kind==='dial'&&id!=='mode'){
      const fcu=p===glare&&item.view==='fcu'
      const bag=item.view==='ois'
      const part=bag?'CAPT • Onboard Information':fcu?'FCU • speed':p===glare?'L • electronic':x>210?'OVHD • INT LT':'OVHD • EXT   LT'
      const angle=id==='hdg'?n=>-n*radians:id==='range'||id==='ndMode'?n=>{
        // The index marks lie on an ellipse. Account for the initial
        // rotation already present on each grip in the source geometry.
        const t=id==='range'?ranges.indexOf(n)/(ranges.length-1):n/4
        const a=(-116+232*t)*radians
        return (id==='range'?-25:35)*radians-Math.atan2(23*Math.sin(a),17*Math.cos(a))
      }:
        id==='wiper'?n=>1.35-1.53*n-16*radians:id==='bagPage'?n=>(2-n)*.83:Object.hasOwn(dimmers,id)?n=>{
          const [min,max]=dimmers[id]
          return (bag?-item.offset:item.reverse?24:-16)*radians+2.2-4.4*(n-min)/(max-min)
        }:n=>-.22*n/(id==='vs'||id==='alt'?100:1)
      joint(item,part,[x,y,0],v=>v.z>(fcu?4.7:bag?4.23:3.26)&&sq(v.x)+sq(v.y)<(fcu?199:bag?60:129),'roll',angle)
    }
  }
  const glass=windshield(stage,parts,localCopy,reduced)
  return {
    wipe:glass.animate,
    press(id){
      for(const c of controls)if(c.kind==='key'&&c.id===id)presses.set(c,0)
    },
    animate(s,dt,snap=false){
      for(const [key,elapsed] of presses){
        const t=Math.min(1,elapsed+dt/.19)
        key.stroke=.00165*Math.sin(Math.PI*Math.sqrt(t))
        if(t===1){key.stroke=0;presses.delete(key)}
        else presses.set(key,t)
      }
      const k=reduced||snap?1:1-Math.exp(-dt*23)
      let dirty=false
      for(const move of moving)if(move(s,k))dirty=true
      return dirty
    },
    dispose(){
      glass.dispose()
      for(const [mesh,source] of originals){
        mesh.geometry.dispose()
        mesh.geometry=source
      }
      originals.clear()
    }
  }
}
