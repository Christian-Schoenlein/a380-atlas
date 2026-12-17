import * as T from 'three'
import {unpackAsync} from './transfer.js'
import {uploadTurn,writeTexture} from './relight.js'

// At stairs the same camera can see two decks. Allocate the array once
// and let the graphics driver keep the resident pages. The original host
// kept another 37–75 MB typed array purely to extend the texture later.
export function pages(w,h,depth){
  const keep=!!window.LIGHT_TUNE?.retainCPU
  const field=new T.DataArrayTexture(keep?new Uint16Array(w*h*depth*4):null,w,h,depth)
  field.source.dataReady=keep
  return field
}

export async function uploadPage(owner,field,slot,planes,colours,lights,columns,count){
  const {width:w,height:h}=field.image
  const {y:half,z:end}=owner.u.nearParameters.value
  const data=await unpackAsync(planes,0,'page',[colours,lights,columns,count,w*h,half,end])
  // Staged pages compete with the sky and gloss uploads. A live camera
  // crossing a zone boundary still gets its own page immediately.
  if(owner.signal)return uploadTurn(owner.stage,()=>installPage(owner,field,slot,data))
  installPage(owner,field,slot,data)
}

function installPage(owner,field,slot,data){
  const {width:w,height:h}=field.image
  if(field!==owner.u.nearSurface.value||slot!==owner.slots[slot.index])return
  if(field.source.dataReady){
    field.image.data.set(data,slot.index*w*h*4)
    field.addLayerUpdate(slot.index)
    field.needsUpdate=true
  }else if(owner.stage.seated&&window.LIGHT_TUNE?.relight!==false){
    const r=owner.stage.renderer
    r.initTexture(field)
    writeTexture(r,field,(gl,target)=>{
      gl.texSubImage3D(target,0,0,0,slot.index,w,h,1,gl.RGBA_INTEGER,gl.UNSIGNED_SHORT,data)
    })
  }else{
    const patch=new T.DataTexture(data,w,h,T.RGBAIntegerFormat,T.UnsignedShortType)
    owner.stage.renderer.copyTextureToTexture(patch,field,null,new T.Vector3(0,0,slot.index))
  }
  owner.assign(slot.index,slot.id)
}

export function enlarge(owner,old,field){
  let ready=false
  for(const slot of owner.slots){
    if(!slot)continue
    // A worker still decoding into the old array will observe the changed
    // slot and discard that page. It will be requested for the new array.
    const bank=slot.index<3?owner.u.nearSlots:owner.u.nearAbove
    if(bank.value.getComponent(slot.index%3)!==slot.id)owner.slots[slot.index]=null
    else ready=true
  }
  if(!ready)return
  if(field.source.dataReady){
    field.image.data.set(old.image.data)
    for(let i=0;i<old.image.depth;i++)field.addLayerUpdate(i)
    field.needsUpdate=true
  }else copyPages(owner.stage.renderer,old,field)
}

// The Linux driver can replace its initial context at first submission.
// Allocate both transfer framebuffers on demand so neither can survive
// from that first context. A nearest integer blit copies the 16-bit cells.
function copyPages(r,source,dest){
  const gl=r.getContext()
  r.initTexture(dest)
  const {width:w,height:h,depth}=source.image
  const from=r.properties.get(source).__webglTexture
  const to=r.properties.get(dest).__webglTexture
  const read=gl.getParameter(gl.READ_FRAMEBUFFER_BINDING)
  const draw=gl.getParameter(gl.DRAW_FRAMEBUFFER_BINDING)
  const cut=gl.isEnabled(gl.SCISSOR_TEST)
  const src=gl.createFramebuffer(),dst=gl.createFramebuffer()
  try{
    if(cut)gl.disable(gl.SCISSOR_TEST)
    gl.bindFramebuffer(gl.READ_FRAMEBUFFER,src)
    gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER,dst)
    for(let i=0;i<depth;i++){
      gl.framebufferTextureLayer(gl.READ_FRAMEBUFFER,gl.COLOR_ATTACHMENT0,from,0,i)
      gl.framebufferTextureLayer(gl.DRAW_FRAMEBUFFER,gl.COLOR_ATTACHMENT0,to,0,i)
      gl.blitFramebuffer(0,0,w,h,0,0,w,h,gl.COLOR_BUFFER_BIT,gl.NEAREST)
    }
  }finally{
    gl.bindFramebuffer(gl.READ_FRAMEBUFFER,read)
    gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER,draw)
    if(cut)gl.enable(gl.SCISSOR_TEST)
    gl.deleteFramebuffer(src)
    gl.deleteFramebuffer(dst)
  }
}
