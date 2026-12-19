// Leave the downloadable Blender companion untouched. This is the web
// edition's camera controller, attached where the inspector builds a view.
export function perspective(js,patch){
  js="import {approachPacket} from './skyway/inspector/approach.js'\n"+js
  js=patch(js,'name=>floorPacket(this.stage,name,block)','name=>approachPacket(this.stage,name,()=>floorPacket(this.stage,name,block))')
  js=patch(js,'  stop() {','  stop() {\n    this.eyeline?.approach?.cancel()')
  js=patch(js,'  setShot(id,selection=null,alternate=null) {',`  setShot(id,selection=null,alternate=null) {
    this.eyeline?.approach?.cancel()`)
  js=patch(js,'    this.revision++','    this.revision++\n    this.walk?.entered?.()')
  // The ordinary aisle walk culled closed washroom fixtures. If someone
  // entered from inside one, retain that room and leave its doorway open.
  js=patch(js,'        if(p.concealed)continue',`        const entered=this.walk?.room&&p.props?.lavatory===this.walk.room
        if(entered?p.props.component==='Door':p.concealed)continue`)
  js=patch(js,'    this.radiance.onDraw(cam)',`    if(this.walk?.meter&&!this.radiance.meter)this.walk.meter(this)
    this.radiance.onDraw(cam)`)
  // The departure's control pedestal is inside a closed cockpit.
  // Change the lens instead of dollying through the roof. Rotation,
  // panning and the flight timeline still use the ordinary controller.
  js=patch(js,"    this.orbit.addEventListener('change',()=>{",
    `    this.pedestalZoom=!!this.departure&&shot.id==='50-10'
    if(this.pedestalZoom)this.orbit.enableZoom=false
    this.eyeline=interior(this)
    if(this.eyeline)this.eyeline.bay=holdPlan(shot.id,A)
    this.orbit.addEventListener('change',()=>{
      this.eyeline?.hold()`)
  js=patch(js,'      if(!this.seated||!this.enabled)return','      if(!(this.seated||this.eyeline?.active||this.pedestalZoom)||!this.enabled)return')
  js=patch(js,'      if(!this.seated||!fingers.has(e.pointerId))return','      if(!(this.seated||this.eyeline?.active||this.pedestalZoom)||!fingers.has(e.pointerId))return')
  js=patch(js,'      this.magnify(Math.exp(-clamp(e.deltaY,-140,140)*.0027))',`      if(this.pedestalZoom){
        const units=e.deltaMode===1?16:e.deltaMode===2?100:e.ctrlKey?10:1
        this.magnify(Math.pow(.95,clamp(e.deltaY*units,-400,400)*.01*this.orbit.zoomSpeed))
      }else this.magnify(Math.exp(-clamp(e.deltaY,-140,140)*.0027))`)
  js=patch(js,'    if(this.seated)c.zoom=clamp',`    if(this.pedestalZoom){
      const wide=Math.max(.43,Math.tan(c.fov*Math.PI/360)/Math.tan(105*Math.PI/360))
      const next=clamp(c.zoom*factor,wide,4.2)
      if(next===c.zoom)return
      c.zoom=next
    }else if(this.seated||this.eyeline?.active)c.zoom=clamp`)
  js=patch(js,'    const focus=this.orbit.target','    const hold=activeHold(this)\n    const reserve=hold?.room||panorama(this,frustum)\n    const focus=this.orbit.target')
  js=patch(js,'    for(const id of this.itemList()){','    for(const id of hold?.room||this.itemList()){')
  js=patch(js,'      if(!high&&m.tiny)continue','      if(hold)high=true\n      if(!high&&m.tiny)continue')
  js=patch(js,"    const features=(pane?","    const bay=activeHold(this.stage)\n    const features=(bay?'Z':'')+(pane?")
  js=patch(js,'    const passes=d.alpha===2','    if(bay)holdLighting(mat,this.stage)\n    const passes=d.alpha===2')
  js=patch(js,'    plates.append(next)','    triangles+=sealHold(this,next,A)\n    plates.append(next)')
  js=patch(js,'const visible=frustum.intersectsBox(p.box)','const visible=reserve?.has(id)||frustum.intersectsBox(p.box)')
  js=patch(js,'    this.afterMove(85)','    if(this.eyeline?.active||this.pedestalZoom)this.request()\n    this.afterMove(85)')
  js=patch(js,'      if(!this.enabled||this.initial)return\n      this.draw()',
    '      if(!this.enabled||this.initial)return\n      this.eyeline?.tick()\n      this.draw()')
  js=patch(js,'  afterMove(delay) {','  afterMove(delay) {\n    if(this.eyeline?.pending)return')
  js=patch(js,'  focus(p){','  focus(p){\n    if(this.eyeline?.release(()=>this.focus(p)))return\n    this.eyeline?.set(false)')
  js=patch(js,'    this.clip=slice','    if(slice)this.eyeline?.set(false)\n    this.clip=slice')
  return "import {interior} from './skyway/inspector/eyeline.js'\nimport {activeHold,holdPlan,sealHold} from './skyway/inspector/freight.js'\nimport {holdLighting} from './skyway/inspector/freight-light.js'\nimport {panorama} from './skyway/stream/first.js'\n"+js
}
