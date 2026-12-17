// Runs in the debug browser. An RGB ID identifies one physical instance
// and a contiguous group of triangles. No image is shipped to the app.
export function setupSurvey({batch,w,h,orbital}){
  const {plane:s}=modelQA
  const {T}=roomPriority
  s.finish?.cancel()
  // Subsequent refresh calls perform exactly the same mesh and level
  // selection as production. Skip presentation, mirrors and light uploads.
  s.request=s.draw=s.radiance.prepare=s.radiance.assign=s.radiance.aim=s.radiance.cabin.set=()=>{}
  const sheets=new WeakMap()
  const cam=s.live.clone(),r=s.renderer
  const survey=new T.WebGLRenderTarget(w,h)
  cam.clearViewOffset()
  // One frustum wider AND taller than the union of every supported lens.
  cam.fov=orbital?90.6:Math.atan(1.63)*360/Math.PI
  cam.aspect=orbital?1:1.22/1.63
  cam.near=.006
  cam.updateProjectionMatrix()
  const pixels=new Uint8Array(w*h*4),u32=new Uint32Array(pixels.buffer)
  const tag={value:new T.Vector2()}
  const mat=new T.ShaderMaterial({
    uniforms:{tag},side:T.DoubleSide,toneMapped:false,
    vertexShader:`
      flat out vec3 code;
      uniform vec2 tag;
      void main(){
        vec4 p=vec4(position,1.);
        int index=int(tag.x)+gl_VertexID/`+(batch*3)+`;
        #ifdef USE_INSTANCING
          p=instanceMatrix*p;
          index+=int(tag.y)*gl_InstanceID;
        #endif
        code=vec3(index&255,(index>>8)&255,(index>>16)&255)/255.;
        gl_Position=projectionMatrix*modelViewMatrix*p;
      }`,
    fragmentShader:'flat in vec3 code;void main(){gl_FragColor=vec4(code,1.);}'
  })
  function sheet(g){
    const base=g.attributes.position
    const current=sheets.get(g)
    if(current)return current
    const ix=g.index.array
    const p=new Float32Array(ix.length*3)
    for(let j=0;j<ix.length;j++){
      const k=3*ix[j],src=base.array
      p[3*j]=src[k];p[3*j+1]=src[k+1];p[3*j+2]=src[k+2]
    }
    const flat=new T.BufferGeometry()
    flat.setAttribute('position',new T.BufferAttribute(p,3))
    flat.boundingSphere=g.boundingSphere.clone()
    g.addEventListener('dispose',()=>{sheets.delete(g);flat.dispose()})
    sheets.set(g,flat)
    return flat
  }

  window.measureSurface=(visit)=>{
    s.model.updateMatrixWorld(true)
    const scene=new T.Scene()
    scene.background=new T.Color(0)
    let count=1
    const entries=[]
    for(const src of s.model.children){
      const g=src.geometry,m=src.material
      const ids=src.userData.ids,part=g.userData.prism
      // Everything with cutouts or transparency survives, and cannot
      // occlude anything behind its pane in the ID pass.
      if(!src.visible||Array.isArray(m)||m.transparent||m.alphaTest||!m.depthWrite||
        !ids?.length||!Number.isInteger(part)||!g.index||g.morphAttributes.position)continue
      const flat=sheet(g)
      const n=Math.ceil(g.index.count/(3*batch)),at=count
      const mesh=src.isInstancedMesh?new T.InstancedMesh(flat,mat,src.count):new T.Mesh(flat,mat)
      mesh.matrixAutoUpdate=false
      mesh.matrix.copy(src.matrixWorld)
      if(src.isInstancedMesh)mesh.instanceMatrix=src.instanceMatrix
      mesh.onBeforeRender=()=>{
        tag.value.set(at,n)
        mat.uniformsNeedUpdate=true
      }
      scene.add(mesh)
      for(const id of ids){
        entries.push([id*128+part,count,n])
        count+=n
      }
    }
    if(count>=0x1000000||entries.length<24)throw Error('Geometry mismatch '+count+' '+entries.length)
    const seen=new Uint8Array(count)
    const rt=r.getRenderTarget()
    try{
      r.setRenderTarget(survey)
      visit(cam,()=>{
        r.render(scene,cam)
        r.readRenderTargetPixels(survey,0,0,w,h,pixels)
        for(let k=0;k<u32.length;k++)seen[u32[k]&0xffffff]=1
      })
    }finally{
      r.setRenderTarget(rt)
      for(const m of scene.children)if(m.isInstancedMesh)m.dispose()
    }
    const groups=[]
    for(const [key,start,n] of entries){
      const hits=[]
      for(let j=0;j<n;++j)if(seen[start+j])hits.push(j)
      groups.push([key,n,hits])
    }
    return groups
  }
}
