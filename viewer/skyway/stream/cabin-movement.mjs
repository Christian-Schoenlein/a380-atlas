// Patch only the network edition. Keep the offline model, maintenance
// cutaways and isolated parts on their original drawing and picking paths.
export function cabinMovement(js,patch){
  js=patch(js,'  obj.box=new T.Box3',`  const kind=landingPart(obj.name)
  if(kind)mesh.landing=kind
  const part=fitting(obj.name)
  if(part)mesh.fitting=part
  obj.box=new T.Box3`)
  // Include the fitted jambs and roof when selecting streaming levels.
  js=patch(js,'  obj.size=obj.box',`  if(part==='stairHeader'){
    const header=new T.Box3(new V(-.142,0,0),new V(1.122,.776,2.42))
    obj.box.union(header.applyMatrix4(obj.xf))
  }
  obj.size=obj.box`)
  js=patch(js,"      g.setAttribute('position',",`      if(mesh.landing)refit(mesh.landing,g,d)
      g.setAttribute('position',`)
  js=patch(js,'      pos+=n',`      if(mesh.fitting)finishFitting(mesh.fitting,d,ao)
      pos+=n`)
  js=patch(js,'      g.setIndex(new T.BufferAttribute(d.index,1))',`      g.setIndex(new T.BufferAttribute(d.index,1))
      if(mesh.fitting==='beverage')carafes(g,d,ao)
      if(mesh.fitting==='stairHeader')fitStairReturn(g,d)
      if(mesh.fitting?.rose)roses(g,d,mesh.fitting.rose)`)
  js=patch(js,'      coat(shader,this,d.alpha,d.braid)',`      coat(shader,this,d.alpha,d.braid)
      if(cabin&&!d.alpha&&this.surfaceUniforms)shader.vertexShader=shader.vertexShader.replace(
        '#include <project_vertex>',roseTone+'\\n#include <project_vertex>')`)
  // A 16.7 mm light sample spans several bevels of a moulded window
  // reveal. Use the continuous room field there and keep screen contacts.
  // The key separates materials, but they share the same GPU program.
  js=patch(js,'braid,pane},weight}',"braid,pane,lining:mesh.fitting==='reveal'||mesh.fitting==='windshield'?mesh.fitting:''},weight}")
  js=patch(js,"+'@'+features+'#'+block","+'@'+features+(d.lining||'')+'#'+block")
  js=patch(js,'light.cabin.install(shader,true,d.alpha===2,partition)',`{
        light.cabin.install(shader,true,d.alpha===2,partition,d.lining==='reveal')
        if(d.lining)shader.uniforms.nearParameters={value:new T.Vector4()}
      }`)
  // Rows 95–99 reuse the centre-bank upholstery from the main cabin.
  // The deck belongs to a physical seat instance, not its shared mesh.
  js=patch(js,'  obj.cabinLevel=g===9',`  obj.cabinLevel=(g===9||g===10)&&obj.props?.seat_id
    ?(obj.path[0]===A.groups[10]?1:-1)
    :g===9`)
  js=patch(js,'  obj.concealed=', '  obj.passageWall=passageWall(obj)\n  obj.concealed=')
  js=patch(js,'    const twoLevels=this.seated',`    const walking=!!this.walk
    const twoLevels=this.seated`)
  js=patch(js,'      if(this.seated){\n        if(p.concealed)',`      const shell=this.seated?p.passageWall:0
      if(this.seated){
        if(p.concealed)`)
  js=patch(js,'if(p.group===7&&eye.x>12)continue','if(p.group===7&&eye.x>12&&!shell)continue')
  js=patch(js,'p.cabinLevel!==deck&&(!twoLevels','p.cabinLevel!==deck&&!(walking&&shell)&&(!twoLevels')
  js=patch(js,'(p.group===9||p.group===10)&&dx>24.5','(p.group===9||p.group===10)&&!walking&&dx>24.5')
  js=patch(js,'p.box.distanceToPoint(eye)>14.8&&p.group!==9',`shell!==2&&!(walking&&p.group>=11&&p.group<=18)&&p.box.distanceToPoint(eye)>14.8&&p.group!==9`)
  js=patch(js,'if(this.seated&&p.group===0&&p.name.includes',`if(shell===2)high=true
      if(walking&&(p.group>=9&&p.group<=18||
          p.group<=1&&/^[MU]\\d[LR] • /.test(p.name)))high=true
      if(this.seated&&p.group===0&&p.name.includes`)
  js=patch(js,'    plates.append(next)', '    triangles+=fitLanding(this,next,A)\n    if(this.seated)fitJambs(this,next,A)\n    plates.append(next)')
  // Keep the seat geometry instanced, but limit each visibility union
  // to a section of the cabin. Otherwise a single close chair enables
  // the stitching and undercarriage on every seat right down the aisle.
  js=patch(js,'const batchKey=key+sign+',`const chunk=walking&&!p.plate&&(p.group===9||p.group===10)
        ?Math.floor(p.mid.x/(window.LIGHT_TUNE?.sectionLength||6)):null
      const batchKey=key+sign+(chunk===null?'':'row'+chunk+'_')+`)
  return "import {roses,roseTone} from './skyway/inspector/cabin-detail-roses.js'\n"+
    "import {fitStairReturn} from './skyway/inspector/aft-stair.js'\n"+
    "import {carafes} from './skyway/inspector/carafes.js'\n"+
    "import {fitting,finishFitting} from './skyway/inspector/fittings.js'\n"+
    "import {landingPart,refit,fitLanding} from './skyway/inspector/landing/geometry.js'\n"+
    "import {passageWall,fitJambs} from './skyway/stream/cabin-shell.js'\n"+js
}
