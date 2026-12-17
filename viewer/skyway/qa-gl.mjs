// Estimate requested GL storage from the actual buffers the viewer allocates.
// Does not include driver padding, the compositor, caches or the browser heap.
// The tool is injected by Playwright and is never part of a public build.
export function measure(){
  if(!window.WebGL2RenderingContext)return
  const gl=WebGL2RenderingContext.prototype
  const table=new Map()
  for(const [b,names] of Object.entries({
      1:'R8 R8UI R8I ALPHA LUMINANCE RED RED_INTEGER STENCIL_INDEX8',
      2:'RG8 RG8UI RG8I R16F R16UI R16I RG LUMINANCE_ALPHA RGB565 DEPTH_COMPONENT16',
      3:'RGB RGB8 RGB8UI SRGB8 DEPTH_COMPONENT24',
      4:'RGBA RGBA8 SRGB8_ALPHA8 RGB10_A2 RGBA8UI RGBA8I RG16F R32F R32UI RG16UI DEPTH_COMPONENT32F DEPTH24_STENCIL8 DEPTH_COMPONENT R11F_G11F_B10F RGB9_E5',
      6:'RGB16F RGB16UI',8:'RGBA16F RG32F RG32UI RGBA16UI DEPTH32F_STENCIL8',12:'RGB32F RGB32UI',16:'RGBA32F RGBA32UI'})){
    for(const n of names.split(' '))if(gl[n])table.set(gl[n],[n,+b])
  }
  const metrics=[]
  const cache=new WeakMap()
  function batch(ctx){
    if(cache.has(ctx))return cache.get(ctx)
    const buffers=new Map(),bound=new Map(),lookup=new WeakMap()
    const info={buffers,bound,lookup,active:0,peak:0,live:0}
    cache.set(ctx,info)
    metrics.push(info)
    return info
  }
  for(const [key,handle] of Object.entries({
    activeTexture:function(t){this.active=t},
    bindTexture:function(t,tex){this.bound.set(t+'-'+this.active,tex)},
    deleteTexture:drop,
    generateMipmap:function(t){
      const k=this.bound.get(t+'-'+this.active)
      const prev=this.buffers.get(this.lookup.get(k))
      if(!prev||prev.dims[3]!==1)return
      this.live+=prev.bytes/3;prev.bytes*=4/3;prev.dims[3]=-1;this.peak=Math.max(this.live,this.peak)
    },
    texStorage2D:function(t,n,f,x,y){assign(this,this.bound.get(t+'-'+this.active),n,f,x,y)},
    texStorage3D:function(t,n,f,x,y,z){assign(this,this.bound.get(t+'-'+this.active),n,f,x,y,z)},
    texImage2D:function(t,i,f,x,y,...args){
      if(i!==0)return
      if(!args.length||args.length<2){x=args.at(-1)?.width;y=args.at(-1)?.height}
      assign(this,this.bound.get(t+'-'+this.active),1,f,x,y)
    },
    bindBuffer:function(t,b){this.bound.set(t,b)},
    deleteBuffer:drop,
    bufferData:function(t,b,usage,offset,length){
      assign(this,this.bound.get(t),1,t,typeof b==='number'?b:length?length*(b.BYTES_PER_ELEMENT||1):b?.byteLength)
    },
    bindRenderbuffer:function(t,b){this.bound.set(t,b)},
    deleteRenderbuffer:drop,
    renderbufferStorage:function(t,f,w,h){assign(this,this.bound.get(t),1,f,w,h)},
    renderbufferStorageMultisample:function(t,s,f,w,h){assign(this,this.bound.get(t),1,f,w,h,s)}
  })){
    const method=gl[key]
    gl[key]=function(...args){
      const ret=method.apply(this,args)
      handle.apply(batch(this),args)
      return ret
    }
  }
  function drop(k){
    if(!k)return
    const key=this.lookup.get(k)
    const prev=this.buffers.get(key)
    if(!prev)return
    this.live-=prev.bytes
    this.buffers.delete(key)
  }
  function assign(state,k,n,f,x,y=1,z=1){
    if(!k||!x||!y)return
    const array=f===gl.ARRAY_BUFFER||f===gl.ELEMENT_ARRAY_BUFFER||f===gl.PIXEL_UNPACK_BUFFER
    const [label,b]=array?['geometry',1]:table.get(f)||[String(f),4]
    const bytes=Math.round(b*x*y*z*(1-4**(-n))/.75)
    drop.call(state,k)
    const key={}
    state.lookup.set(k,key)
    state.buffers.set(key,{bytes,label,dims:[x,y,z,n]})
    state.live+=bytes
    state.peak=Math.max(state.peak,state.live)
  }
  window.readGL=()=>metrics.map(({buffers,live,peak})=>{
    const groups={}
    for(const {bytes,label} of buffers.values())groups[label]=(groups[label]||0)+bytes
    const largest=[...buffers.values()].sort((a,b)=>b.bytes-a.bytes).slice(0,20)
    return {live,peak,groups,largest}
  })
}
