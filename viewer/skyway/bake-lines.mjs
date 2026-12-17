// Render hidden-line studies from the actual interactive hierarchy and camera.
// Only the short wait for individual detail views uses these. The main flight
// and film always draw the lit meshes directly.
import {test,home,out} from './qa.mjs'
import {device} from '../qa-gpu.mjs'
import fs from 'node:fs/promises'
import path from 'node:path'
import assert from 'node:assert/strict'
const {EYES,LIST,START='0',COUNT='2000',SIDE='2160',SCALE='2',DEST=out}=process.env
function prepareLines([width,scale]){
  const {T}=window.roomPriority,{plane:s}=modelQA,r=s.renderer
  const height=Math.round(width*1.2),h=height*scale
  const base=width
  let w=width*scale
  const g=new T.WebGLRenderTarget(w,h,{type:T.FloatType,minFilter:T.NearestFilter,magFilter:T.NearestFilter,depthBuffer:true})
  const packed=new T.WebGLRenderTarget(width,height,{type:T.UnsignedByteType,depthBuffer:false})
  // Store signed normals on the octahedron. The spare channel carries
  // printed legends, display graphics and changes of surface finish.
  const pens=new Map()
  function pen(m){
    const map=m.map||null
    if(pens.has(map))return pens.get(map)
    const norm=new T.MeshNormalMaterial({side:T.DoubleSide})
    norm.map=map
    norm.onBeforeCompile=shader=>{
      shader.uniforms.pigments={value:s.source.table}
      shader.uniforms.map={value:map}
      shader.uniforms.mapTransform={value:map?.matrix}
      const io='varying float eyeDistance; varying vec3 ink;\n'
      shader.vertexShader=io+'uniform highp sampler2D pigments; attribute float finish;\n'+shader.vertexShader.replace(
        '#include <project_vertex>', `#include <project_vertex>
          ink=texelFetch(pigments,ivec2(0,int(finish+.5)),0).rgb;
          eyeDistance=-mvPosition.z;`)
      shader.fragmentShader=io+'uniform sampler2D map;\n'+shader.fragmentShader.slice(0,shader.fragmentShader.indexOf('gl_FragColor'))+`
        vec3 n=normal/(abs(normal.x)+abs(normal.y)+abs(normal.z));
        if(n.z<0.)n.xy=(1.-abs(n.yx))*mix(vec2(-1.),vec2(1.),step(vec2(0.),n.xy));
        vec3 paint=ink;
        #ifdef USE_MAP
          vec4 texel=texture2D(map,vMapUv);
          if(texel.a<.33)discard;
          paint*=texel.rgb;
        #endif
        gl_FragColor=vec4(n.xy,sqrt(max(dot(paint,vec3(.27,.58,.15)),0.)),eyeDistance);
      }`
    }
    pens.set(map,norm)
    return norm
  }
  const screen=new T.Scene(),eye=new T.OrthographicCamera(-1,1,1,-1,0,1)
  const u={world:{value:g.texture},sensor:{value:0},perspective:{value:false}}
  const shader=new T.ShaderMaterial({depthTest:false,depthWrite:false,uniforms:u,vertexShader:`
    void main(){gl_Position=vec4(position.xy,0.,1.);}
  `,fragmentShader:`
    uniform highp sampler2D world;
    uniform highp float sensor;
    uniform bool perspective;
    vec3 surface(vec2 p){
      vec3 n=vec3(p,1.-abs(p.x)-abs(p.y));
      n.xy-=clamp(-n.z,0.,1.)*mix(vec2(-1.),vec2(1.),step(vec2(0.),n.xy));
      return normalize(n);
    }
    float boundary(vec4 a, vec3 n, vec4 b){
      if(a.w==0.||b.w==0.)return float(a.w!=b.w);
      vec3 m=surface(b.xy);
      float c=1.-clamp(dot(n,m),-1.,1.);
      float d=min(abs(n.z),abs(m.z))*abs(a.w-b.w);
      float pixel=sensor*(perspective?min(a.w,b.w):1.);
      float contour=max(.83*smoothstep(.055,.54,c),.94*smoothstep(1.55,5.,d/max(.000001,pixel)));
      float art=.57*smoothstep(.075,.52,abs(a.z-b.z));
      return max(contour,art);
    }
    float stroke(ivec2 xy){
      vec4 a=texelFetch(world,xy,0);
      vec3 n=surface(a.xy);
      float b=boundary(a,n,texelFetch(world,xy+ivec2(1,0),0));
      float c=boundary(a,n,texelFetch(world,xy+ivec2(0,1),0));
      float d=boundary(a,n,texelFetch(world,xy-ivec2(0,1),0));
      float e=boundary(a,n,texelFetch(world,xy-ivec2(1,0),0));
      float turn=pow(1.-clamp(abs(n.z),0.,1.),2.);
      float v=(.018+.056*turn)*float(a.w>0.);
      // Weight both pixel axes so shallow diagonals don't break up.
      return v+min(1.,length(vec2(max(b,e),max(c,d))));
    }
    void main(){
      const int count=${scale};
      ivec2 xy=ivec2(gl_FragCoord.xy)*count;
      float sum=0.;
      for(int y=0;y<count;y++)for(int x=0;x<count;x++)sum+=stroke(xy+ivec2(x,y));
      gl_FragColor=vec4(vec3(sum/float(count*count)),1.);
    }
  `})
  screen.add(new T.Mesh(new T.PlaneGeometry(2,2),shader))
  let bytes,pixels
  const canvas=document.createElement('canvas')

  const ctx=canvas.getContext('2d',{alpha:false})

  window.drawLines=()=>{
    const mat=s.live.clone(),mov=s.activeShot
    // The full-length aisle uses a wider horizontal fit than the
    // other interior views. Preserve the same pixels per sensor unit.
    const extra=!s.seated&&mov.id==='01-43'?1.5:1
    if(!pixels||width!==Math.round(base*extra)){
      width=Math.round(base*extra)
      w=width*scale
      g.setSize(w,h)
      packed.setSize(width,height)
      canvas.width=width;canvas.height=height
      pixels=ctx.createImageData(width,height)
      bytes=new Uint8Array(width*height*4)
    }
    const a=w/h,F=s.frameWidth*extra
    if(mat.isPerspectiveCamera){
      mat.aspect=a
      mat.fov=2*Math.atan(F/(2*a*s.initialDistance))*180/Math.PI
      u.sensor.value=F/s.initialDistance/w
    }else{
      mat.left=-F/2;mat.right=F/2;mat.top=F/a/2;mat.bottom=-F/a/2
      u.sensor.value=F/w
    }
    u.perspective.value=!!mat.isPerspectiveCamera
    mat.setViewOffset(w,h,s.seated?0:w/extra*mov.sx,s.seated?0:-w/extra*mov.sy,w,h)
    mat.updateProjectionMatrix();mat.updateMatrixWorld(true)
    const color=new T.Color()
    const old=r.getRenderTarget(),alpha=r.getClearAlpha(),shadows=r.shadowMap.enabled
    const oldBg=s.scene.background,oldMat=s.scene.overrideMaterial
    const visible=s.scene.children.filter(c=>c.visible)
    const hidden=[],restore=[]
    r.getClearColor(color)
    try{
      r.shadowMap.enabled=false
      for(const obj of visible)if(obj!==s.model)obj.visible=false
      s.model.traverse(o=>{
        if(!o.isMesh||!o.visible)return
        const mm=o.material
        if(mm.transparent||Array.isArray(mm)){o.visible=false;hidden.push(o);return}
        restore.push([o,mm]);o.material=pen(mm)
      })
      s.scene.background=null
      s.scene.overrideMaterial=null
      r.setClearColor(0,0)
      r.setRenderTarget(g);r.clear();r.render(s.scene,mat)
      r.setRenderTarget(packed);r.render(screen,eye)
      r.readRenderTargetPixels(packed,0,0,width,height,bytes)
      for(let y=0;y<height;y++)pixels.data.set(bytes.subarray((height-y-1)*width*4,(height-y)*width*4),y*width*4)
      ctx.putImageData(pixels,0,0)
      const study=modelQA.A.rotor?.scenes.includes(mov.scene)||s.travel||s.departure
      const inside=s.seated||!mov.ortho&&s.frameWidth<15.2&&!(study&&s.frameWidth>4.5)
      const type=inside?'i':s.frameWidth>38&&mov.scene!=='04'&&!s.assembly?'w':'n'
      const code=modelQA.A.items[s.pickInfo?.id]?.props?.seat_id
      const id=s.walk?'walk-0':s.seated?(s.pickInfo?.lying?'bed-':'sit-')+code:mov.id
      return {id,kind:type,width:F,focal:mat.isPerspectiveCamera?F/s.initialDistance:0,
              uri:canvas.toDataURL('image/png')}
    }finally{
      for(const o of visible)o.visible=true
      for(const o of hidden)o.visible=true
      for(const [o,m] of restore)o.material=m
      for(const m of pens.values())m.dispose()
      pens.clear()
      s.scene.overrideMaterial=oldMat;s.scene.background=oldBg
      r.shadowMap.enabled=shadows
      r.setRenderTarget(old);r.setClearColor(color,alpha)
    }
  }
}

await test(async({page,errors})=>{
  await fs.mkdir(DEST,{recursive:true})
  const first=EYES?'02-01':(LIST||'02-01').split(',')[0]
  await page.goto(home+'#model/'+first)
  await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.modelQA,null,{timeout:35000})
  const frame=page.frames().find(f=>f.url().includes('model.html'))
  await frame.waitForFunction(()=>modelQA.plane.canvas.dataset.stream==='complete',null,{timeout:60000})
  await device(frame,'aircraft')
  await frame.evaluate(prepareLines,[+SIDE,+SCALE])
  const all=await frame.evaluate(eyes=>{
    if(!eyes)return Object.keys(modelQA.shots).sort()
    const {A}=modelQA
    return ['walk-0',...Object.keys(A.eyes).map(k=>'sit-'+k),...Object.keys(A.beds.eyes).map(k=>'bed-'+k)]
  },!!EYES)
  const shots=LIST?LIST.split(','):all.slice(+START,+START+ +COUNT)
  const book=path.join(out,'lines.jsonl')
  const done=new Set((await fs.readFile(book,'utf-8').catch(()=>'' )).trim().split('\n').filter(Boolean).map(s=>JSON.parse(s).id))
  let n=0
  for(const key of shots){
    if(done.has(key))continue
    if(key!==first||n)await page.evaluate(k=>flightQA.bookmark.to(k),EYES?key.replace('-','/'):'model/'+key)
    await frame.waitForFunction(id=>{
      const q=window.modelQA
      if(!q||!q.plane||document.body.hasAttribute('aria-busy')||q.mode!=='model'||q.plane.canvas.dataset.stream!=='complete'||q.plane.initial)return false
      if(id==='walk-0')return !!q.plane.walk
      if(/^(sit|bed)-/.test(id)){
        const seat=q.A.items[q.plane.pickInfo?.id]?.props?.seat_id
        return q.plane.seated&&!q.plane.walk&&id===(q.focus?.lying?'bed-':'sit-')+seat
      }
      return q.current===id&&q.plane.activeShot?.id===id
    },key,{timeout:60000})
    const {uri,...data}=await frame.evaluate(()=>window.drawLines())
    assert.equal(data.id,key)
    assert.ok(uri.startsWith('data:image/png;base64,'))
    const bytes=Buffer.from(uri.split(',')[1],'base64')
    assert.ok(bytes.length>1000,'Empty study '+key)
    if(errors.length)throw Error(errors.at(-1))
    await fs.writeFile(path.join(DEST,key+'.png'),bytes)
    await fs.appendFile(book,JSON.stringify({...data,bytes:bytes.length})+'\n')
    if(++n%10===0||n<=5)console.log(key,n,data.kind,bytes.length)
  }
  console.log('Rendered',n,'outlines')
})
