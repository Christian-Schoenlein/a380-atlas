// A row is an open deck observed from above, with the original seats
// still installed at their exact cabin coordinates. Use the inspected
// seat to locate surface samples; the camera may be on a different deck.
export function rowLighting(file,js,patch){
  if(file==='plane.js'){
    // The underside is a separate slab. It faces the cargo hold or lower
    // cabin, neither of which is part of this open-deck model.
    js=patch(js,'b.style,cabinSurface(item),',
      "b.style,cabinSurface(item)&&!(this.rowSeat&&item.name.endsWith('Carved underside fire barrier')),")
    js=patch(js,'this.pickInfo=selection',`this.pickInfo=selection
    this.rowSeat=selection?.context&&!selection.seated&&A.items[selection.id].props?.seat_id&&
      ['05','06'].includes(this.activeShot.scene)&&window.LIGHT_TUNE?.cabin!==false?
      A.items[selection.id].mid:null`)
  }
  if(file==='cabin-light.js'){
    js=patch(js,'    if(!meta||!state.full',`    if(s.rowSeat&&!s.clip&&meta?.['01'])return '01'
    if(!meta||!state.full`)
  }
  if(file==='cabin-surface.js'){
    js=patch(js,'uniform vec3 nearBands;', 'uniform vec3 nearBands; uniform float nearFocus;')
    js=patch(js,'abs(cameraPosition.x-point.x)','abs((nearFocus>0.?nearFocus:cameraPosition.x)-point.x)')
    // The full-cabin contact bake has sparse samples where the ceiling
    // meets partitions. Fade back to the daylight grid above seat height
    // so roof cuts expose smooth, softly lit wall caps.
    js=patch(js,'reach*=nearBands[floorId];',`if(nearFocus>0.)reach*=1.-smoothstep(1.38,1.55,point.z-(floorId==2?7.90:5.15));
    reach*=nearBands[floorId];`)
    js=patch(js,'this.u={nearSurface:', 'this.u={nearFocus:{value:0},nearSurface:')
    js=patch(js,'if(this.key)bands(eye,this.u.nearBands.value)',`const row=this.stage.rowSeat
    this.u.nearFocus.value=row?.x||0
    if(this.key)bands(row||eye,this.u.nearBands.value)`)
    js=patch(js,'of [deck,opposite]','of this.stage.rowSeat?[deck]:[deck,opposite]')
    js=patch(js,'const {x,y,z}=this.stage.live.position',`const anchor=this.stage.rowSeat||this.stage.live.position
    const {x,y,z}=anchor`)
    js=patch(js,'bands(this.stage.live.position,preload','bands(anchor,preload')
  }
  if(file==='radiance.js'){
    // Give the overhead view a third of a stop above the seated eye.
    // Compensate gallery-only lighting so the backdrop and exposed shell
    // retain their original brightness under the new exposure.
    js=patch(js,'const ev=exposure(stage,p)+(settings.ev??0)',`const row=stage.rowSeat&&this.cabin.current
    const base=exposure(stage,p)
    const metered=row?levels.afternoon+1/3:base
    const ev=metered+(settings.ev??0)
    if(row){
      const gain=2**(base-metered)
      scene.environmentIntensity*=gain
      sun.intensity*=gain
      for(const light of this.lights.children)if(light.isLight)light.intensity*=gain
      u.back.value.multiplyScalar(gain)
    }`)
  }
  return js
}
