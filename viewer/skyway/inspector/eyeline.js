// Orbiting round the instrument panel sends a visitor straight through
// the windshield. In occupied rooms maintain the exact photographed eye
// position and turn the view instead. Keep the saved sensor shift, roll,
// field of view and full camera distance, including for depth precision.
const touch=matchMedia('(pointer:coarse)').matches
const decks=new Set(['01','19','24','25','27','46','47'])
const describe=(stage,held)=>{
  stage.canvas.setAttribute('aria-label',held
    ?'A380 interior. Drag to look around. Scroll or pinch to zoom.'
    :'Interactive A380 model. Drag to orbit and scroll to zoom.')
}

export function interior(stage){
  const shot=stage.activeShot
  const camera=stage.live,orbit=stage.orbit
  const {x,y,z}=camera.position
  describe(stage,stage.seated)
  if(stage.seated||stage.pickInfo||stage.motion||!camera.isPerspectiveCamera||
     !decks.has(shot.scene)||x<1.65||x>58||Math.abs(y)>3.54||z>10.5||z<3.2||
     window.LIGHT_TUNE?.look===false)return null
  const origin=camera.position.clone(),focus=orbit.target.clone()
  const speed=orbit.rotateSpeed
  const soften=touch&&window.LIGHT_TUNE?.smoothLook!==false
  const controls={
    active:false,compact:false,pending:null,
    // Preserve the full panorama and allow head movement while the extra
    // geometry for a free camera, slice or new pivot is still in flight.
    release(action){
      if(!this.active||!this.compact)return false
      const waiting=!!this.pending
      this.pending=action
      if(!waiting){
        clearTimeout(stage.hold)
        stage.notify('loading',0)
        stage.refresh().catch(stage.failure)
      }
      return true
    },
    presented(state){
      this.compact=!!state.interior
      this.bay?.walk?.visibility()
      if(this.pending&&!this.compact){
        const action=this.pending
        this.set(false)
        action()
      }
    },
    set(on,reset=true){
      this.pending=null
      if(on===this.active)return
      if(this.active&&orbit.enableDamping){
        orbit.enableDamping=false
        orbit.update()
      }
      this.active=on
      orbit.enableDamping=on&&soften
      orbit.dampingFactor=.35
      describe(stage,on)
      orbit.enableZoom=orbit.enablePan=!on
      orbit.rotateSpeed=on?-.46:speed
      if(on&&reset){
        camera.position.copy(origin)
        orbit.target.copy(focus)
        camera.zoom=1
        camera.updateProjectionMatrix()
        orbit.update()
      }
    },
    // Touch moves can arrive at 40–50 Hz even on a 60 Hz display.
    // Continue the angular step on the animation clock and consume the
    // remainder below OrbitControls' change threshold. Never orbit the eye.
    tick(){
      if(!this.active||!orbit.enableDamping)return
      if(!orbit.update()){
        orbit.enableDamping=false
        orbit.update()
        orbit.enableDamping=true
      }
      this.hold()
    },
    hold(){
      if(!this.active)return
      // OrbitControls has already computed the new orientation. Translate
      // eye and target together, so no change of gaze or position creeps in.
      orbit.target.sub(camera.position).add(origin)
      camera.position.copy(origin)
      camera.updateMatrixWorld(true)
    }
  }
  controls.set(true,false)
  return controls
}
