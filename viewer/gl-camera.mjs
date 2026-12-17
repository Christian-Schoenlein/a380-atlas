// Test-only reader for the matrices submitted to the offline aircraft canvas.
// Leave the renderer and the catalogue unmodified.
export function readOptics(custom){
   if(custom)window.LIGHT_TUNE=JSON.parse(custom)
   const gl=WebGL2RenderingContext.prototype, slots=new WeakMap(),pairs=new WeakMap()
   const find=gl.getUniformLocation,set=gl.uniformMatrix4fv,use=gl.useProgram,scalar=gl.uniform1f
   const exposure=new WeakSet()
   gl.uniform1f=function(loc,x){
     const result=scalar.apply(this,arguments)
     if(exposure.has(loc)&&this.canvas.id==='aircraft')window.observedExposure=Math.log2(x)
     return result
   }
   // The library legitimately caches both matrices between consecutive
   // cameras with identical optics. Read the actual pair for every program
   // used in this frame, including ones whose values did not change.
   window.renderPairs=new Set()
   gl.useProgram=function(program){
     const result=use.apply(this,arguments)
     if(program&&this.canvas.id==='aircraft'){
       if(!pairs.has(program))pairs.set(program,[])
       window.renderPairs.add(pairs.get(program))
     }
     return result
   }
   gl.getUniformLocation=function(program,name){
     const u=find.apply(this,arguments)
     if(u&&name==='exposure')exposure.add(u)
     if(u&&(name==='viewMatrix'||name==='projectionMatrix')){
       if(!pairs.has(program))pairs.set(program,[])
       slots.set(u,[pairs.get(program),name==='viewMatrix'?0:1])
     }
     return u
   }
   gl.uniformMatrix4fv=function(loc,tr,a,...etc){
     const ok=set.apply(this,arguments)
     const link=slots.get(loc)
     if(link&&this.canvas.id==='aircraft'&&!tr){
       const i=etc[0]||0,[pair,slot]=link
       pair[slot]=Array.from(a.slice(i,i+16))
       window.renderPairs.add(pair)
     }
     return ok
   }
}
